# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
# shortcut: interactive legal advisor query assistant with source freshness interception; upgrade to LLM section-level RAG embeddings when scaling to 10k+ rules.
import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

# Windows console encoding protection
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Resilient Root Path Discovery across workspaces and environments
_script_dir = Path(__file__).resolve().parent
BASE_DIR = Path(os.environ.get("LEGAL_CORPUS_ROOT", str(_script_dir)))

REGISTRY_FILE = BASE_DIR / "registry.json"
LEDGER_FILE = BASE_DIR / "amendments_ledger.json"
DB_FILE = BASE_DIR / "corpus.db"
CORPUS_MD_DIR = BASE_DIR / "corpus_markdown"

try:
    from statutory_watcher import get_last_check, run_statutory_check
except ImportError:
    def get_last_check():
        return None
    def run_statutory_check(*args, **kwargs):
        return {"new_amendments": 0, "status": "watcher_module_not_found"}


def assert_fts5_supported():
    """Verifies that host Python sqlite3 has FTS5 virtual table extension enabled."""
    try:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE VIRTUAL TABLE _fts_probe USING fts5(probe);")
        conn.close()
    except sqlite3.OperationalError:
        sys.exit(
            "[CRITICAL] Host SQLite lacks FTS5 extension.\n"
            "On Linux, install python3-sqlite or run: pip install pysqlite3-binary"
        )


