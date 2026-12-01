# Personal Legal Cloud Agent (Discord + Firebase + OpenRouter Free Models)

> 📘 **Master Replication & Architecture Guide**:
> For a beginner-friendly walkthrough of all cloud services considered, trade-offs, architecture decisions, and step-by-step instructions to replicate or deploy this bot 24/7 at $0.00/month, see the **[Cloud Architecture & Master Replication Manual](REPLICATION_MANUAL.md)**.

Autonomous AI Legal Advisor and Statutory Compliance Specialist for **Indian Central** and **Kerala State** Jurisdictions.

Packaged as a standalone cloud service with a rich Discord bot interface, in-process SQLite FTS5 statutory retrieval (26,897 canonical sections across 101 Acts), persistent multi-turn conversational memory via Google Cloud Firestore, and intelligent legal reasoning via a round-robin pool of high-context free models on **OpenRouter**.

---

## 🏛️ System Architecture

```
                  ┌──────────────────────────────────────────────┐
                  │                 Discord User                 │
                  └──────────────────────┬───────────────────────┘
                                         │ Slash Commands (/advise, /draft, /search)
                                         │ Ambient @Mentions & Direct Messages
                                         ▼
                  ┌──────────────────────────────────────────────┐
                  │          Discord Bot Client (bot.py)         │
                  │   - Deferred 3-second response handling      │
                  │   - Rich Embeds & downloadable .md files     │
                  └──────────────┬───────────────────────────────┘
                                 │
                 ┌───────────────┴────────────────────────┐
                 ▼                                        ▼
┌─────────────────────────────────┐      ┌─────────────────────────────────┐
│     Firebase Firestore Client   │      │   Agent Engine (agent_engine)   │
│  - Multi-turn conversation logs │      │  - Round-Robin Free Model Pool  │
│  - User profiles & company info │      │  - OpenRouter Native Failover   │
│  - Bookmarked legal contracts   │      │  - Statutory guardrail rules    │
│  - Formal compliance audit logs │      │  - Deterministic backup engine  │
│                                 │      └────────────────┬────────────────┘
└─────────────────────────────────┘                       │
                                          ┌───────────────┴───────────────┐
                                          ▼                               ▼
                       ┌──────────────────────────────────┐  ┌──────────────────────────────────┐
                       │  SQLite FTS5 DB (db_retriever)   │  │  Drafting Engine (drafting_engine│
                       │  - 39.6 MB local corpus.db       │  │  - Night Shift Consent (SRO 610) │
                       │  - Sub-15ms BM25 statutory search│  │  - POSH Committee Order (Sec 4)  │
                       │  - Kerala SRO 610/2015 matching  │  │  - Non-Compete Covenants (Sec 27)│
                       └──────────────────────────────────┘  └──────────────────────────────────┘
```

---

## 🔄 Free Model Round-Robin Pool & Multi-Model Failover

To guarantee zero API bills and protect against OpenRouter rate limits (20 req/min), the agent automatically rotates across 5 active, high-context free models:

1. **`google/gemma-4-31b-it:free`** (262k context): Primary legal reasoning and compliance synthesis.
2. **`nvidia/nemotron-3.5-lightning:free`** (1M context): High-speed statutory contract drafting.
3. **`google/gemma-4-26b-a4b-it:free`** (262k context): Fast, high-efficiency legal analysis.
4. **`nvidia/nemotron-3-ultra-550b-a55b:free`** (1M context): 550B deep parameter reasoning.
5. **`openrouter/free`** (200k context): Dynamic meta-router that auto-steers to whichever free provider is healthiest.

**Dual-Layer Resilience**:
- **Layer 1 (Client-Side Round-Robin)**: Sequential queries rotate the starting model to balance load.
- **Layer 2 (OpenRouter Server-Side Fallback)**: Every request supplies the `models: [...]` array; if the primary endpoint returns `429`, OpenRouter automatically switches to the next free model.
- **Layer 3 (Deterministic Fallback)**: If all free endpoints are saturated or no API key is set, the bot answers directly using local `corpus.db` statutory extracts.

---

## 🚀 Quick Start (Local Setup)

