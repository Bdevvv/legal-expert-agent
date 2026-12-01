# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
# shortcut: statutory update watcher scanning official state & central feeds with audit logging; upgrade to webhook/kafka streaming if real-time push needed.
import argparse
import json
import os
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DOWNLOADS_DIR = BASE_DIR / "downloads"
NOTIF_DIR = DOWNLOADS_DIR / "amendments_and_notifications"

REGISTRY_FILE = BASE_DIR / "registry.json"
LEDGER_FILE = BASE_DIR / "amendments_ledger.json"
CHECKS_LOG_FILE = BASE_DIR / "checks_log.jsonl"

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
CTX.set_ciphers("DEFAULT@SECLEVEL=1")

# Official Feed Endpoints
FEEDS = {
    "kerala_government_orders": {
        "name": "Kerala Labour Commissionerate Government Orders",
        "url": "https://117.193.73.135/en/government-orders",
        "headers": {"Host": "lc.kerala.gov.in", "User-Agent": "Mozilla/5.0"},
        "base_url": "https://lc.kerala.gov.in",
        "jurisdiction": "Kerala",
    },
    "kerala_minimum_wages": {
        "name": "Kerala Minimum Wages Scheduled Employment Revisions",
        "url": "https://117.193.73.135/en/minimum-wage-notifications",
        "headers": {"Host": "lc.kerala.gov.in", "User-Agent": "Mozilla/5.0"},
        "base_url": "https://lc.kerala.gov.in",
        "jurisdiction": "Kerala",
    },
}


def load_ledger():
    if LEDGER_FILE.exists():
        with open(LEDGER_FILE, "r") as f:
            return json.load(f)
    return []


def save_ledger(ledger):
    with open(LEDGER_FILE, "w") as f:
        json.dump(ledger, f, indent=2)


def log_check_event(event_dict):
    """Appends an immutable JSON record to checks_log.jsonl."""
    with open(CHECKS_LOG_FILE, "a") as f:
        f.write(json.dumps(event_dict) + "\n")


