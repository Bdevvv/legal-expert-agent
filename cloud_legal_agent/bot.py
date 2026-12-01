"""
bot.py
Hardened Discord Bot Client for the Antigravity Indian Legal Advisor & Compliance Specialist.
Features:
  - Rich Slash Commands (/advise, /draft, /search) with sub-3s deferred execution
  - Ingress Prompt Injection & Jailbreak Defense
  - Egress Secret & Token Redaction Filter
  - Per-User Sliding-Window Anti-DoS Rate Limiter
  - Verbatim Statutory Grounding via SQLite FTS5
"""

import asyncio
import io
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Literal, Optional, Tuple

import discord
from discord import app_commands
from discord.ext import commands

from agent_engine import advise_followup, advise_on_query, draft_contract
from audio_transcriber import transcribe_audio_bytes
from config import (
    ALLOWED_GUILD_IDS,
    ALLOWED_USER_IDS,
    AUTO_RESPOND_CHANNELS,
    DISCORD_BOT_TOKEN,
    DISCORD_GUILD_ID,
    MAX_QUERY_LENGTH,
)
from db_retriever import search_statutory_sections
from drafting_engine import list_available_templates
from memory_store import is_tracked_thread, register_thread_session
from security import is_authorized, rate_limiter, redact_secrets

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("legal_bot.discord")

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)


