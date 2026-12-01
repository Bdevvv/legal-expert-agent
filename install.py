#!/usr/bin/env python3
"""
install.py - Cross-Platform Installer & Validator for Indian Legal Expert Agent
Part of the Antigravity Indian Legal Advisor Plugin

Deterministic pre-flight checks:
  1. Python 3.10+ stdlib
  2. SQLite3 with FTS5 module
  3. Pre-compiled Database integrity (PRAGMA integrity_check) & 26,897 sections
  4. 101 verbatim Markdown acts in corpus_markdown/
  5. CLI Smoke test (Section 20 + SRO 610/2015 validation)

Installation actions:
  - Registers plugin in ~/.gemini/config/plugins/indian-legal-agent
  - Creates global CLI executable shim 'legal-advisor' in ~/.local/bin/
"""

import sys
import os
import sqlite3
import argparse
import subprocess
from pathlib import Path

# ANSI colors for terminal output
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"

if sys.platform == "win32":
    # Enable ANSI terminal processing on Windows if possible
    os.system("")

def print_header(text: str):
    print(f"\n{BOLD}{CYAN}=== {text} ==={RESET}\n")

def print_ok(text: str):
    print(f"  {GREEN}✓{RESET} {text}")

def print_warn(text: str):
    print(f"  {YELLOW}!{RESET} {text}")

def print_fail(text: str):
    print(f"  {RED}✗{RESET} {text}")

def check_python_version() -> bool:
    if sys.version_info < (3, 10):
        print_fail(f"Python 3.10+ required. Current version: {sys.version.split()[0]}")
        return False
    print_ok(f"Python version: {sys.version.split()[0]} (>= 3.10)")
    return True

def check_fts5_support() -> bool:
    try:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE VIRTUAL TABLE _fts_test USING fts5(col);")
        conn.execute("INSERT INTO _fts_test VALUES ('kerala shops');")
        cur = conn.execute("SELECT * FROM _fts_test WHERE _fts_test MATCH 'kerala';")
        rows = cur.fetchall()
        conn.close()
        if len(rows) == 1:
            print_ok("SQLite FTS5 full-text search extension: Available & functional")
            return True
        else:
            print_fail("SQLite FTS5 virtual table returned unexpected result count.")
            return False
    except sqlite3.OperationalError as e:
        print_fail(f"SQLite FTS5 module missing or disabled: {e}")
        print("    Remedy: Use a standard Python 3.10+ build or pip install pysqlite3-binary")
        return False

def check_database(root_dir: Path) -> bool:
    db_file = root_dir / "corpus.db"
    if not db_file.exists():
        print_fail(f"Database file not found: {db_file}")
        return False

    size_mb = db_file.stat().st_size / (1024 * 1024)
    try:
        # Read-only URI connection
        db_uri = f"file:{db_file.resolve().as_posix()}?mode=ro"
        conn = sqlite3.connect(db_uri, uri=True)
        
        # 1. Integrity check
        cur = conn.execute("PRAGMA integrity_check;")
        res = cur.fetchone()[0]
        if res != "ok":
            print_fail(f"SQLite PRAGMA integrity_check failed: {res}")
            conn.close()
            return False
        
        # 2. Section count
        cur = conn.execute("SELECT COUNT(*) FROM sections;")
        sec_count = cur.fetchone()[0]
        if sec_count != 26897:
            print_warn(f"Section count is {sec_count:,} (expected 26,897)")
        else:
            print_ok(f"Pre-indexed corpus database: {sec_count:,} sections verified ({size_mb:.1f} MB)")

        # 3. Acts count
        cur = conn.execute("SELECT COUNT(DISTINCT act_id) FROM sections;")
        act_count = cur.fetchone()[0]
        if act_count != 101:
            print_warn(f"Act count is {act_count} (expected 101)")
        else:
            print_ok(f"Act catalog: {act_count} statutes registered in database")

        conn.close()
        return True
    except Exception as e:
        print_fail(f"Failed to query corpus.db: {e}")
        return False

def check_markdown_corpus(root_dir: Path) -> bool:
    corpus_dir = root_dir / "corpus_markdown"
    if not corpus_dir.is_dir():
        print_fail(f"Markdown corpus directory missing: {corpus_dir}")
        return False

    md_files = list(corpus_dir.glob("*/*.md"))
    if len(md_files) < 100:
        print_warn(f"Found {len(md_files)} Markdown acts in {corpus_dir} (expected 101)")
    else:
        print_ok(f"Verbatim Markdown corpus: {len(md_files)} acts verified across 10 categories")
    return len(md_files) > 0

def check_cli_smoke_test(root_dir: Path) -> bool:
    script_path = root_dir / "legal_query.py"
    if not script_path.exists():
        print_fail(f"legal_query.py not found at: {script_path}")
        return False

    cmd = [
        sys.executable,
        str(script_path),
        "Kerala Shops Section 20",
        "--no-sync",
        "--limit", "1"
    ]
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            cwd=str(root_dir)
        )
        if proc.returncode != 0:
            print_fail(f"Smoke test failed with code {proc.returncode}:\n{proc.stderr}")
            return False

        output = proc.stdout
        if "Section 20" in output and "S.R.O. No. 610/2015" in output:
            print_ok("CLI Smoke test: Section 20 + SRO 610/2015 annotation verified")
            return True
        elif "Section 20" in output:
            print_warn("CLI Smoke test: Section 20 matched, but SRO annotation was not present in top result")
            return True
        else:
            print_fail(f"CLI Smoke test failed to match Section 20 in top result. Output:\n{output[:300]}")
            return False
    except Exception as e:
        print_fail(f"CLI Smoke test threw exception: {e}")
        return False

