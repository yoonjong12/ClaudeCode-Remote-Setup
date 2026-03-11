#!/bin/bash
# Usage: ./start.sh
# Requires: SLACK_BOT_TOKEN and SLACK_APP_TOKEN in .env or environment

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# Load .env if present
if [[ -f "$SCRIPT_DIR/.env" ]]; then
    set -a
    source "$SCRIPT_DIR/.env"
    set +a
fi

# Kill previous instance
pkill -f "python.*server\.py" 2>/dev/null
sleep 1

export CLAUDE_WORK_DIR="${CLAUDE_WORK_DIR:-$(pwd)}"

echo "================================"
echo "Claude RC (Socket Mode)"
echo "Work dir: $CLAUDE_WORK_DIR"
echo "================================"

python3 "$SCRIPT_DIR/server.py"
