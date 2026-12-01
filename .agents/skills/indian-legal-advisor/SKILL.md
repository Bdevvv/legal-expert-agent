---
name: indian-legal-advisor
description: >-
  Expert AI legal advisor and compliance assistant for Indian Central and Kerala State laws.
  Searches 101 statutory acts and 26,897 sections across labour, corporate, commercial, tax,
  IP, environmental, and criminal law. Generates structured formal legal opinion memoranda
  (--advise), reconciles state government orders (SROs) against parent acts, audits compliance
  checklists, and drafts legally enforceable contracts and consent forms (--draft).
---

# Indian Legal Advisor Skill

This skill empowers Antigravity agents to advise on Indian Central and Kerala State legal questions, audit corporate compliance, reconcile conflicting statutes, and draft legally enforceable contracts and statutory consent instruments.

---

## Quick Reference Commands

Execute statutory queries via the local zero-dependency CLI engine:

```bash
# 1. Standard Verbatim Citation Query
uv run "${LEGAL_CORPUS_ROOT:-.}/legal_query.py" "<query>" --no-sync

# 2. Executive Legal Opinion Memorandum (Structured 6-Part Memo)
uv run "${LEGAL_CORPUS_ROOT:-.}/legal_query.py" "<query>" --advise --no-sync

# 3. Machine-Readable Structured JSON Advisory Output
uv run "${LEGAL_CORPUS_ROOT:-.}/legal_query.py" "<query>" --advise --json --no-sync

# 4. Generate Enforceable Legal Agreements / Declarations
uv run "${LEGAL_CORPUS_ROOT:-.}/legal_query.py" "<query>" --draft night-shift-consent --no-sync
```

---

## When to Activate This Skill

Activate this skill whenever the user or task involves:
1. **Labour & Employment Law Compliance** in India or Kerala (wages, working hours, night shifts, overtime, gratuity, provident fund, ESI, leave, holidays, bonus).
2. **Corporate & Commercial Contracts** (non-compete clauses, non-solicitation, NDAs, arbitration clauses, specific relief, limitations, stamp duty).
3. **Statutory Reconciliations**: Reconciling state government orders (SROs) and exemptions against blanket prohibitions in primary acts (e.g. Kerala Shops Act Section 20 vs SRO 610/2015).
4. **Labour Codes Transitional Advisory**: Distinguishing between active pre-consolidated laws and un-commenced Central Labour Codes (2019/2020).
5. **Workplace Safety & POSH**: Constituting Internal Complaints Committees (ICC), employer mandatory policies, and annual reporting under POSH Act 2013.

---

## Mandatory Legal Hierarchy & Guardrails

### 1. The Statutory Currency Protocol
- **Parliament has enacted the 4 Central Labour Codes** (*Code on Wages 2019*, *IR Code 2020*, *Social Security Code 2020*, *OSH Code 2020*).
- **Commencement notifications remain pending.**
- **MANDATORY**: In Kerala and across India, the pre-consolidated Acts (*Minimum Wages Act 1948*, *Industrial Disputes Act 1947*, *Factories Act 1948*, *Payment of Gratuity Act 1972*) remain the **sole active, binding, and enforceable law**.
- Always cite the pre-consolidated act as active law. Any reference to the 2019/2020 Codes must be flagged as a future transitional regime.

### 2. Kerala State SRO Precedence
- Under Article 246/254 of the Constitution, state enactments and executive SROs prevail within the State of Kerala.
- **Night Shift Employment of Women**:
  - *Base Law*: Section 20 of *Kerala Shops and Commercial Establishments Act 1960* prohibits work between 7:00 PM and 6:00 AM.
  - *Operative Exemption*: Under *S.R.O. No. 610/2015*, employment is permitted **only** if all 5 conditions are satisfied:
    1. Employee's written consent.
    2. Free doorstep transportation with female security escorts.
    3. Shift cluster of min 5 workers (at least 2 women).
    4. Restrooms and separate washrooms.
    5. Active POSH Internal Complaints Committee.

### 3. Non-Compete Voidness (Section 27 Contract Act)
- Post-termination non-compete covenants are **void ab initio** under Section 27 of the *Indian Contract Act 1872*.
- Advise clients to use enforceable covenants: non-solicitation of clients/employees, robust confidentiality agreements, and paid garden leave during notice periods.

---

## Available Drafting Templates

Access templates via `--draft <template>` or `drafting_engine.py`:
- `night-shift-consent`: Employee Night Shift Consent & Doorstep Transport Undertaking under SRO 610/2015.
- `posh-order`: Employer Office Order Constituting POSH Internal Committee under Section 4 POSH Act 2013.
- `non-compete-covenant`: Enforceable Non-Solicitation and Confidential Information Covenant strictly complying with Section 27 Contract Act.

---

## Canonical Knowledge Hub
For the constitutional matrix, statutory precedence tables, and enforcement penalties, refer to [`LEGAL_OKF.md`](../../LEGAL_OKF.md).