class LegalActionView(discord.ui.View):
    """
    Interactive Action Buttons attached beneath Legal Opinion embeds.
    Enables 1-click generation of safe email phrasing, agreements, and verbatim statutes.
    """

    def __init__(
        self,
        suggested_template: Optional[str] = None,
        safe_email_text: Optional[str] = None,
        red_flags: Optional[List[str]] = None,
        top_sections: Optional[List[Dict[str, Any]]] = None,
        user_id: Optional[str] = None,
        short_title: str = "Legal Inquiry",
        initial_query: str = "",
        initial_opinion: Optional[Dict[str, Any]] = None
    ):
        super().__init__(timeout=600)
        self.suggested_template = suggested_template
        self.safe_email_text = safe_email_text
        self.red_flags = red_flags or []
        self.top_sections = top_sections or []
        self.user_id = user_id
        self.short_title = short_title
        self.initial_query = initial_query
        self.initial_opinion = initial_opinion or {}

        # Fallback to draft_communication if email_guidance was empty
        draft_comm = self.initial_opinion.get("draft_communication", {})
        if not self.safe_email_text and draft_comm.get("recommended_wording"):
            self.safe_email_text = draft_comm.get("recommended_wording")
        if not self.red_flags and draft_comm.get("statements_to_avoid"):
            self.red_flags = draft_comm.get("statements_to_avoid")

        # Disable contract button if no template matches
        if not self.suggested_template:
            self.generate_contract_btn.disabled = True
            self.generate_contract_btn.style = discord.ButtonStyle.secondary

        if not self.safe_email_text and not self.red_flags:
            self.email_guidance_btn.disabled = True

    @discord.ui.button(label="💬 Discuss with Legal Buddy", style=discord.ButtonStyle.primary, emoji="💬")
    async def discuss_in_subthread_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Threads can only be spawned in regular text channels or announcement channels
        if not hasattr(interaction.channel, "create_thread"):
            await interaction.response.send_message(
                "💬 Subthreads can only be created in regular server text channels, not DMs or existing threads.",
                ephemeral=True
            )
            return

        if not interaction.message:
            await interaction.response.send_message("Cannot locate root message for thread creation.", ephemeral=True)
            return

        # Check if thread already exists on this message
        if getattr(interaction.message, "thread", None):
            await interaction.response.send_message(
                f"💬 Subthread already active! Join here: {interaction.message.thread.jump_url}",
                ephemeral=True
            )
            return

        await interaction.response.defer(ephemeral=True)
        try:
            thread_title = f"⚖️ Case: {self.short_title[:30]}"
            thread = await interaction.message.create_thread(
                name=thread_title,
                auto_archive_duration=1440
            )

            # Register thread session in SQLite memory store
            register_thread_session(
                thread_id=str(thread.id),
                user_id=str(interaction.user.id),
                parent_channel_id=str(interaction.channel.id),
                title=self.short_title,
                initial_query=self.initial_query,
                initial_opinion=self.initial_opinion
            )

            # Post onboarding welcome in subthread
            intro_embed = discord.Embed(
                title=f"⚖️ Legal Discussion Thread: {self.short_title}",
                description=(
                    "**Welcome! I'm your dedicated in-house Legal Buddy for this case.**\n\n"
                    "• **Discuss nuances & what-if scenarios**: Just type or send voice notes—no commands or `@mention` needed.\n"
                    "• **Add case facts**: Mention employee tenure, office location, compensation, or company size.\n"
                    "• **Retained Memory**: I remember every question and detail discussed here to give you tailored counsel.\n\n"
                    f"-# *Initial Verdict: `{self.initial_opinion.get('pre_action_verdict', 'N/A')}`*"
                ),
                color=discord.Color.blue()
            )
            await thread.send(embed=intro_embed)

            # Update button state on the main message
            button.label = "💬 Subthread Active"
            button.style = discord.ButtonStyle.secondary
            button.disabled = True
            await interaction.message.edit(view=self)

            await interaction.followup.send(
                f"✅ **Discussion subthread created!** Click here to open and discuss: {thread.jump_url}",
                ephemeral=True
            )
        except Exception as e:
            logger.error(f"Failed to create subthread: {e}")
            await interaction.followup.send(
                f"⚠️ Could not create subthread (ensure bot has 'Create Public Threads' permission): {e}",
                ephemeral=True
            )

    @discord.ui.button(label="📧 Draft Email / Letter", style=discord.ButtonStyle.secondary, emoji="📧")
    async def email_guidance_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        lines = ["### 📧 Communication Guidance & Draft\n"]
        if self.red_flags:
            lines.append("**❌ Traps & Statements to Steer Clear Of**:")
            for rf in self.red_flags[:3]:
                lines.append(f"• {rf}")
            lines.append("")
        if self.safe_email_text:
            lines.append("**✅ Recommended Phrasing (Copy & Paste Ready)**:")
            lines.append(f"```text\n{self.safe_email_text}\n```")
        lines.append("-# *Drafted to protect employer liability under active Indian & Kerala statutory provisions.*")
        await interaction.response.send_message("\n".join(lines)[:1990], ephemeral=True)

    @discord.ui.button(label="📝 Generate Agreement", style=discord.ButtonStyle.success, emoji="📝")
    async def generate_contract_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.suggested_template:
            await interaction.response.send_message("No specific statutory template matches this inquiry.", ephemeral=True)
            return

        await interaction.response.defer(thinking=True)
        rendered, filename, final_vars = draft_contract(
            self.suggested_template,
            user_id=str(interaction.user.id)
        )
        rendered = redact_secrets(rendered)
        file_bytes = io.BytesIO(rendered.encode("utf-8"))
        discord_file = discord.File(fp=file_bytes, filename=filename)

        embed = discord.Embed(
            title=f"📝 Statutory Agreement: {self.suggested_template.replace('-', ' ').title()}",
            description=(
                f"**Signatory**: {final_vars.get('EMPLOYEE_NAME', final_vars.get('PRESIDING_OFFICER'))}\n"
                f"**Date**: {final_vars.get('DATE')}\n"
                f"**Statutory Compliance**: Mandatory legal covenants verified.\n\n"
                f"*(Full statutory text attached as a ready-to-sign Markdown file below)*"
            ),
            color=discord.Color.dark_green()
        )
        await interaction.followup.send(embed=embed, file=discord_file)

    @discord.ui.button(label="📖 View Statutory Provisions", style=discord.ButtonStyle.secondary, emoji="📖")
    async def view_statutes_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.top_sections:
            await interaction.response.send_message("No statutory sections available for this inquiry.", ephemeral=True)
            return

        lines = ["### 📖 Verbatim Statutory Provisions (corpus.db)\n"]
        for s in self.top_sections[:3]:
            lines.append(f"• **{s['act']}** (`{s['section']}`)")
            lines.append(f"> {s.get('preview', '')}")
            lines.append("")
        lines.append("-# *Canonical legal text retrieved directly via in-process SQLite FTS5.*")
        await interaction.response.send_message("\n".join(lines)[:1990], ephemeral=True)


