# Operational Knowledge File: Indian Legal Architecture & Advisory Framework (LEGAL_OKF)

## 1. Constitutional & Jurisdictional Hierarchy

The Indian legal system operates on a quasi-federal constitutional structure:
* **Seventh Schedule (Legislative Lists)**:
  * **List I (Union List)**: Central Parliament has exclusive jurisdiction (Income Tax, Customs, Foreign Exchange, Patents/Trademarks, Banking, Corporate Affairs).
  * **List III (Concurrent List)**: Central and State legislatures have concurrent powers (Labour, Industrial Disputes, Social Security, Trade Unions, Criminal Law, Contracts, Civil Procedure).
  * **Article 254 Precedence Doctrine**: In the Concurrent List, Central Parliamentary Acts generally supersede State Acts, *except* where a State enactment has received Presidential Assent (e.g., Kerala state amendments to labour statutes).

### Priority of Enactments in Kerala
1. **Constitution of India**: Supreme law.
2. **Central Statutes with Presidential Assent**: Overrides conflicting state laws.
3. **Kerala State Statutes**: (e.g., *Kerala Shops and Commercial Establishments Act, 1960*; *Kerala Headload Workers Act, 1978*; *Kerala Recognition of Trade Unions Act, 2010*).
4. **State Subordinate Legislation**: Statutory Rules and Orders (S.R.O.s) and Government Orders (G.O.s) issued by the Government of Kerala / Labour Commissionerate.

---

## 2. Statutory Transition Matrix (Dual-Regime Currency)

> [!IMPORTANT]
> **Active Law vs Pending Codes**:
> Although Parliament passed the Four Labour Codes in 2019–2020, they remain **pending Central commencement notifications** as of 2026. In the State of Kerala, pre-consolidated Acts remain the **actively enforced law**.

| Domain | Parliament Enactment (Pending Central Commencement) | Active Ground Law Enforced in Kerala |
| :--- | :--- | :--- |
| **Wages & Remuneration** | Code on Wages, 2019 | Minimum Wages Act, 1948 & Payment of Wages Act, 1936 |
| **Industrial Relations** | Industrial Relations Code, 2020 | Industrial Disputes Act, 1947 & Trade Unions Act, 1926 |
| **Social Security** | Code on Social Security, 2020 | EPF & MP Act 1952, ESI Act 1948, Payment of Gratuity Act 1972 |
| **Safety & Conditions** | OSH & Working Conditions Code, 2020 | Factories Act 1948, Contract Labour Act 1970, Kerala Shops Act 1960 |
| **Criminal Law (Transition Complete)** | **Bharatiya Nyaya Sanhita, 2023** (BNS) | **In Force (01-07-2024)** — Replaced Indian Penal Code, 1860 |
| **Criminal Procedure** | **Bharatiya Nagarik Suraksha Sanhita, 2023** (BNSS) | **In Force (01-07-2024)** — Replaced CrPC, 1973 |
| **Evidence & Admissibility** | **Bharatiya Sakshya Adhiniyam, 2023** (BSA) | **In Force (01-07-2024)** — Replaced Indian Evidence Act, 1872 |

---

## 3. Statutory Drafting & Advisory Guardrails

### A. Employment & Restrictive Covenants
* **Section 27, Indian Contract Act, 1872**:
  * **Absolute Voidness of Non-Competes**: Post-termination non-compete covenants are completely void and unenforceable against employees in India, regardless of geographic narrowness or time limits (*Percept D'Mark (India) Pvt. Ltd. v. Zaheer Khan (2006)*; *Niranjan Shankar Golikari (1967)*).
  * **Enforceable Covenants**: Non-solicitation of clients/employees and strict confidentiality covenants *during and after* employment are legally valid.
* **Section 18, Kerala Shops and Commercial Establishments Act, 1960**:
  * **Notice of Dismissal**: An employee with 6+ months continuous service cannot be dismissed without 1 month's notice in writing or 1 month's wages in lieu thereof, except for misconduct supported by satisfactory inquiry.
* **Section 20, Kerala Shops Act & S.R.O. No. 610/2015**:
  * **Women Night Shifts**: Women can work between 7:00 PM and 6:00 AM only if the employer provides:
    1. Dedicated doorstep-to-doorstep transportation.
    2. Minimum working group of 5 employees (at least 2 women).
    3. Security guards and dedicated rest/crèche facilities.

### B. POSH Act Compliance (Internal Committee)
* **Section 4, POSH Act, 2013**:
  * Mandatory for every establishment with 10+ employees.
  * Composition:
    - **Presiding Officer**: Senior woman employee.
    - **Members**: >= 2 employees committed to women's causes / legal knowledge.
    - **External Member**: 1 member from NGO or association committed to women's safety.
    - **Gender Quota**: At least 50% of total ICC members must be women.

### C. Gratuity & Retrenchment
* **Section 4, Payment of Gratuity Act, 1972**:
  * Threshold: 5 years continuous service (waived on death/disablement).
  * Calculation formula: `(15 * Last Drawn Basic Pay * Completed Years) / 26`.
* **Section 25F, Industrial Disputes Act, 1947**:
  * Retrenchment requires: (a) 1 month notice or pay in lieu; (b) 15 days average pay per completed year of service; (c) notice to the appropriate state labour authority.

---

## 4. Citation & Navigation Standard

When advising or drafting, citations must adhere to the canonical structure:
1. **Primary Statute**: `[Act Title], [Section X]` (e.g. *Kerala Shops and Commercial Establishments Act, 1960, Section 20*).
2. **Operative SRO / Amendment**: Include notification number and effective date (e.g. *S.R.O. No. 610/2015*).
3. **Local Corpus Pointer**: Link directly to `corpus_markdown/<category>/<act_filename>.md`.
4. **Currency Note**: Specify if the law is `ACTIVE (IN FORCE)` or `PENDING CENTRAL COMMENCEMENT`.

---

## 5. System Architecture & Cross-Platform Distribution

### Runtime Invariants
* **Zero External Dependencies**: Pure Python 3.10+ standard library (`sqlite3`, `json`, `argparse`, `pathlib`, `re`).
* **Zero Runtime ETL**: Ships with pre-indexed `corpus.db` (39.6 MB, 26,897 sections) and 101 Markdown Acts (20 MB). Target machines do not require Tesseract OCR, Poppler, or compilers.
* **Read-Only SQLite URI Mode**: Connects via `file:{path}?mode=ro` with `uri=True` to guarantee fail-safe concurrent execution across read-only mounts or multi-user file systems.
* **Antigravity Plugin Standard**: Root `plugin.json`, `rules/AGENTS.md`, and `skills/indian-legal-advisor/SKILL.md`.
* **Compact Distribution Tarball**: `dist/indian-legal-agent-v1.0.0.tar.gz` (18.99 MB compressed; includes SHA-256 integrity verification).

### Primary CLI Commands
* Formal Opinion Memo: `python3 legal_query.py "<query>" --advise --no-sync`
* Machine-Readable JSON: `python3 legal_query.py "<query>" --advise --json --no-sync`
* Global CLI Executable: `legal-advisor "<query>"`
* Statutory Drafting: `python3 drafting_engine.py night-shift-consent --company "TechCorp" --employee "Ananya Nair"`
* Cross-Platform Installer: `python3 install.py` (or `install.sh` / `install.ps1`)
