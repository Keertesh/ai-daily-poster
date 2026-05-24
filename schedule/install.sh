#!/usr/bin/env bash
# Install the daily-runner launchd job. Runs once at 09:00 every day.
# Usage: ./schedule/install.sh
#        ./schedule/install.sh uninstall

set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
REPO_DIR="$(  cd "$SCRIPT_DIR/.." && pwd )"
PLIST_NAME="com.keertesh.aidailyposter.plist"
TARGET="$HOME/Library/LaunchAgents/$PLIST_NAME"

# ── uninstall ────────────────────────────────────────────────────────────────
if [ "${1:-}" = "uninstall" ]; then
    if [ -f "$TARGET" ]; then
        launchctl unload "$TARGET" 2>/dev/null || true
        rm -f "$TARGET"
        echo "Uninstalled $PLIST_NAME"
    else
        echo "$PLIST_NAME not installed."
    fi
    exit 0
fi

# ── install ──────────────────────────────────────────────────────────────────
PYTHON="$(command -v python3 || true)"
if [ -z "$PYTHON" ]; then
    echo "ERROR: python3 not found in PATH."
    exit 1
fi
echo "Using Python: $PYTHON"

mkdir -p "$HOME/.ai_daily_poster"
mkdir -p "$HOME/Library/LaunchAgents"

# Render template with absolute paths
sed -e "s|__PYTHON__|$PYTHON|g"                                  \
    -e "s|__SCRIPT__|$REPO_DIR/daily_runner.py|g"               \
    -e "s|__LOG__|$HOME/.ai_daily_poster/run.log|g"             \
    -e "s|__ERR__|$HOME/.ai_daily_poster/run.error.log|g"       \
    -e "s|__WORKDIR__|$REPO_DIR|g"                              \
    -e "s|__HOME__|$HOME|g"                                     \
    "$SCRIPT_DIR/$PLIST_NAME.template" > "$TARGET"

# Reload
launchctl unload "$TARGET" 2>/dev/null || true
launchctl load   "$TARGET"

echo
echo "Installed:  $TARGET"
echo "Runs daily at 09:00 (local time)."
echo
echo "Inspect job:   launchctl list | grep aidailyposter"
echo "Tail log:      tail -f ~/.ai_daily_poster/run.log"
echo "Trigger now:   launchctl start com.keertesh.aidailyposter"
echo "Uninstall:     $0 uninstall"