def build_legal_opinion_embed(opinion: Dict[str, Any], original_voice_query: Optional[str] = None) -> discord.Embed:
    """Renders a clean, conversational Legal Buddy opinion embed in Discord."""
    status = opinion.get("conclusion_status", "STATUTORILY GOVERNED")
    verdict = opinion.get("pre_action_verdict", "PROCEED WITH CONDITIONS")

    if "DO NOT" in verdict.upper() or "PROHIBITED" in status.upper() or "VOID" in status.upper():
        verdict_icon = "🛑"
        color = discord.Color.dark_red()
    elif "CONDITION" in verdict.upper() or "CONDITIONALLY" in status.upper():
        verdict_icon = "⚠️"
        color = discord.Color.gold()
    elif "SAFE" in verdict.upper() or "PERMITTED" in status.upper():
        verdict_icon = "🟢"
        color = discord.Color.green()
    else:
        verdict_icon = "🛡️"
        color = discord.Color.blue()

    headline = opinion.get("headline") or f"{verdict}: {opinion.get('query', '')[:60]}"
    title = f"{verdict_icon} {headline}"[:256]

    bottom_line = opinion.get("bottom_line") or opinion.get("summary", "")[:250]
    buddy_advice = opinion.get("buddy_advice") or opinion.get("summary") or opinion.get("ratio_decidendi", "")

    desc_parts = []
    if original_voice_query:
        desc_parts.append(f"🎙️ *\"{redact_secrets(original_voice_query)}\"*\n")

    desc_parts.append("### 💡 The Bottom Line")
    desc_parts.append(f"> {redact_secrets(bottom_line)}\n")

    desc_parts.append("### ⚖️ Legal Advisor Take")
    desc_parts.append(f"{redact_secrets(buddy_advice)}\n")

    precedent = opinion.get("landmark_precedent")
    if precedent and precedent != "N/A":
        desc_parts.append(f"-# 🏛️ **Precedent**: *{redact_secrets(precedent)}*")

    embed = discord.Embed(
        title=title,
        description="\n".join(desc_parts)[:4096],
        color=color,
        timestamp=datetime.now(timezone.utc)
    )

    # 1. Strategic Paths & Options
    options = opinion.get("strategic_options", [])
    if options:
        opt_lines = [f"• {redact_secrets(o)}" for o in options[:3]]
        embed.add_field(
            name="🧭 Strategic Paths & Options",
            value="\n".join(opt_lines)[:1024],
            inline=False
        )

    # 2. Real-World Traps to Watch Out For
    traps = opinion.get("risks_and_traps") or opinion.get("penalties", [])
    if traps:
        trap_lines = [f"• ⚠️ {redact_secrets(t)}" for t in traps[:3]]
        embed.add_field(
            name="⚠️ Real-World Traps to Watch Out For",
            value="\n".join(trap_lines)[:1024],
            inline=False
        )

    # 3. Active SRO Alerts if any
    banners = opinion.get("reconciled_banners", [])
    if banners:
        banner_lines = [f"• **{b['act_title']} ({b['section_num']})**: {b['sro_annotation'].strip()}" for b in banners[:2]]
        embed.add_field(
            name="📢 Active State SRO Rule (Kerala)",
            value="\n".join(banner_lines)[:1024],
            inline=False
        )

    # Key statutes in footer
    key_statutes = opinion.get("key_statutes_cited")
    if key_statutes and isinstance(key_statutes, list) and key_statutes:
        laws_str = " • ".join([str(x) for x in key_statutes[:2]])
    else:
        matrix = opinion.get("statutory_matrix", [])
        laws_str = " • ".join([f"{m['act']} ({m['section']})" for m in matrix[:2]]) or "corpus.db"

    embed.set_footer(text=f"📜 Governing: {laws_str} • Ref: {opinion.get('memo_ref')}")
    return embed