def get_check_history(limit=10):
    """Returns the last N check logs from checks_log.jsonl."""
    if not CHECKS_LOG_FILE.exists():
        return []
    lines = []
    with open(CHECKS_LOG_FILE, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    lines.append(json.loads(line))
                except Exception:
                    pass
    return lines[-limit:]


def get_last_check():
    """Returns the most recent check log or None."""
    history = get_check_history(limit=1)
    return history[-1] if history else None


def fetch_feed_items(feed_key):
    cfg = FEEDS[feed_key]
    req = urllib.request.Request(cfg["url"], headers=cfg["headers"])
    items = []
    try:
        with urllib.request.urlopen(req, context=CTX, timeout=15) as resp:
            html = resp.read().decode("utf-8", "ignore")
    except Exception as e:
        print(f"[WARN] Failed to fetch {cfg['name']}: {e}", file=sys.stderr)
        return items

    matches = re.findall(r'<a[^>]+href=[\x27\x22]([^\x27\x22]+\.pdf)[\x27\x22][^>]*>(.*?)</a>', html, re.I | re.S)
    for link, raw_title in matches:
        title = re.sub(r'<[^>]+>', '', raw_title).strip()
        title = re.sub(r'\s+', ' ', title)
        if not title:
            title = Path(link).stem

        full_url = link if link.startswith("http") else urllib.parse.urljoin(cfg["base_url"], link)

        items.append({
            "title": title,
            "url": full_url,
            "source": cfg["name"],
            "jurisdiction": cfg["jurisdiction"],
        })
    return items


def scan_all_feeds(sync=False, trigger_mode="manual_cli", quiet=False):
    """Runs a complete statutory scan across all configured feeds and logs the event."""
    start_time = time.time()
    now_iso = datetime.now().isoformat()
    ledger = load_ledger()
    known_urls = {entry.get("official_url") for entry in ledger if "official_url" in entry}

    if not quiet:
        print("=" * 65)
        print("   STATUTORY AMENDMENT & NOTIFICATION WATCHER")
        print(f"   Execution Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"   Trigger Mode  : {trigger_mode}")
        print("=" * 65)

    total_discovered = 0
    new_items = []
    feeds_scanned = []

    for feed_key, cfg in FEEDS.items():
        feeds_scanned.append(feed_key)
        if not quiet:
            print(f"\n[SCANNING] {cfg['name']}...")
        items = fetch_feed_items(feed_key)
        if not quiet:
            print(f"  Found {len(items)} published statutory documents in feed.")
        total_discovered += len(items)

        for item in items:
            if item["url"] not in known_urls:
                new_items.append(item)

    if not quiet:
        print("\n" + "-" * 65)
        print(f"Total feed items monitored : {total_discovered}")
        print(f"Existing ledger entries    : {len(ledger)}")
        print(f"New notifications detected : {len(new_items)}")
        print("-" * 65)

    if not quiet and new_items:
        print("\nTop Recent Statutory Notifications:")
        for i, item in enumerate(new_items[:10], 1):
            print(f"  {i:02d}. [{item['jurisdiction']}] {item['title'][:70]}")
            print(f"      URL: {item['url']}")

    downloaded_files = []
    if sync and new_items:
        NOTIF_DIR.mkdir(parents=True, exist_ok=True)
        if not quiet:
            print(f"\n[SYNC] Downloading and cataloging {len(new_items[:10])} recent notifications...")
        added_count = 0
        for item in new_items[:10]:
            safe_name = re.sub(r'[^a-zA-Z0-9_\-]', '_', item['title'][:50]) + ".pdf"
            dst = NOTIF_DIR / safe_name

            download_url = item["url"]
            extra_h = {}
            if "lc.kerala.gov.in" in download_url:
                download_url = download_url.replace("https://lc.kerala.gov.in", "https://117.193.73.135").replace("http://lc.kerala.gov.in", "https://117.193.73.135")
                extra_h["Host"] = "lc.kerala.gov.in"

            req = urllib.request.Request(download_url, headers=dict({"User-Agent": "Mozilla/5.0"}, **extra_h))
            try:
                with urllib.request.urlopen(req, context=CTX, timeout=20) as r, open(dst, "wb") as f:
                    data = r.read()
                    if data[:5].startswith(b"%PDF-"):
                        f.write(data)
                        rel_path = str(dst.relative_to(BASE_DIR))
                        ledger_entry = {
                            "amendment_id": f"NOTIF_{datetime.now().strftime('%Y%m%d')}_{added_count:03d}",
                            "parent_act_name": item["title"],
                            "notification_type": "Government Order / Wage Schedule",
                            "notification_ref": item["title"][:80],
                            "issue_date": datetime.now().strftime('%Y-%m-%d'),
                            "effective_date": datetime.now().strftime('%Y-%m-%d'),
                            "summary": item["title"],
                            "local_pdf": rel_path,
                            "official_url": item["url"],
                        }
                        ledger.append(ledger_entry)
                        downloaded_files.append(rel_path)
                        added_count += 1
                        if not quiet:
                            print(f"  [SAVED] {safe_name} ({len(data)/1024:.1f} KB)")
            except Exception as e:
                if not quiet:
                    print(f"  [SKIP] Failed to download {item['title'][:40]}: {e}")

        save_ledger(ledger)
        if not quiet:
            print(f"\nUpdated amendments_ledger.json with {added_count} new entries.")

    duration = round(time.time() - start_time, 2)

    # Build structured log record
    log_event = {
        "run_id": f"chk_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "timestamp": now_iso,
        "trigger_mode": trigger_mode,
        "status": "SUCCESS" if total_discovered > 0 else "WARNING_NO_ITEMS",
        "feeds_scanned": feeds_scanned,
        "total_feed_items": total_discovered,
        "new_notifications_found": len(new_items),
        "downloaded_count": len(downloaded_files),
        "downloaded_pdfs": downloaded_files,
        "duration_seconds": duration,
    }
    log_check_event(log_event)

    return {
        "log_event": log_event,
        "new_items": new_items,
        "downloaded_files": downloaded_files,
    }


def run_statutory_check(trigger_mode="manual_cli", sync=False, quiet=False):
    """Programmatic API callable by legal_query.py and agents."""
    return scan_all_feeds(sync=sync, trigger_mode=trigger_mode, quiet=quiet)


def print_history():
    """Prints a formatted table of historical check runs."""
    history = get_check_history(limit=20)
    if not history:
        print("No statutory check history found in checks_log.jsonl.")
        return

    print("=" * 80)
    print("   STATUTORY WATCHER AUDIT LOG HISTORY")
    print("=" * 80)
    print(f"{'TIMESTAMP':<20} | {'TRIGGER':<18} | {'STATUS':<9} | {'ITEMS':<6} | {'NEW':<5} | {'LATENCY':<7}")
    print("-" * 80)
    for entry in history:
        ts = entry.get("timestamp", "")[:19].replace("T", " ")
        trig = entry.get("trigger_mode", "")[:18]
        status = entry.get("status", "")[:9]
        total = entry.get("total_feed_items", 0)
        new = entry.get("new_notifications_found", 0)
        dur = f"{entry.get('duration_seconds', 0.0):.2f}s"
        print(f"{ts:<20} | {trig:<18} | {status:<9} | {total:<6} | {new:<5} | {dur:<7}")
    print("-" * 80)


def run_watcher_loop(interval_hours):
    """Runs periodic statutory checks continuously in the background."""
    interval_seconds = int(interval_hours * 3600)
    print(f"[DAEMON] Starting statutory watcher loop every {interval_hours} hours ({interval_seconds}s)...")
    try:
        while True:
            scan_all_feeds(sync=True, trigger_mode="daemon_loop")
            print(f"\n[DAEMON] Next check scheduled in {interval_hours} hour(s). Sleeping...")
            time.sleep(interval_seconds)
    except KeyboardInterrupt:
        print("\n[DAEMON] Loop stopped gracefully by user.")


def get_latest_amendments(keyword):
    """Runtime lookup function for the AI Legal Agent."""
    ledger = load_ledger()
    matches = []
    kw_lower = keyword.lower()
    for entry in ledger:
        p_name = entry.get("parent_act_name", "").lower()
        summ = entry.get("summary", "").lower()
        if kw_lower in p_name or kw_lower in summ:
            matches.append(entry)
    return matches


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Statutory Amendment & Notification Watcher with Audit Logging")
    parser.add_argument("--sync", action="store_true", help="Download new notifications and update ledger")
    parser.add_argument("--check-only", action="store_true", help="Check feeds without syncing")
    parser.add_argument("--query", type=str, help="Search amendments ledger for a law or section")
    parser.add_argument("--history", action="store_true", help="Display audit log history of statutory checks")
    parser.add_argument("--loop", type=float, help="Run as background daemon looping every N hours")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    args = parser.parse_args()

    if args.history:
        print_history()
    elif args.query:
        res = get_latest_amendments(args.query)
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"Found {len(res)} matching amendments for '{args.query}':\n")
            print(json.dumps(res, indent=2))
    elif args.loop:
        run_watcher_loop(args.loop)
    else:
        res = scan_all_feeds(sync=args.sync, trigger_mode="manual_cli", quiet=args.json)
        if args.json:
            print(json.dumps(res["log_event"], indent=2))