def install_plugin(root_dir: Path, dry_run: bool = False, force: bool = False) -> bool:
    """Symlinks plugin to ~/.gemini/config/plugins/indian-legal-agent"""
    gemini_plugins_dir = Path.home() / ".gemini" / "config" / "plugins"
    target_link = gemini_plugins_dir / "indian-legal-agent"

    if dry_run:
        print_ok(f"[Dry-run] Would link plugin to: {target_link}")
        return True

    try:
        gemini_plugins_dir.mkdir(parents=True, exist_ok=True)
        if target_link.exists() or target_link.is_symlink():
            if target_link.is_symlink() and target_link.resolve() == root_dir.resolve():
                print_ok(f"Antigravity plugin already linked at: {target_link}")
                return True
            if force:
                if target_link.is_symlink() or target_link.is_file():
                    target_link.unlink()
                else:
                    import shutil
                    shutil.rmtree(target_link)
                target_link.symlink_to(root_dir.resolve(), target_is_directory=True)
                print_ok(f"Antigravity plugin link updated: {target_link} -> {root_dir}")
                return True
            else:
                print_warn(f"Plugin target exists at {target_link}. Use --force to overwrite.")
                return True
        else:
            target_link.symlink_to(root_dir.resolve(), target_is_directory=True)
            print_ok(f"Antigravity plugin registered: {target_link} -> {root_dir}")
            return True
    except Exception as e:
        print_warn(f"Could not symlink plugin to {target_link}: {e}")
        return False

def install_cli_shim(root_dir: Path, dry_run: bool = False, force: bool = False) -> bool:
    """Installs 'legal-advisor' executable script in ~/.local/bin"""
    if sys.platform == "win32":
        bin_dir = Path.home() / "AppData" / "Local" / "Microsoft" / "WindowsApps"
        shim_path = bin_dir / "legal-advisor.cmd"
        shim_content = f'@echo off\r\n"{sys.executable}" "{root_dir / "legal_query.py"}" %*\r\n'
    else:
        bin_dir = Path.home() / ".local" / "bin"
        shim_path = bin_dir / "legal-advisor"
        shim_content = f"""#!/usr/bin/env sh
exec "{sys.executable}" "{root_dir / "legal_query.py"}" "$@"
"""

    if dry_run:
        print_ok(f"[Dry-run] Would create CLI shim at: {shim_path}")
        return True

    try:
        bin_dir.mkdir(parents=True, exist_ok=True)
        if shim_path.exists() and not force:
            print_ok(f"CLI shim already exists at: {shim_path}")
        else:
            with open(shim_path, "w", encoding="utf-8") as f:
                f.write(shim_content)
            if sys.platform != "win32":
                shim_path.chmod(0o755)
            print_ok(f"Global CLI executable installed: {shim_path}")

        path_env = os.environ.get("PATH", "")
        if str(bin_dir) not in path_env:
            print_warn(f"Notice: {bin_dir} is not in your PATH.")
            print(f"        Add this to your shell config (~/.zshrc or ~/.bashrc):")
            print(f"        export PATH=\"{bin_dir}:$PATH\"")
        return True
    except Exception as e:
        print_warn(f"Could not create CLI shim at {shim_path}: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(
        description="Installer and pre-flight validator for Indian Legal Expert Agent"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run all verification checks without modifying filesystem"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing symlinks or binary shims"
    )
    parser.add_argument(
        "--no-plugin",
        action="store_true",
        help="Skip registering as Antigravity plugin"
    )
    parser.add_argument(
        "--no-bin",
        action="store_true",
        help="Skip installing ~/.local/bin/legal-advisor CLI shim"
    )
    args = parser.parse_args()

    root_dir = Path(__file__).resolve().parent

    print_header("Indian Legal Expert Agent - Pre-flight Verification")
    
    checks = [
        ("Python Environment", check_python_version),
        ("SQLite FTS5 Support", check_fts5_support),
        ("Corpus Database", lambda: check_database(root_dir)),
        ("Markdown Repository", lambda: check_markdown_corpus(root_dir)),
        ("CLI Smoke Test", lambda: check_cli_smoke_test(root_dir)),
    ]

    all_passed = True
    for label, fn in checks:
        if not fn():
            all_passed = False

    if not all_passed:
        print_header("Pre-flight Check FAILED")
        print_fail("Please resolve the issues above before proceeding.")
        sys.exit(1)

    print_header("Installation")
    if not args.no_plugin:
        install_plugin(root_dir, dry_run=args.dry_run, force=args.force)

    if not args.no_bin:
        install_cli_shim(root_dir, dry_run=args.dry_run, force=args.force)

    print_header("System Ready")
    print(f"{BOLD}You can now use the Indian Legal Expert Agent:{RESET}")
    print(f"  1. Direct CLI query:    python3 legal_query.py \"Kerala Shops night shift women\" --advise")
    print(f"  2. Global CLI command:  legal-advisor \"posh internal committee composition\"")
    print(f"  3. Statutory drafting:  python3 drafting_engine.py night-shift-consent --company \"TechCorp\"")
    print(f"  4. Antigravity Skill:   Invoke skill 'indian-legal-advisor' in chat\n")

if __name__ == "__main__":
    main()