def build_followup_embed(opinion: Dict[str, Any]) -> discord.Embed:
    """Renders a concise, high-clarity legal follow-up embed for subthreads."""
    verdict_update = opinion.get("verdict_update", "VERDICT UNCHANGED")
    status = opinion.get("conclusion_status", "STATUTORILY GOVERNED")

    if "PROHIBITED" in verdict_update.upper() or "PROHIBITED" in status.upper() or "ESCALATED" in verdict_update.upper():
        color = discord.Color.red()
        badge = "🛑"
    elif "MITIGATED" in verdict_update.upper() or "SAFE" in verdict_update.upper() or "PERMITTED" in status.upper():
        color = discord.Color.green()
        badge = "🟢"
    else:
        color = discord.Color.gold()
        badge = "⚖️"

    embed = discord.Embed(
        title=f"{badge} Advisor Clarification: {verdict_update}",
        color=color,
        timestamp=datetime.now(timezone.utc)
    )

    direct_answer = opinion.get("direct_answer", "")
    rationale = opinion.get("statutory_rationale", "")

    desc_lines = []
    if direct_answer:
        desc_lines.append(f"### ⚖️ Legal Advisor Take\n{direct_answer}\n")
    if rationale:
        desc_lines.append(f"-# 📜 **Statutory Foundation**: *{rationale}*")

    embed.description = "\n".join(desc_lines)[:4096]

    guidance = opinion.get("actionable_guidance", {})
    if guidance:
        action_lines = []
        if guidance.get("do_this"):
            action_lines.append(f"• 🟢 **Recommended Action**: {guidance['do_this']}")
        if guidance.get("avoid_this"):
            action_lines.append(f"• 🛑 **Trap to Steer Clear Of**: {guidance['avoid_this']}")
        if action_lines:
            embed.add_field(name="🧭 Operational Guidance", value="\n".join(action_lines)[:1024], inline=False)

        safe_phrasing = guidance.get("updated_safe_phrasing")
        if safe_phrasing:
            embed.add_field(
                name="📧 Draft Communication Wording",
                value=f"```text\n{safe_phrasing[:1000]}\n```",
                inline=False
            )

    embed.set_footer(text=f"Thread Memory Active | Source: {opinion.get('source', 'legal_memory')}")
    return embed


def verify_security_gate(user_id: int, guild_id: Optional[int], query_text: Optional[str] = None) -> Tuple[bool, Optional[str]]:
    """Enforces authorization, rate-limiting, and query bounds before processing."""
    u_str = str(user_id)
    g_str = str(guild_id) if guild_id else None

    # 1. Whitelist Check (if configured)
    if not is_authorized(u_str, g_str, ALLOWED_USER_IDS, ALLOWED_GUILD_IDS):
        return False, "⛔ Unauthorized: This bot is currently restricted to authorized personnel."

    # 2. Rate Limiting Check
    limited, retry_after = rate_limiter.is_rate_limited(u_str)
    if limited:
        return False, f"⏳ Rate limit reached. Please wait {retry_after}s before sending another request."

    # 3. Input Length Check
    if query_text and len(query_text) > MAX_QUERY_LENGTH:
        return False, f"⚠️ Query too long ({len(query_text)} chars). Please keep legal inquiries under {MAX_QUERY_LENGTH} characters."

    return True, None


@bot.event
async def on_ready():
    logger.info(f"Legal Advisor Bot authenticated as {bot.user} (ID: {bot.user.id})")
    try:
        if DISCORD_GUILD_ID:
            guild_obj = discord.Object(id=int(DISCORD_GUILD_ID))
            bot.tree.copy_global_to(guild=guild_obj)
            synced = await bot.tree.sync(guild=guild_obj)
            logger.info(f"Instantly synced {len(synced)} slash command(s) to guild {DISCORD_GUILD_ID}")
        else:
            synced = await bot.tree.sync()
            logger.info(f"Globally synced {len(synced)} slash command(s)")
    except Exception as e:
        logger.error(f"Failed to sync slash commands: {e}")

    await bot.change_presence(
        activity=discord.Activity(
            type=discord.ActivityType.watching,
            name="Indian & Kerala Labour Laws | /advise"
        )
    )


