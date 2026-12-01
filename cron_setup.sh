#!/usr/bin/env bash
# shortcut: multi-mode scheduler for statutory updates (background loop, macOS LaunchAgent, or crontab); upgrade to systemd unit if deploying to linux server.
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="$(which python3)"
WATCHER_SCRIPT="$SCRIPT_DIR/statutory_watcher.py"
PID_FILE="$SCRIPT_DIR/.watcher_daemon.pid"
LOG_FILE="$SCRIPT_DIR/watcher_daemon.log"
LAUNCHD_PLIST="$HOME/Library/LaunchAgents/com.legalexpert.statutorywatcher.plist"
JOB_TAG="# STATUTORY_LEGAL_WATCHER_JOB"

function show_usage() {
    echo "================================================================="
    echo "   AI LEGAL EXPERT: STATUTORY WATCHER SCHEDULER"
    echo "================================================================="
    echo "Usage: ./cron_setup.sh <command> [options]"
    echo ""
    echo "Commands:"
    echo "  daemon [hours]     : Run background watcher loop (default: every 24 hours)"
    echo "  launchd [daily|weekly] : Configure native macOS background LaunchAgent"
    echo "  cron [daily|weekly]    : Output/configure crontab schedule"
    echo "  status             : Check active background processes & last audit log"
    echo "  stop / uninstall   : Terminate background daemon & unload LaunchAgent"
    echo "================================================================="
    exit 1
}

function start_daemon() {
    local hours="${1:-24}"
    if [ -f "$PID_FILE" ]; then
        local old_pid
        old_pid=$(cat "$PID_FILE")
        if ps -p "$old_pid" > /dev/null 2>&1; then
            echo "[WARNING] Statutory watcher daemon already running with PID $old_pid."
            echo "Use './cron_setup.sh stop' first if you wish to restart it."
            return
        fi
    fi

    echo "[STARTING] Launching background statutory watcher loop (every $hours hour(s))..."
    nohup "$PYTHON_BIN" "$WATCHER_SCRIPT" --loop "$hours" > "$LOG_FILE" 2>&1 &
    local new_pid=$!
    echo "$new_pid" > "$PID_FILE"
    echo "[SUCCESS] Watcher daemon active with PID: $new_pid"
    echo "Logs: $LOG_FILE"
}

function stop_daemon() {
    local stopped=0
    if [ -f "$PID_FILE" ]; then
        local pid
        pid=$(cat "$PID_FILE")
        if ps -p "$pid" > /dev/null 2>&1; then
            kill "$pid" 2>/dev/null || true
            echo "[SUCCESS] Stopped background watcher daemon (PID $pid)."
            stopped=1
        fi
        rm -f "$PID_FILE"
    fi

    if [ -f "$LAUNCHD_PLIST" ]; then
        launchctl unload "$LAUNCHD_PLIST" 2>/dev/null || true
        rm -f "$LAUNCHD_PLIST"
        echo "[SUCCESS] Unloaded and removed macOS LaunchAgent."
        stopped=1
    fi

    if [ $stopped -eq 0 ]; then
        echo "[INFO] No active background daemon or LaunchAgent found."
    fi
}

function install_launchd() {
    local freq="${1:-daily}"
    local interval=86400  # 24 hours in seconds
    if [ "$freq" == "weekly" ]; then
        interval=604800   # 7 days in seconds
    fi

    mkdir -p "$HOME/Library/LaunchAgents"

    cat <<EOF > "$LAUNCHD_PLIST"
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.legalexpert.statutorywatcher</string>
    <key>ProgramArguments</key>
    <array>
        <string>$PYTHON_BIN</string>
        <string>$WATCHER_SCRIPT</string>
        <string>--sync</string>
    </array>
    <key>WorkingDirectory</key>
    <string>$SCRIPT_DIR</string>
    <key>StartInterval</key>
    <integer>$interval</integer>
    <key>StandardOutPath</key>
    <string>$LOG_FILE</string>
    <key>StandardErrorPath</key>
    <string>$LOG_FILE</string>
    <key>RunAtLoad</key>
    <true/>
</dict>
</plist>
EOF

    launchctl unload "$LAUNCHD_PLIST" 2>/dev/null || true
    launchctl load "$LAUNCHD_PLIST"
    echo "[SUCCESS] Configured and loaded native macOS LaunchAgent ($freq):"
    echo "  Plist: $LAUNCHD_PLIST"
    echo "  Interval: $interval seconds"
}

function print_cron() {
    local freq="${1:-daily}"
    local sched="0 9 * * *"
    if [ "$freq" == "weekly" ]; then
        sched="0 9 * * 1"
    fi

    echo "================================================================="
    echo "   CRONTAB CONFIGURATION INSTRUCTIONS"
    echo "================================================================="
    echo "To run via cron, add this line using 'crontab -e':"
    echo ""
    echo "$sched cd \"$SCRIPT_DIR\" && \"$PYTHON_BIN\" \"$WATCHER_SCRIPT\" --sync >> \"$LOG_FILE\" 2>&1 $JOB_TAG"
    echo ""
    echo "(Note: macOS requires Full Disk Access for /usr/sbin/cron. Using './cron_setup.sh launchd' or './cron_setup.sh daemon' is recommended on Mac.)"
    echo "================================================================="
}

function check_status() {
    echo "================================================================="
    echo "   STATUTORY WATCHER SCHEDULE & AUDIT STATUS"
    echo "================================================================="

    echo -n "1. Background Daemon: "
    if [ -f "$PID_FILE" ]; then
        local pid
        pid=$(cat "$PID_FILE")
        if ps -p "$pid" > /dev/null 2>&1; then
            echo "ACTIVE (PID $pid)"
        else
            echo "INACTIVE (Stale PID file found)"
        fi
    else
        echo "NOT RUNNING"
    fi

    echo -n "2. macOS LaunchAgent: "
    if [ -f "$LAUNCHD_PLIST" ]; then
        echo "CONFIGURED ($LAUNCHD_PLIST)"
    else
        echo "NOT CONFIGURED"
    fi

    echo ""
    echo "3. Audit History (Last 3 Runs):"
    if [ -f "$SCRIPT_DIR/checks_log.jsonl" ]; then
        tail -n 3 "$SCRIPT_DIR/checks_log.jsonl"
    else
        echo "  No check log found yet."
    fi
    echo ""
    echo "================================================================="
}

case "$1" in
    daemon)
        start_daemon "${2:-24}"
        ;;
    launchd)
        install_launchd "${2:-daily}"
        ;;
    cron)
        print_cron "${2:-daily}"
        ;;
    stop|uninstall)
        stop_daemon
        ;;
    status)
        check_status
        ;;
    *)
        show_usage
        ;;
esac
