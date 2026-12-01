#!/usr/bin/env sh
# Thin POSIX wrapper for Indian Legal Expert Agent installer
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$SCRIPT_DIR/install.py" "$@"