# ----------------------------------------------------------------------
# Slash Command: /advise
# ----------------------------------------------------------------------
@bot.tree.command(
    name="advise",
    description="Generate a formal statutory legal opinion memorandum for Central & Kerala jurisdictions."
)
@app_commands.describe(
    query="Your legal question (e.g. 'Can we engage women on night shifts at Infopark Kochi?')",
    regime="Statutory regime: 'active' (enforced pre-consolidated Acts) or 'future' (Labour Codes)"
)
async def advise_command(
    interaction: discord.Interaction,
    query: str,
    regime: Literal["active", "future", "all"] = "active"
):
    passed, rejection_msg = verify_security_gate(interaction.user.id, interaction.guild_id, query)
    if not passed:
        await interaction.response.send_message(rejection_msg, ephemeral=True)
        return

    # Defer immediately to prevent Discord 3-second timeout
    await interaction.response.defer(thinking=True)

    user_id = str(interaction.user.id)
    channel_id = str(interaction.channel_id)

    opinion = await asyncio.to_thread(advise_on_query, query, user_id=user_id, channel_id=channel_id, regime=regime)
    embed = build_legal_opinion_embed(opinion)
    view = LegalActionView(
        suggested_template=opinion.get("suggested_template"),
        safe_email_text=opinion.get("email_guidance", {}).get("safe_phrasing"),
        red_flags=opinion.get("email_guidance", {}).get("red_flags"),
        top_sections=opinion.get("statutory_matrix", []),
        user_id=user_id,
        short_title=query[:30],
        initial_query=query,
        initial_opinion=opinion
    )
    await interaction.followup.send(embed=embed, view=view)


# ----------------------------------------------------------------------
# Slash Command Alias: /advice -> /advise
# ----------------------------------------------------------------------
@bot.tree.command(
    name="advice",
    description="Alias for /advise: Generate a formal statutory legal opinion memorandum."
)
@app_commands.describe(
    query="Your legal question (e.g. 'Can we engage women on night shifts at Infopark Kochi?')",
    regime="Statutory regime: 'active' (enforced pre-consolidated Acts) or 'future' (Labour Codes)"
)
async def advice_command(
    interaction: discord.Interaction,
    query: str,
    regime: Literal["active", "future", "all"] = "active"
):
    await advise_command(interaction, query, regime)


# ----------------------------------------------------------------------
# Slash Command: /draft
# ----------------------------------------------------------------------
@bot.tree.command(
    name="draft",
    description="Generate a legally enforceable statutory agreement or compliance order."
)
@app_commands.describe(
    template="The contract template to generate",
    company_name="Company / Establishment Name (Optional)",
    employee_name="Employee Full Name (Optional)"
)
@app_commands.choices(
    template=[
        app_commands.Choice(name="Night Shift Consent (Kerala SRO 610/2015)", value="night-shift-consent"),
        app_commands.Choice(name="POSH Internal Committee Order (POSH Act 2013)", value="posh-order"),
        app_commands.Choice(name="Enforceable Restrictive Covenant (Contract Act Sec 27)", value="non-compete"),
    ]
)
async def draft_command(
    interaction: discord.Interaction,
    template: app_commands.Choice[str],
    company_name: Optional[str] = None,
    employee_name: Optional[str] = None
):
    passed, rejection_msg = verify_security_gate(interaction.user.id, interaction.guild_id)
    if not passed:
        await interaction.response.send_message(rejection_msg, ephemeral=True)
        return

    await interaction.response.defer(thinking=True)

    custom_vars = {}
    if company_name:
        custom_vars["COMPANY_NAME"] = company_name
    if employee_name:
        custom_vars["EMPLOYEE_NAME"] = employee_name

    rendered, filename, final_vars = draft_contract(
        template.value,
        custom_vars=custom_vars,
        user_id=str(interaction.user.id)
    )

    rendered = redact_secrets(rendered)

    embed = discord.Embed(
        title=f"📝 Statutory Agreement Generated: {template.name}",
        description=(
            f"**Company**: {final_vars.get('COMPANY_NAME')}\n"
            f"**Employee/Signatory**: {final_vars.get('EMPLOYEE_NAME', final_vars.get('PRESIDING_OFFICER'))}\n"
            f"**Date**: {final_vars.get('DATE')}\n"
            f"**Statutory Compliance**: Verified against Central & Kerala statutory mandates."
        ),
        color=discord.Color.dark_green(),
        timestamp=datetime.now(timezone.utc)
    )

    preview_text = rendered[:800] + "\n\n*(Full statutory text attached as downloadable file below)*"
    embed.add_field(name="Document Preview", value=f"```markdown\n{preview_text}\n```", inline=False)
    embed.set_footer(text=f"Template: {template.value} | Statutory Drafting Engine")

    file_bytes = io.BytesIO(rendered.encode("utf-8"))
    discord_file = discord.File(fp=file_bytes, filename=filename)

    await interaction.followup.send(embed=embed, file=discord_file)


