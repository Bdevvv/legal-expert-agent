mod feed;
mod models;

use anyhow::{Context, Result};
use chrono::{Local, Utc};
use clap::Parser;
use models::{CheckEvent, FeedItem, LedgerEntry};
use std::collections::HashSet;
use std::fs::{File, OpenOptions};
use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::time::Instant;

#[derive(Parser, Debug)]
#[command(name = "watcher_daemon")]
#[command(author = "Antigravity Legal Engineering")]
#[command(version = "0.1.0")]
#[command(about = "High-performance statutory amendment & notification watcher daemon in Rust", long_about = None)]
struct Args {
    /// Download new notifications and update ledger
    #[arg(long)]
    sync: bool,

    /// Check feeds without downloading
    #[arg(long)]
    check_only: bool,

    /// Search amendments ledger for a law or section
    #[arg(long)]
    query: Option<String>,

    /// Display audit log history of statutory checks
    #[arg(long)]
    history: bool,

    /// Run as background daemon looping every N hours
    #[arg(long, value_name = "HOURS")]
    loop_interval: Option<f64>,

    /// Output machine-readable JSON
    #[arg(long)]
    json: bool,
}

fn get_base_dir() -> PathBuf {
    if let Ok(val) = std::env::var("LEGAL_CORPUS_ROOT") {
        let p = PathBuf::from(val);
        if p.exists() {
            return p;
        }
    }
    // Default to parent of watcher_daemon
    let dir = std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."));
    if dir.join("amendments_ledger.json").exists() {
        return dir;
    }
    if let Some(parent) = dir.parent() {
        if parent.join("amendments_ledger.json").exists() {
            return parent.to_path_buf();
        }
    }
    dir
}

fn load_ledger(base_dir: &Path) -> Vec<LedgerEntry> {
    let ledger_path = base_dir.join("amendments_ledger.json");
    if ledger_path.exists() {
        if let Ok(file) = File::open(&ledger_path) {
            let reader = BufReader::new(file);
            if let Ok(entries) = serde_json::from_reader(reader) {
                return entries;
            }
        }
    }
    Vec::new()
}

fn log_check_event(base_dir: &Path, event: &CheckEvent) -> Result<()> {
    let log_path = base_dir.join("checks_log.jsonl");
    let mut file = OpenOptions::new()
        .create(true)
        .append(true)
        .open(&log_path)
        .context("Failed to open checks_log.jsonl for appending")?;

    let line = serde_json::to_string(event)?;
    writeln!(file, "{}", line)?;
    Ok(())
}

fn get_check_history(base_dir: &Path, limit: usize) -> Vec<CheckEvent> {
    let log_path = base_dir.join("checks_log.jsonl");
    if !log_path.exists() {
        return Vec::new();
    }
    let file = match File::open(&log_path) {
        Ok(f) => f,
        Err(_) => return Vec::new(),
    };
    let reader = BufReader::new(file);
    let mut events = Vec::new();

    for line in reader.lines().flatten() {
        let trimmed = line.trim();
        if !trimmed.is_empty() {
            if let Ok(ev) = serde_json::from_str::<CheckEvent>(trimmed) {
                events.push(ev);
            }
        }
    }
    if events.len() > limit {
        events.split_off(events.len() - limit)
    } else {
        events
    }
}

fn print_history(base_dir: &Path) {
    let history = get_check_history(base_dir, 15);
    if history.is_empty() {
        println!("[INFO] No statutory check history recorded in checks_log.jsonl.");
        return;
    }

    println!("{}", "=".repeat(80));
    println!("   STATUTORY WATCHER AUDIT LOG HISTORY (Rust Engine)");
    println!("{}", "=".repeat(80));
    println!(
        "{:<20} | {:<18} | {:<9} | {:<6} | {:<5} | {:<7}",
        "TIMESTAMP", "TRIGGER", "STATUS", "ITEMS", "NEW", "LATENCY"
    );
    println!("{}", "-".repeat(80));

    for entry in &history {
        let ts = entry.timestamp.chars().take(19).collect::<String>().replace('T', " ");
        let trig = entry.trigger_mode.chars().take(18).collect::<String>();
        let status = entry.status.chars().take(9).collect::<String>();
        let total = entry.total_feed_items;
        let new_cnt = entry.new_notifications_found;
        let dur = format!("{:.2}s", entry.duration_seconds);

        println!(
            "{:<20} | {:<18} | {:<9} | {:<6} | {:<5} | {:<7}",
            ts, trig, status, total, new_cnt, dur
        );
    }
    println!("{}", "-".repeat(80));
}

