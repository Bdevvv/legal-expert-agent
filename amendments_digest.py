# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
# shortcut: generates readable markdown digest and provides AI agent runtime currency lookup; upgrade to vector metadata filtering when scaling to 10k+ rules.
import json
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
REGISTRY_FILE = BASE_DIR / "registry.json"
LEDGER_FILE = BASE_DIR / "amendments_ledger.json"
DIGEST_FILE = BASE_DIR / "AMENDMENTS_DIGEST.md"


def load_registry():
    if REGISTRY_FILE.exists():
        with open(REGISTRY_FILE, "r") as f:
            return json.load(f)
    return []


def load_ledger():
    if LEDGER_FILE.exists():
        with open(LEDGER_FILE, "r") as f:
            return json.load(f)
    return []


def get_act_enforcement_status(act_name_or_keyword):
    """Returns the legal enforcement status and guidance for an Act."""
    reg = load_registry()
    kw = act_name_or_keyword.lower()
    matches = [entry for entry in reg if kw in entry["title"].lower()]
    return matches


def get_act_amendments(act_name_or_keyword):
    """Returns all chronological amendments, SROs, and notifications affecting the Act."""
    ledger = load_ledger()
    kw = act_name_or_keyword.lower()
    return [entry for entry in ledger if kw in entry.get("parent_act_name", "").lower() or kw in entry.get("summary", "").lower()]


def generate_digest():
    reg = load_registry()
    ledger = load_ledger()

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    md = []
    md.append("# Statutory Currency & Amendment Digest")
    md.append(f"\n*Generated: {now_str}*\n")
    md.append("This digest provides the canonical status of all base legal statutes in the repository and logs recent amendments, SROs, and Government Orders across Central and Kerala jurisdictions.\n")

    md.append("## 1. Key Enforceability Transitions (Central & Kerala)")
    md.append("| Act / Code | Enactment Year | Current Enforcement Status | Active Law Enforced in Kerala |")
    md.append("| :--- | :---: | :---: | :--- |")
    md.append("| **Code on Wages, 2019** | 2019 | Pending Central Commencement Notification | Minimum Wages Act 1948 & Payment of Wages Act 1936 |")
    md.append("| **Industrial Relations Code, 2020** | 2020 | Pending Central Commencement Notification | Industrial Disputes Act 1947 & Trade Unions Act 1926 |")
    md.append("| **Code on Social Security, 2020** | 2020 | Pending Central Commencement Notification | EPF Act 1952, ESI Act 1948, Gratuity Act 1972 |")
    md.append("| **OSH & Working Conditions Code, 2020** | 2020 | Pending Central Commencement Notification | Factories Act 1948, BOCW Act 1996, Contract Labour Act 1970 |")
    md.append("| **Bharatiya Nyaya Sanhita, 2023** | 2023 | **In Force (Commenced 01-07-2024)** | Replaced Indian Penal Code, 1860 |")
    md.append("| **Bharatiya Nagarik Suraksha Sanhita, 2023** | 2023 | **In Force (Commenced 01-07-2024)** | Replaced Code of Criminal Procedure, 1973 |")
    md.append("| **Bharatiya Sakshya Adhiniyam, 2023** | 2023 | **In Force (Commenced 01-07-2024)** | Replaced Indian Evidence Act, 1872 |")
    md.append("| **Commercial Courts Act, 2015** | 2015 | **Amended (Act 28 of 2018)** | Specified value reduced to Rs. 3 Lakhs; Pre-institution mediation |")
    md.append("| **Kerala Shops & Commercial Establishments Act, 1960** | 1960 | **Active (Amended via SRO 610/2015 & GO 12/2026)** | Night shifts for women permitted under safeguards; 2026 revised fees |")

    md.append("\n## 2. Chronological Ledger of Active Amendments & SROs")
    for i, item in enumerate(ledger, 1):
        md.append(f"### {i}. {item.get('notification_ref', item.get('amendment_id'))}")
        md.append(f"- **Parent Statute**: {item.get('parent_act_name')}")
        md.append(f"- **Type**: {item.get('notification_type')}")
        md.append(f"- **Effective Date**: {item.get('effective_date')}")
        if "sections_affected" in item:
            md.append(f"- **Sections Affected**: {', '.join(item['sections_affected'])}")
        md.append(f"- **Summary**: {item.get('summary')}")
        if "local_pdf" in item:
            md.append(f"- **Local PDF**: [`{item['local_pdf']}`]({item['local_pdf']})")
        if "official_url" in item:
            md.append(f"- **Official Gazette Link**: {item['official_url']}")
        md.append("")

    md.append("## 3. How the AI Legal Advisor Uses This Ledger")
    md.append("1. **Pre-Query Guard**: Before providing legal opinions or drafting clauses, the agent queries `get_act_enforcement_status` to ensure it distinguishes between enacted-but-pending codes (e.g. 4 Labour Codes) and active enforceable acts.")
    md.append("2. **Section Interception**: When retrieving statutory sections (e.g., Section 20 of Kerala Shops Act), the agent intercepts matching entries from `amendments_ledger.json` to incorporate mandatory compliance rules (e.g., SRO 610/2015 transport and security conditions).")
    md.append("3. **Periodic Sync**: The automated watcher (`statutory_watcher.py`) scans official state and central feeds to flag and ingest new gazette notifications.\n")

    content = "\n".join(md)
    with open(DIGEST_FILE, "w") as f:
        f.write(content)

    print(f"AMENDMENTS_DIGEST.md generated successfully ({len(content)} bytes).")
    return DIGEST_FILE


if __name__ == "__main__":
    generate_digest()