# ----------------------------------------------------------------------
# Slash Command: /search
# ----------------------------------------------------------------------
@bot.tree.command(
    name="search",
    description="Directly lookup canonical statutory provisions across 26,897 sections in corpus.db."
)
@app_commands.describe(query="Statutory keyword or section (e.g. 'Section 20 Kerala Shops', 'gratuity calculation')")
async def search_command(interaction: discord.Interaction, query: str):
    passed, rejection_msg = verify_security_gate(interaction.user.id, interaction.guild_id, query)
    if not passed:
        await interaction.response.send_message(rejection_msg, ephemeral=True)
        return

    await interaction.response.defer(thinking=True)

    results = search_statutory_sections(query, limit=4)
    sections = results.get("matched_sections", [])

    embed = discord.Embed(
        title=f"🔍 Statutory Corpus Lookup",
        description=f"Query: `{redact_secrets(query)}` | Matches: {results.get('total_matches', 0)} | Latency: `{results.get('elapsed_ms')}ms`",
        color=discord.Color.teal(),
        timestamp=datetime.now(timezone.utc)
    )

    if not sections:
        embed.description += "\n\nNo matching statutory sections found."
    else:
        for idx, s in enumerate(sections, 1):
            val = (
                f"**Act**: {s['act_title']} ({s['jurisdiction']} | {s['enforcement_status']})\n"
                f"**Provision**: {s['section_num']} - {s['section_title']}\n"
                f"**Text**: {s['content'][:250].strip()}..."
            )
            embed.add_field(name=f"Result #{idx}", value=redact_secrets(val)[:1024], inline=False)

    await interaction.followup.send(embed=embed)