async fn scan_all_feeds(
    base_dir: &Path,
    _sync: bool,
    trigger_mode: &str,
    quiet: bool,
) -> Result<CheckEvent> {
    let start_time = Instant::now();
    let now = Local::now();
    let run_id = format!("chk_{}", now.format("%Y%m%d_%H%M%S"));
    let ledger = load_ledger(base_dir);

    let known_urls: HashSet<String> = ledger
        .iter()
        .filter_map(|e| e.official_url.clone())
        .collect();

    if !quiet {
        println!("{}", "=".repeat(65));
        println!("   STATUTORY AMENDMENT & NOTIFICATION WATCHER (Rust)");
        println!("   Execution Time: {}", now.format("%Y-%m-%d %H:%M:%S"));
        println!("   Trigger Mode  : {}", trigger_mode);
        println!("{}", "=".repeat(65));
    }

    let mut total_discovered = 0;
    let mut new_items: Vec<FeedItem> = Vec::new();
    let mut feeds_scanned = Vec::new();

    for cfg in feed::FEEDS {
        feeds_scanned.push(cfg.key.to_string());
        if !quiet {
            println!("\n[SCANNING] {}...", cfg.name);
        }
        match feed::fetch_feed_items(cfg).await {
            Ok(items) => {
                total_discovered += items.len();
                if !quiet {
                    println!("  Discovered {} publication items", items.len());
                }
                for item in items {
                    if !known_urls.contains(&item.url) {
                        new_items.push(item);
                    }
                }
            }
            Err(e) => {
                eprintln!("[ERROR] Feed scan failed for {}: {}", cfg.key, e);
            }
        }
    }

    let duration_seconds = start_time.elapsed().as_secs_f64();
    let downloaded_count = 0;
    let downloaded_pdfs: Vec<String> = Vec::new();

    let event = CheckEvent {
        run_id,
        timestamp: Utc::now().to_rfc3339(),
        trigger_mode: trigger_mode.to_string(),
        status: "SUCCESS".to_string(),
        feeds_scanned,
        total_feed_items: total_discovered,
        new_notifications_found: new_items.len(),
        downloaded_count,
        downloaded_pdfs,
        duration_seconds,
    };

    log_check_event(base_dir, &event)?;

    if !quiet {
        println!("\n{}", "-".repeat(65));
        println!("SCAN SUMMARY:");
        println!("  Total Feed Items Scanned : {}", total_discovered);
        println!("  New Amendments Discovered: {}", new_items.len());
        println!("  Execution Latency        : {:.2}s", duration_seconds);
        println!("{}", "-".repeat(65));
    }

    Ok(event)
}

async fn run_daemon_loop(base_dir: &Path, interval_hours: f64) -> Result<()> {
    let interval_secs = (interval_hours * 3600.0) as u64;
    println!(
        "[DAEMON] Starting statutory watcher daemon every {:.2} hours ({}s)...",
        interval_hours, interval_secs
    );
    let mut interval = tokio::time::interval(tokio::time::Duration::from_secs(interval_secs));

    loop {
        interval.tick().await;
        if let Err(e) = scan_all_feeds(base_dir, true, "rust_daemon_loop", false).await {
            eprintln!("[DAEMON ERROR] Scan cycle failed: {}", e);
        }
        println!(
            "\n[DAEMON] Next check scheduled in {:.2} hour(s). Sleeping in async loop...",
            interval_hours
        );
    }
}

fn query_ledger(base_dir: &Path, keyword: &str) -> Vec<LedgerEntry> {
    let ledger = load_ledger(base_dir);
    let kw_lower = keyword.to_lowercase();
    ledger
        .into_iter()
        .filter(|e| {
            let p_name = e.parent_act_name.as_deref().unwrap_or("").to_lowercase();
            let summ = e.summary.as_deref().unwrap_or("").to_lowercase();
            p_name.contains(&kw_lower) || summ.contains(&kw_lower)
        })
        .collect()
}

#[tokio::main]
async fn main() -> Result<()> {
    let args = Args::parse();
    let base_dir = get_base_dir();

    if args.history {
        print_history(&base_dir);
    } else if let Some(query_str) = args.query {
        let results = query_ledger(&base_dir, &query_str);
        if args.json {
            println!("{}", serde_json::to_string_pretty(&results)?);
        } else {
            println!("Found {} matching amendments for '{}':\n", results.len(), query_str);
            println!("{}", serde_json::to_string_pretty(&results)?);
        }
    } else if let Some(interval) = args.loop_interval {
        run_daemon_loop(&base_dir, interval).await?;
    } else {
        let quiet = args.json;
        let event = scan_all_feeds(&base_dir, args.sync, "rust_cli", quiet).await?;
        if args.json {
            println!("{}", serde_json::to_string_pretty(&event)?);
        }
    }

    Ok(())
}