### 1. Prerequisites
- Python 3.10+
- A Discord Bot Token (from [Discord Developer Portal](https://discord.com/developers/applications))
- An OpenRouter API Key (from [OpenRouter Keys](https://openrouter.ai/keys))
- *(Optional)* Firebase project credentials for persistent multi-turn session storage.

### 2. Configure Environment
Copy `.env.example` to `.env` inside `cloud_legal_agent/`:
```bash
cp cloud_legal_agent/.env.example cloud_legal_agent/.env
```
Edit `cloud_legal_agent/.env` and insert your credentials:
```ini
DISCORD_BOT_TOKEN=your_discord_bot_token_here
OPENROUTER_API_KEY=your_openrouter_api_key_here
GROQ_API_KEY=your_groq_api_key_here
FIREBASE_PROJECT_ID=your-gcp-project-id
```

### 3. Run the Bot
Use the deployment helper:
```bash
./cloud_legal_agent/deploy.sh local
```
Or directly via the virtual environment:
```bash
cloud_legal_agent/.venv/bin/python cloud_legal_agent/bot.py
```

---

## 🤖 Discord Setup Instructions

1. Go to the [Discord Developer Portal](https://discord.com/developers/applications) and click **New Application**.
2. Go to the **Bot** tab:
   - Click **Add Bot**.
   - Under **Privileged Gateway Intents**, enable **Message Content Intent**.
   - Click **Reset Token** to copy your `DISCORD_BOT_TOKEN`.
3. Go to the **OAuth2 -> URL Generator** tab:
   - Select scopes: `bot` and `applications.commands`.
   - Select permissions: `Send Messages`, `Embed Links`, `Attach Files`, `Read Message History`.
   - Copy the generated URL and open it in your browser to invite the bot to your Discord server!
4. *(Optional)* Add your Server ID as `DISCORD_GUILD_ID` in `.env` to register Slash commands instantly (bypassing Discord's 1-hour global cache).

---

## 💬 Supported Discord Commands

### 1. `/advise query: <question> [regime: active|future|all]`
Generates a formal, privileged Legal Opinion Memorandum with:
- **Executive Legal Conclusion** (`CONDITIONALLY PERMITTED`, `PROHIBITED`, `VOID AB INITIO`)
- **Governing Statutory Hierarchy** (citing active Acts like Kerala Shops Act 1960, Factories Act 1948)
- **Active Kerala SRO Modifications** (e.g. S.R.O. No. 610/2015)
- **Mandatory Employer Compliance Checklist** (5 mandatory conditions)
- **Statutory Penalties & Enforcement Risks**
- **Transitional Horizon** (Status of un-commenced 2019/2020 Labour Codes)

### 2. `/draft template: <template_name> [company_name] [employee_name]`
Renders a statutory compliance agreement or committee order:
- `night-shift-consent`: Female Employee Night Shift Voluntary Consent Agreement under Kerala SRO 610/2015.
- `posh-order`: Constitution of Internal Complaints Committee (ICC) Order under Section 4 of POSH Act 2013.
- `non-compete`: Legally enforceable confidentiality and non-solicitation agreement adhering to Section 27 of Indian Contract Act 1872.
*The bot posts a rich preview in Discord and attaches the complete, ready-to-sign `.md` file directly in the channel.*

### 3. `/search query: <keyword_or_section>`
Performs a direct sub-15ms search across 26,897 statutory sections in `corpus.db`, displaying verbatim legislative text.

### 4. Ambient `@LegalAdvisor` Mentions & DMs
Mention `@LegalAdvisor <question>` anywhere in your server or message the bot in Direct Messages for conversational multi-turn Q&A.

---

## 🐳 Docker & Cloud Deployment

### Running with Docker Locally
From the repository root:
```bash
./cloud_legal_agent/deploy.sh docker
```
Or manually:
```bash
docker build -t legal-advisor-bot -f cloud_legal_agent/Dockerfile .
docker run --rm -it --env-file cloud_legal_agent/.env -p 8080:8080 legal-advisor-bot
```

### Deploying to Google Cloud Run
Deploy with a single command:
```bash
./cloud_legal_agent/deploy.sh cloud
```
The service will build the container on Google Cloud Build, deploy to Cloud Run with 512 MB RAM, and connect directly using Application Default Credentials (ADC).

---

## 🧪 Testing

Run the automated test suite:
```bash
./cloud_legal_agent/deploy.sh test
```
All unit tests verify:
- SQLite FTS5 BM25 search latency (< 100ms) and Kerala SRO 610/2015 detection.
- Full placeholder resolution in statutory agreements.
- Strict legal guardrails (Section 27 void non-competes, Kerala night shift 5 conditions).
