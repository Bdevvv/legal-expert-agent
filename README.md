# Indian Legal Expert Agent

Autonomous legal research, statutory reconciliation, and contract-drafting toolkit for **Indian Central** and **Kerala State** laws. Ships with a pre-indexed SQLite FTS5 corpus (`corpus.db`, **26,897 sections across 101 statutes**) and 101 verbatim Markdown acts (`corpus_markdown/`) so you can clone and run it immediately on any **macOS, Linux, or Windows** PC with zero external Python dependencies for the core CLI.

---

## Key Capabilities

- **Instant Sub-15ms Statutory Search**: Full-text BM25 retrieval across 101 Indian Central & Kerala State Acts (`legal_query.py`), operating strictly in read-only SQLite URI mode (`?mode=ro`).
- **Executive Legal Opinion Memos (`--advise`)**: Generates structured 6-part compliance opinions grounded in verbatim legislative sections.
- **Kerala State SRO Reconciliation**: Reconciles state subordinate legislation (such as *S.R.O. No. 610/2015* permitting night shifts for women under 5 mandatory safeguards) against parent statutory prohibitions (Section 20 of the *Kerala Shops and Commercial Establishments Act, 1960*).
- **Dual-Regime Currency Guardrails**: Distinguishes actively enforced pre-consolidated Labour Acts (*Minimum Wages Act 1948*, *Industrial Disputes Act 1947*, *Factories Act 1948*, *Payment of Gratuity Act 1972*) from un-commenced Central Labour Codes (2019–2020), while applying the active Criminal Law Codes (*BNS 2023*, *BNSS 2023*, *BSA 2023*).
- **Statutory Contract & Order Drafting (`drafting_engine.py`)**: Renders compliant templates (`night-shift-consent`, `posh-order`, `non-compete-covenant` adhering to Section 27 of the *Indian Contract Act, 1872*).
- **Rust Statutory Watcher Daemon (`watcher_daemon/`)**: Optional high-speed Rust CLI/daemon that monitors official Kerala Labour Commissionerate feeds for new Government Orders and Minimum Wage notifications.
- **Discord Cloud Legal Bot (`cloud_legal_agent/`)**: Optional self-hosted Discord bot with `/advise`, `/draft`, `/search`, voice-note transcription (Groq Whisper), SQLite multi-turn thread memory, and OpenRouter + Groq LLM failover.

---

## Quick Start (Any PC: macOS, Linux, Windows)

### 1. Clone the Repository

```bash
git clone https://github.com/Bdevvv/legal-expert-agent.git
cd legal-expert-agent
```

### 2. Verify & Install (`python3` 3.10+ Required)

**macOS / Linux:**
```bash
./install.sh
```
*(Or run `python3 install.py --dry-run` first to validate without creating symlinks or `~/.local/bin/legal-advisor`.)*

**Windows (PowerShell):**
```powershell
.\install.ps1
```

What `install.py` checks automatically:
- Python 3.10+ and built-in SQLite FTS5 support
- `corpus.db` integrity (`PRAGMA integrity_check`) and all 26,897 sections / 101 Acts
- 101 Markdown files in `corpus_markdown/`
- End-to-end CLI smoke test (Section 20 + SRO 610/2015)
- Optional global `legal-advisor` CLI shim and Antigravity plugin registration (`--no-plugin` / `--no-bin` to skip)

### 3. Run Queries & Draft Documents

Works directly with standard `python3` or [`uv`](https://docs.astral.sh/uv/) (PEP 723 inline metadata):

```bash
# Verbatim statutory search
python3 legal_query.py "Section 27 restraint of trade non compete" --no-sync

# Formal 6-part Legal Opinion Memorandum
python3 legal_query.py "Kerala Shops night shift women" --advise --no-sync

# Machine-readable JSON output
uv run legal_query.py "Payment of Gratuity 5 years" --advise --json --no-sync

# Draft a compliant agreement or POSH order
python3 drafting_engine.py night-shift-consent --company "Acme India Pvt Ltd" --employee "Ananya Nair"
python3 drafting_engine.py posh-order --company "Acme India Pvt Ltd"
python3 drafting_engine.py non-compete-covenant --company "Acme India Pvt Ltd" --employee "Rohan Menon"
```

---

## Optional Components

### Rust Statutory Watcher Daemon (`watcher_daemon/`)

Monitors Kerala Labour Commissionerate feeds and updates `amendments_ledger.json`:

```bash
cd watcher_daemon
cargo build --release
./target/release/watcher_daemon --check-only
./target/release/watcher_daemon --query "Minimum Wages"
```

*(A zero-dependency Python fallback is also available via `python3 statutory_watcher.py --check-only`.)*

### Discord Cloud Bot (`cloud_legal_agent/`)

1. Copy the template environment file and add your own API tokens:
   ```bash
   cp cloud_legal_agent/.env.example cloud_legal_agent/.env
   ```
2. Fill in `DISCORD_BOT_TOKEN`, `OPENROUTER_API_KEY` (and optionally `GROQ_API_KEY`, `FIREBASE_PROJECT_ID`).
3. Run locally or via Docker from the repository root:
   ```bash
   ./cloud_legal_agent/deploy.sh local
   # or with Docker:
   ./cloud_legal_agent/deploy.sh docker
   ```

See [cloud_legal_agent/README.md](cloud_legal_agent/README.md) and [cloud_legal_agent/REPLICATION_MANUAL.md](cloud_legal_agent/REPLICATION_MANUAL.md) for full Discord setup, GCP deployment, and architecture details.

---

## Repository Structure

```text
.
├── legal_query.py             # Core CLI search & 6-part legal advisory engine
├── drafting_engine.py         # Statutory agreement & committee order renderer
├── statutory_watcher.py       # Python statutory feed watcher & audit logger
├── amendments_digest.py       # Markdown amendment digest generator
├── install.py / .sh / .ps1    # Cross-platform validator & installer
├── corpus.db                  # Pre-indexed SQLite FTS5 database (26,897 sections)
├── corpus_markdown/           # 101 verbatim statutory Acts across 11 folders
├── templates/drafts/          # Statutory Markdown contract templates
├── watcher_daemon/            # Rust statutory notification watcher daemon
├── cloud_legal_agent/         # Discord Cloud Legal Bot + unit tests
├── scripts/
│   ├── build_corpus.py        # Rebuilds corpus_markdown/ & corpus.db from PDFs
│   └── package_release.py     # Builds compact distributable tarball
├── LEGAL_OKF.md               # Constitutional & statutory precedence reference
├── AGENTS.md / rules/         # Agent statutory guardrails & instructions
└── skills/                    # Antigravity skill definition
```

---

## License & Disclaimer

Released under the **MIT License** (see `plugin.json`). This software provides statutory lookup and compliance drafting grounded in public Indian legislative texts and does not constitute formal attorney-client legal representation.