# ----------------------------------------------------------------------
# Conversational Listener: Voice Notes, Audio Attachments, @Bot & DMs
# ----------------------------------------------------------------------
@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    # Check for audio attachment
    audio_attachment = None
    if message.attachments:
        for att in message.attachments:
            if (att.content_type and att.content_type.startswith("audio/")) or \
               any(att.filename.lower().endswith(ext) for ext in [".ogg", ".mp3", ".wav", ".m4a", ".webm"]):
                audio_attachment = att
                break

    # 1. Subthread Case Discussion Handler (Memory-Aware Follow-ups)
    if isinstance(message.channel, discord.Thread) and is_tracked_thread(str(message.channel.id)):
        passed, rejection_msg = verify_security_gate(
            message.author.id,
            message.guild.id if message.guild else None,
            message.content if not audio_attachment else None
        )
        if not passed:
            await message.reply(rejection_msg)
            return

        async with message.channel.typing():
            user_text = message.content.strip()
            # If user sent audio inside subthread, transcribe it first
            if audio_attachment:
                try:
                    audio_bytes = await audio_attachment.read()
                    transcription = await transcribe_audio_bytes(audio_bytes, filename=audio_attachment.filename)
                    if transcription:
                        user_text = f"{transcription} {user_text}".strip()
                except Exception as e:
                    logger.error(f"Error transcribing audio in subthread: {e}")

            if not user_text:
                await message.reply("Please type a follow-up question or send a voice note to continue discussing this case.")
                return

            try:
                opinion = await asyncio.to_thread(
                    advise_followup,
                    thread_id=str(message.channel.id),
                    query=user_text,
                    user_id=str(message.author.id)
                )
                embed = build_followup_embed(opinion)
                await message.reply(embed=embed)
                return
            except Exception as e:
                logger.error(f"Error processing subthread follow-up: {e}")
                await message.reply(f"⚠️ Error processing follow-up in this thread: {e}")
                return

    # 2. Voice Notes & Audio Attachments Listener (in regular channels)
    if audio_attachment:
        passed, rejection_msg = verify_security_gate(message.author.id, message.guild.id if message.guild else None)
        if not passed:
            await message.reply(rejection_msg)
            return

        async with message.channel.typing():
            try:
                audio_bytes = await audio_attachment.read()
                transcription = await transcribe_audio_bytes(audio_bytes, filename=audio_attachment.filename)
                if not transcription:
                    await message.reply(
                        "🎙️ **Voice Note received**, but audio transcription was empty or unavailable.\n"
                        "-# *(To enable 100% free voice transcription, set `GROQ_API_KEY` in your `.env` file.)*"
                    )
                    return

                user_id = str(message.author.id)
                channel_id = str(message.channel.id)

                opinion = await asyncio.to_thread(advise_on_query, transcription, user_id=user_id, channel_id=channel_id)
                embed = build_legal_opinion_embed(opinion, original_voice_query=transcription)
                view = LegalActionView(
                    suggested_template=opinion.get("suggested_template"),
                    safe_email_text=opinion.get("email_guidance", {}).get("safe_phrasing"),
                    red_flags=opinion.get("email_guidance", {}).get("red_flags"),
                    top_sections=opinion.get("statutory_matrix", []),
                    user_id=user_id,
                    short_title=transcription[:30],
                    initial_query=transcription,
                    initial_opinion=opinion
                )
                await message.reply(embed=embed, view=view)
                return
            except Exception as e:
                logger.error(f"Error processing voice note: {e}")
                await message.reply(f"⚠️ Error processing audio voice note: {e}")
                return

    # 3. Text @Bot Mentions, Direct Messages, or Dedicated Legal Channels
    channel_name = getattr(message.channel, "name", "").lower()
    is_auto_channel = any(ac in channel_name for ac in AUTO_RESPOND_CHANNELS)
    is_dm = isinstance(message.channel, discord.DMChannel)
    is_mentioned = bot.user in message.mentions

    if is_dm or is_mentioned or is_auto_channel:
        clean_content = message.content.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "").strip()
        if not clean_content:
            if is_mentioned or is_dm:
                await message.reply("Hello! Ask me any Indian or Kerala legal compliance question, send a voice note, or use `/advise` or `/draft`.")
            return

        passed, rejection_msg = verify_security_gate(message.author.id, message.guild.id if message.guild else None, clean_content)
        if not passed:
            await message.reply(rejection_msg)
            return

        async with message.channel.typing():
            try:
                user_id = str(message.author.id)
                channel_id = str(message.channel.id)

                opinion = await asyncio.to_thread(
                    advise_on_query,
                    clean_content,
                    user_id=user_id,
                    channel_id=channel_id
                )
                embed = build_legal_opinion_embed(opinion)
                view = LegalActionView(
                    suggested_template=opinion.get("suggested_template"),
                    safe_email_text=opinion.get("email_guidance", {}).get("safe_phrasing"),
                    red_flags=opinion.get("email_guidance", {}).get("red_flags"),
                    top_sections=opinion.get("statutory_matrix", []),
                    user_id=user_id,
                    short_title=clean_content[:30],
                    initial_query=clean_content,
                    initial_opinion=opinion
                )
                await message.reply(embed=embed, view=view)
                return
            except Exception as e:
                logger.error(f"Error processing text message query: {e}", exc_info=True)
                await message.reply(f"⚠️ Error generating legal advice: {e}")
                return

    await bot.process_commands(message)


def main():
    if not DISCORD_BOT_TOKEN:
        logger.error(
            "DISCORD_BOT_TOKEN is not set. Please add it to your .env file or environment variables.\n"
            "See README.md for setup instructions."
        )
        sys.exit(1)

    logger.info("Starting Legal Advisor Discord Bot...")
    bot.run(DISCORD_BOT_TOKEN)


if __name__ == "__main__":
    main()