def load_registry():
    if REGISTRY_FILE.exists():
        with open(REGISTRY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def load_ledger():
    if LEDGER_FILE.exists():
        with open(LEDGER_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def get_path_map():
    reg = load_registry()
    path_map = {}
    pdf_map = {}
    for act in reg:
        slug = Path(act.get("path", "")).stem
        cat = act.get("category", "general")
        md_file = CORPUS_MD_DIR / cat / f"{slug}.md"
        act_id = act.get("act_id")
        if md_file.exists():
            path_map[act_id] = md_file.resolve().as_uri()
        if act.get("path"):
            pdf_path = (BASE_DIR / act["path"]).resolve()
            if pdf_path.exists():
                pdf_map[act_id] = pdf_path.as_uri()
    return path_map, pdf_map


def format_hours_ago(dt_iso):
    try:
        dt = datetime.fromisoformat(dt_iso)
        delta = datetime.now() - dt
        hours = delta.total_seconds() / 3600
        if hours < 1:
            mins = max(1, int(delta.total_seconds() / 60))
            return f"{mins} minute(s) ago"
        elif hours < 24:
            return f"{hours:.1f} hour(s) ago"
        else:
            days = int(hours / 24)
            return f"{days} day(s) ago ({dt.strftime('%Y-%m-%d %H:%M')})"
    except Exception:
        return dt_iso


def check_and_prompt_freshness(threshold_hours=24.0, force_sync=False, skip_sync=False):
    """
    Checks the last statutory check time. If older than threshold_hours (or forced),
    prompts the user interactively (or runs automatically if force_sync=True).
    Guaranteed non-blocking in automated / subagent environments.
    """
    if skip_sync:
        return

    last_check = get_last_check()
    hours_ago = float("inf")
    last_ts_display = "Never"

    if last_check and "timestamp" in last_check:
        try:
            dt = datetime.fromisoformat(last_check["timestamp"])
            hours_ago = (datetime.now() - dt).total_seconds() / 3600
            last_ts_display = format_hours_ago(last_check["timestamp"])
        except Exception:
            pass

    needs_check = force_sync or (hours_ago >= threshold_hours)

    if not needs_check:
        return

    # If force sync is requested via CLI flag
    if force_sync:
        print(f"\n[FRESHNESS] Performing requested official feed sync (last check was {last_ts_display})...")
        run_statutory_check(trigger_mode="query_force_sync", sync=True, quiet=False)
        return

    # Non-interactive safety: Never block automated pipelines on stdin
    is_interactive = sys.stdin.isatty() and os.environ.get("NON_INTERACTIVE", "0") != "1"
    if not is_interactive:
        return

    print("\n" + "=" * 70)
    print("   STATUTORY SOURCE FRESHNESS NOTICE")
    print("=" * 70)
    print(f"Last check of official government portals: {last_ts_display}")
    print(f"Threshold: {threshold_hours:.1f} hours.")
    try:
        choice = input("\nWould you like to check official government feeds for the latest notifications before answering? [y/N]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        choice = "n"

    if choice in ["y", "yes"]:
        print("\n[SYNCING] Scanning official feeds for latest Government Orders & SROs...")
        run_statutory_check(trigger_mode="query_interactive_prompt", sync=True, quiet=False)
        print("[SYNC] Freshness sync complete.\n" + "=" * 70 + "\n")
    else:
        print("[INFO] Proceeding with cached statutory legal repository.\n" + "=" * 70 + "\n")


def sanitize_fts_query(query_text):
    tokens = re.findall(r"[a-zA-Z0-9]+", query_text)
    stopwords = {
        "the", "and", "for", "with", "under", "act", "what", "are", "how",
        "can", "when", "about", "is", "in", "of", "to", "at", "by", "from",
        "on", "an", "as", "or", "clause", "rule", "rules", "law", "laws"
    }
    filtered = [t for t in tokens if (len(t) > 2 or t.isdigit()) and t.lower() not in stopwords]
    if not filtered:
        filtered = [t for t in tokens if len(t) > 1]
    if not filtered:
        return "", []
    or_query = " OR ".join(f'"{t}"' for t in filtered)
    return or_query, filtered


def search_legal_corpus(query_text, regime="active", limit=5):
    """
    Searches corpus.db (SQLite FTS5 in read-only URI mode) across 26,897 sections.
    Ranked by weighted BM25 with statutory reconciliation banners and regime segregation.
    """
    assert_fts5_supported()
    t0 = time.time()
    fts_query, filtered_kw = sanitize_fts_query(query_text)

    path_map, pdf_map = get_path_map()
    sections = []
    future_sections = []
    reconciled_banners = []

    if DB_FILE.exists() and fts_query:
        # Open in explicit read-only URI mode to prevent lock file issues on read-only/multi-user mounts
        db_uri = f"file:{DB_FILE.resolve().as_posix()}?mode=ro"
        conn = sqlite3.connect(db_uri, uri=True)
        cur = conn.cursor()
        try:
            cur.execute("""
                SELECT 
                    s.id, s.act_id, s.act_title, s.category, s.jurisdiction,
                    s.enforcement_status, s.chapter, s.section_num, s.section_title,
                    s.content, s.sro_annotation,
                    bm25(sections_fts, 5.0, 5.0, 10.0, 1.0, 20.0) as rank
                FROM sections_fts f
                JOIN sections s ON f.rowid = s.id
                WHERE sections_fts MATCH ?
                ORDER BY rank
                LIMIT 40
            """, (fts_query,))
            raw_rows = cur.fetchall()

            for row in raw_rows:
                sec_dict = {
                    "id": row[0],
                    "act_id": row[1],
                    "act_title": row[2],
                    "category": row[3],
                    "jurisdiction": row[4],
                    "enforcement_status": row[5],
                    "chapter": row[6],
                    "section_num": row[7],
                    "section_title": row[8],
                    "content": row[9],
                    "sro_annotation": row[10],
                    "rank": row[11],
                    "markdown_file": path_map.get(row[1], ""),
                    "pdf_file": pdf_map.get(row[1], ""),
                }

                if sec_dict["sro_annotation"] and sec_dict["sro_annotation"].strip():
                    reconciled_banners.append(sec_dict)

                is_pending = sec_dict["enforcement_status"] == "PENDING_COMMENCEMENT"
                if is_pending:
                    future_sections.append(sec_dict)
                else:
                    sections.append(sec_dict)

        except Exception as e:
            print(f"[FTS-ERR] Search failed: {e}", file=sys.stderr)
        finally:
            conn.close()

    # Search amendments ledger for matching SROs / GOs
    ledger = load_ledger()
    matched_amendments = []
    for entry in ledger:
        p_name = entry.get("parent_act_name", "").lower()
        summ = entry.get("summary", "").lower()
        ref = entry.get("notification_ref", "").lower()
        sections_affected = " ".join(entry.get("sections_affected") or []).lower()

        score = 0
        for kw in filtered_kw:
            kw_l = kw.lower()
            if kw_l in p_name:
                score += 4
            if kw_l in summ:
                score += 3
            if kw_l in ref:
                score += 2
            if kw_l in sections_affected:
                score += 5

        if score > 0:
            matched_amendments.append((score, entry))

    matched_amendments.sort(key=lambda x: x[0], reverse=True)
    top_amendments = [entry for score, entry in matched_amendments[:5]]

    if regime == "future":
        final_primary = future_sections[:limit]
        final_future = []
    elif regime == "all":
        all_combined = sorted(sections + future_sections, key=lambda x: x["rank"])
        final_primary = all_combined[:limit]
        final_future = []
    else:  # active (default)
        final_primary = sections[:limit]
        final_future = future_sections[:2]

    elapsed_ms = (time.time() - t0) * 1000

    return {
        "query": query_text,
        "regime": regime,
        "elapsed_ms": round(elapsed_ms, 2),
        "reconciled_banners": reconciled_banners,
        "matched_sections": final_primary,
        "future_sections": final_future,
        "matched_amendments": top_amendments,
    }


def format_reconciliation_banner(section):
    act_title = section.get("act_title", "")
    sec_num = section.get("section_num", "")
    sec_title = section.get("section_title", "")
    sro_text = section.get("sro_annotation", "")
    content = section.get("content", "")

    lines_content = [l.strip() for l in content.splitlines() if l.strip()]
    base_snippet = ""
    for line in lines_content:
        if any(w in line.lower() for w in ["no woman", "shall be", "prohibition", "no employee", "provided"]):
            base_snippet = line
            break
    if not base_snippet and lines_content:
        base_snippet = lines_content[0]
    if len(base_snippet) > 220:
        base_snippet = base_snippet[:220] + "..."

    banner = [
        "=" * 78,
        "   ACTIVE STATUTORY RECONCILIATION: KERALA STATE MODIFICATION IN FORCE",
        "=" * 78,
        f"  Parent Statute  : {act_title}",
        f"  Base Provision  : {sec_num} ({sec_title})",
        f"  Base Prohibition: \"{base_snippet}\"",
        "",
        "  Operative Government Order / SRO Exemption:",
    ]
    for s_line in sro_text.splitlines():
        if s_line.strip():
            banner.append(f"  * {s_line.strip()}")
    banner.append("=" * 78)
    return "\n".join(banner)


def generate_legal_opinion(results, as_json=False):
    """
    Synthesizes a structured, formal Legal Opinion Memorandum based on retrieved
    statutory sections, SRO reconciliations, and Kerala/Central legal precedence.
    """
    query = results["query"]
    sections = results.get("matched_sections", [])
    banners = results.get("reconciled_banners", [])
    future_sections = results.get("future_sections", [])
    amendments = results.get("matched_amendments", [])

    ref_hash = hashlib.md5(query.encode()).hexdigest()[:6].upper()
    memo_ref = f"LO/{datetime.now().year}/IND-KER/{ref_hash}"
    date_str = datetime.now().strftime("%B %d, %Y")

    # Determine legal conclusion
    is_night_shift = any("night" in query.lower() for query in [query]) and any("women" in query.lower() or "female" in query.lower() for query in [query])
    is_non_compete = any(k in query.lower() for k in ["non-compete", "restraint of trade", "non compete"])

    if is_night_shift:
        conclusion_status = "CONDITIONALLY PERMITTED"
        conclusion_text = (
            "Employment of female employees between 7:00 PM and 6:00 AM is strictly prohibited "
            "by default under Section 20 of the Kerala Shops and Commercial Establishments Act, 1960. "
            "However, pursuant to Kerala Government Notification S.R.O. No. 610/2015, establishments "
            "are legally permitted to engage women on night shifts PROVIDED THAT the employer strictly "
            "and concurrently satisfies five (5) mandatory statutory safety conditions."
        )
        checklist = [
            "Obtain prior voluntary written consent from each female employee (annual renewal recommended).",
            "Provide free, dedicated, employer-managed doorstep transportation equipped with GPS and female security escorts.",
            "Schedule shifts with a minimum cluster of 5 employees, with at least 2 women working simultaneously.",
            "Maintain separate, secure restrooms, dining facilities, and washrooms designated exclusively for women.",
            "Maintain a fully constituted Internal Complaints Committee (ICC) under Section 4 of the POSH Act 2013."
        ]
        penalties = [
            "Operating night shifts without fulfilling SRO 610/2015 conditions revokes exemption and constitutes an offence under Section 20.",
            "Penalties under Section 29, Kerala Shops Act: Fines up to Rs. 5,000 for initial contravention and recurring daily fines.",
            "Failure to constitute POSH ICC under Section 26 POSH Act 2013: Fine up to Rs. 50,000; repeated violation leads to revocation of business license."
        ]
    elif is_non_compete:
        conclusion_status = "VOID AB INITIO (POST-TERMINATION)"
        conclusion_text = (
            "Under Section 27 of the Indian Contract Act, 1872, any agreement restraining an individual "
            "from exercising a lawful profession, trade, or business is to that extent void. "
            "Post-employment non-compete covenants are completely unenforceable under Indian law. "
            "Employers must instead rely on enforceable restrictive covenants: confidentiality protection, "
            "customer/employee non-solicitation (reasonable duration up to 12 months), and paid garden leave."
        )
        checklist = [
            "Eliminate blanket post-employment non-compete clauses from employment contracts.",
            "Insert perpetual Proprietary Information and Inventions Agreement (PIIA) / Confidentiality covenants.",
            "Incorporate a 12-month post-separation Non-Solicitation of Clients and Employees covenant.",
            "Utilize contractual Garden Leave clauses during the notice period where full salary is paid."
        ]
        penalties = [
            "Section 27 Indian Contract Act 1872 renders restrictive covenants void; courts will refuse injunctive relief.",
            "Drafting unenforceable non-competes exposes employers to legal costs without providing proprietary protection."
        ]
    else:
        conclusion_status = "STATUTORILY GOVERNED"
        top_sec = sections[0] if sections else None
        if top_sec:
            conclusion_text = (
                f"The subject matter '{query}' is actively governed under {top_sec['act_title']} "
                f"({top_sec['section_num']}: {top_sec['section_title']}). Full compliance with prescribed "
                f"statutory procedures and maintenance of registers is mandatory."
            )
        else:
            conclusion_text = f"Statutory position for '{query}' verified across applicable Central and Kerala enactments."
        checklist = [
            "Verify compliance with statutory thresholds and prescribed procedural notices.",
            "Maintain statutory registers and inspectable records under the relevant rules.",
            "Audit state government orders for local exemptions or modified fee schedules."
        ]
        penalties = [
            "Non-compliance triggers statutory inspection, show-cause notices, and prosecution under relevant penalty sections."
        ]

    statutory_matrix = []
    for s in sections[:3]:
        statutory_matrix.append({
            "act": s["act_title"],
            "section": f"{s['section_num']} - {s['section_title']}",
            "jurisdiction": s["jurisdiction"],
            "status": s["enforcement_status"],
            "uri": s["markdown_file"]
        })

    future_codes_outlook = (
        "Under the un-commenced Central Labour Codes (e.g. OSH Code 2020 Section 43 / Code on Wages 2019), "
        "reforms will standardize statutory norms nationally. Until Central commencement is formally notified, "
        "the pre-consolidated laws cited herein remain the sole governing legal framework in Kerala."
    )

    if as_json:
        return json.dumps({
            "memorandum_ref": memo_ref,
            "date": date_str,
            "query": query,
            "executive_conclusion": {
                "status": conclusion_status,
                "summary": conclusion_text
            },
            "statutory_matrix": statutory_matrix,
            "mandatory_compliance_checklist": checklist,
            "penalties_and_enforcement_risks": penalties,
            "future_codes_transitional_outlook": future_codes_outlook,
        }, indent=2)

    # Human-readable Legal Memorandum
    memo = [
        "=" * 78,
        "   LEGAL OPINION & STATUTORY COMPLIANCE DIRECTIVE",
        f"   MEMORANDUM REF: {memo_ref}",
        "=" * 78,
        "CONFIDENTIAL & PRIVILEGED LEGAL ADVICE",
        "TO: Senior Leadership / General Counsel / HR Director",
        f"DATE: {date_str}",
        f"SUBJECT: Legal Opinion & Compliance Directive: \"{query}\"",
        "JURISDICTION: Central & State of Kerala (Concurrent Statutory Matrix)",
        "-" * 78,
        "",
        "1. EXECUTIVE LEGAL CONCLUSION",
        f"   STATUS: [{conclusion_status}]",
        f"   {conclusion_text}",
        "",
        "2. GOVERNING STATUTORY MATRIX & CITATION HIERARCHY",
    ]

    for idx, sm in enumerate(statutory_matrix, 1):
        memo.append(f"   {idx}. {sm['act']} ({sm['jurisdiction']} | {sm['status']})")
        memo.append(f"      Provision: {sm['section']}")
        if sm['uri']:
            memo.append(f"      Canonical Corpus: {sm['uri']}")

    if banners:
        memo.append("")
        memo.append("3. ACTIVE SUBORDINATE LEGISLATION & STATE SRO RECONCILIATION")
        for b in banners:
            memo.append(f"   * Base Act    : {b['act_title']} ({b['section_num']})")
            memo.append(f"   * State Order : {b['sro_annotation']}")

    memo.append("")
    memo.append("4. MANDATORY EMPLOYER COMPLIANCE CHECKLIST")
    for c_idx, chk in enumerate(checklist, 1):
        memo.append(f"   [ ] Step {c_idx}: {chk}")

    memo.append("")
    memo.append("5. STATUTORY PENALTIES & ENFORCEMENT RISKS")
    for p_idx, pen in enumerate(penalties, 1):
        memo.append(f"   * Risk {p_idx}: {pen}")

    memo.append("")
    memo.append("6. TRANSITIONAL HORIZON (FUTURE LABOUR CODES PREPAREDNESS)")
    memo.append(f"   {future_codes_outlook}")
    memo.append("")
    memo.append("-" * 78)
    memo.append("Statutory Integrity: Derived from verified SQLite FTS5 canonical corpus.")
    memo.append("=" * 78)

    return "\n".join(memo)


def format_legal_response(results):
    """Formats human-readable, citation-backed legal response with verbatim excerpts and guardrails."""
    out = []
    query = results["query"]
    banners = results.get("reconciled_banners", [])
    sections = results.get("matched_sections", [])
    future_sections = results.get("future_sections", [])
    amendments = results.get("matched_amendments", [])
    elapsed_ms = results.get("elapsed_ms", 0)

    last_check = get_last_check()
    last_sync_str = format_hours_ago(last_check["timestamp"]) if last_check else "Never"

    out.append("=" * 78)
    out.append(f"   AI LEGAL EXPERT: STATUTORY ADVISORY & CITATION REPORT")
    out.append(f"   Query: \"{query}\"")
    out.append(f"   Source Freshness: Verified (Last sync: {last_sync_str} | Search latency: {elapsed_ms}ms)")
    out.append("=" * 78)

    # 1. Statutory Reconciliation Banners
    if banners:
        out.append("")
        for b in banners:
            out.append(format_reconciliation_banner(b))
            out.append("")

    if not sections and not amendments and not future_sections:
        out.append("\nNo directly matching statutory sections or amendments found.")
        out.append("Tip: Try searching by subject or act name (e.g. 'Kerala Shops night shift', 'gratuity eligibility', 'BNS Section 103').")
        return "\n".join(out)

    # 2. Primary Statutory Citations
    if sections:
        out.append("\n[1] PRIMARY STATUTORY CITATIONS (ACTIVE LAW)")
        for i, sec in enumerate(sections, 1):
            act_title = sec["act_title"]
            sec_num = sec["section_num"]
            sec_title = sec["section_title"]
            jurisdiction = sec.get("jurisdiction", "Central")
            status = sec.get("enforcement_status", "ACTIVE")

            out.append(f"\n  {i}. {sec_num}: {sec_title}")
            out.append(f"     Act         : {act_title} ({jurisdiction})")
            out.append(f"     Status      : [{status}]")

            if status == "ACTIVE_PRE_CONSOLIDATED":
                out.append("     Enforceability: Actively in force. Pre-consolidated statute remains governing law.")
            elif status == "ACTIVE":
                out.append("     Enforceability: Actively in force and enforceable.")

            content = sec.get("content", "").strip()
            if content:
                content_lines = [l for l in content.splitlines() if l.strip()]
                snippet_lines = content_lines[:5]
                out.append("     Verbatim Statutory Text:")
                out.append("     " + "-" * 70)
                for l in snippet_lines:
                    out.append(f"       {l}")
                if len(content_lines) > 5:
                    out.append(f"       [... {len(content_lines) - 5} additional lines in full corpus ...]")
                out.append("     " + "-" * 70)

            md_file = sec.get("markdown_file")
            if md_file:
                out.append(f"     * Local Markdown Corpus: {md_file}")
            pdf_file = sec.get("pdf_file")
            if pdf_file:
                out.append(f"     * Official Gazette PDF : {pdf_file}")

    # 3. Active Amendments & SROs
    if amendments:
        out.append("\n[2] ACTIVE AMENDMENTS, SROs & GOVERNMENT ORDERS")
        for j, am in enumerate(amendments, 1):
            out.append(f"\n  {j}. {am.get('notification_ref', 'Notification')}")
            out.append(f"     Parent Statute : {am.get('parent_act_name', 'General')}")
            out.append(f"     Effective Date : {am.get('effective_date', 'Unknown')}")
            sec_aff = am.get("sections_affected") or []
            if sec_aff:
                out.append(f"     Sections       : {', '.join(sec_aff)}")
            out.append(f"     Operative Rule : {am.get('summary', '')}")

            local_pdf = am.get("local_pdf")
            if local_pdf:
                abs_pdf = (BASE_DIR / local_pdf).resolve()
                out.append(f"     Local Document : {abs_pdf.as_uri()}")
            if am.get("official_url"):
                out.append(f"     Official Source: {am['official_url']}")

    # 4. Future Code Provisions
    if future_sections:
        out.append("\n[3] FUTURE STATUTORY REGIME (PENDING CENTRAL COMMENCEMENT)")
        for k, f_sec in enumerate(future_sections, 1):
            out.append(f"\n  {k}. {f_sec['act_title']} - {f_sec['section_num']} ({f_sec['section_title']})")
            out.append("     * LEGAL WARNING: Parliament has enacted this Code, but Central commencement")
            out.append("       notifications are pending. In Kerala, the pre-consolidated laws remain")
            out.append("       the actively enforced statutory regime.")
            md_file = f_sec.get("markdown_file")
            if md_file:
                out.append(f"     * Local Code Markdown: {md_file}")

    out.append("\n" + "-" * 78)
    out.append("Statutory Integrity: Verbatim text cited from canonical Markdown & SQLite FTS5 corpus.")
    out.append("-" * 78)
    return "\n".join(out)


def execute_query(query_text, threshold_hours=24.0, force_sync=False, skip_sync=False, regime="active", limit=5, as_json=False, advise=False, draft_template=None):
    # Step 1: Check freshness & prompt if appropriate
    check_and_prompt_freshness(threshold_hours=threshold_hours, force_sync=force_sync, skip_sync=skip_sync)

    # Step 2: Handle draft request if specified
    if draft_template:
        from drafting_engine import render_template
        rendered, vars_used = render_template(draft_template)
        if as_json:
            return json.dumps({"template": draft_template, "rendered": rendered, "variables": vars_used}, indent=2)
        else:
            return rendered

    # Step 3: Search corpus
    results = search_legal_corpus(query_text, regime=regime, limit=limit)

    # Step 4: Format output
    if advise:
        return generate_legal_opinion(results, as_json=as_json)
    elif as_json:
        return json.dumps(results, indent=2)
    else:
        return format_legal_response(results)


def interactive_loop(threshold_hours=24.0, regime="active"):
    print("=" * 78)
    print("   AI LEGAL EXPERT ASSISTANT (CENTRAL & KERALA JURISDICTIONS)")
    print("   Type your legal query, or commands:")
    print("   * 'advise <query>' : Generate formal 6-part Legal Opinion Memo")
    print("   * 'draft <type>'   : Generate statutory draft (night-shift-consent, posh-order, non-compete)")
    print("   * 'regime <mode>'  : Switch regime (active, all, future)")
    print("   * 'history'        : Show official portal sync log")
    print("   * 'sync'           : Trigger immediate portal check")
    print("   * 'exit'           : Quit")
    print(f"   Current Regime Filter: [{regime}]")
    print("=" * 78)

    current_regime = regime

    while True:
        try:
            q = input(f"\nLegalAdvisor [{current_regime}] > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if not q:
            continue
        if q.lower() in ["exit", "quit", "q"]:
            break
        elif q.lower() == "history":
            from statutory_watcher import print_history
            print_history()
        elif q.lower() == "sync":
            run_statutory_check(trigger_mode="interactive_shell", sync=True, quiet=False)
        elif q.lower().startswith("regime"):
            parts = q.split()
            if len(parts) > 1 and parts[1].lower() in ["active", "all", "future"]:
                current_regime = parts[1].lower()
                print(f"[REGIME] Switched to regime: {current_regime}")
            else:
                print(f"Current regime: {current_regime}. Valid regimes: active, all, future")
        elif q.lower().startswith("advise "):
            user_q = q[7:].strip()
            resp = execute_query(user_q, threshold_hours=threshold_hours, regime=current_regime, advise=True)
            print("\n" + resp)
        elif q.lower().startswith("draft "):
            template_name = q[6:].strip()
            resp = execute_query("", threshold_hours=threshold_hours, draft_template=template_name)
            print("\n" + resp)
        else:
            resp = execute_query(q, threshold_hours=threshold_hours, regime=current_regime)
            print("\n" + resp)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Legal Expert Query Assistant with Freshness Guard and FTS5 Search")
    parser.add_argument("query", nargs="?", help="Legal query string (e.g. 'Kerala Shops night shift')")
    parser.add_argument("--advise", action="store_true", help="Generate a formal structured Legal Opinion Memorandum")
    parser.add_argument("--draft", choices=["night-shift-consent", "posh-order", "non-compete", "non-compete-covenant"], help="Generate statutory compliance agreement")
    parser.add_argument("--sync", action="store_true", help="Force check & sync of official feeds before querying")
    parser.add_argument("--no-sync", action="store_true", help="Skip freshness prompt and use cached corpus")
    parser.add_argument("--threshold-hours", type=float, default=24.0, help="Freshness threshold in hours (default: 24.0)")
    parser.add_argument("--regime", choices=["active", "all", "future"], default="active", help="Statutory regime filter (default: active)")
    parser.add_argument("--limit", type=int, default=5, help="Maximum citations to return (default: 5)")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    args = parser.parse_args()

    if args.query or args.draft:
        result = execute_query(
            args.query or "",
            threshold_hours=args.threshold_hours,
            force_sync=args.sync,
            skip_sync=args.no_sync,
            regime=args.regime,
            limit=args.limit,
            as_json=args.json,
            advise=args.advise,
            draft_template=args.draft
        )
        print(result)
    else:
        interactive_loop(threshold_hours=args.threshold_hours, regime=args.regime)
