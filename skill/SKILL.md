---
name: cc-remote-setup
description: |
  Interactive setup guide for Claude Code Remote Control with Slack integration.
  Creates a Slack bot that lets users start, list, resume, and kill Claude Code
  remote sessions via slash commands — no ngrok needed (uses Slack Socket Mode).

  Use when: user wants to set up Claude Code remote access via Slack, connect
  CC remote to a Slack workspace, run claude rc from Slack, or asks about
  /claude commands (new, list, resume, kill-all) for remote sessions.
  Also use when user asks "how do I use cc-remote", "what commands does the
  slack bot support", or anything about Claude Code + Slack integration.
---

# CC Remote Setup

Slack bot that launches Claude Code remote sessions via `/claude` slash commands.
Architecture: Slack Socket Mode (outbound WebSocket) — no ngrok, no public URL, no heartbeat timeouts.

## How It Works

```
Slack <── WebSocket ──> Local server (slack-bolt) ──> claude rc (tmux)
```

The server maintains an outbound WebSocket to Slack. When someone types `/claude`,
Slack pushes the event through the WebSocket. The server starts `claude rc` in tmux
and returns the bridge URL.

## Interactive Setup Guide

Walk the user through each step. After each step, confirm it worked before proceeding.
Do not skip ahead — each step depends on the previous one.

### Step 1: Prerequisites

Confirm the user has:
- `python3` with `pip`
- `tmux` installed
- `claude` CLI installed and authenticated
- A Slack workspace where they can create apps

Ask: "Do you have all of the above ready?"

### Step 2: Install dependency

```bash
pip install slack-bolt
```

Ask: "Installation complete?"

### Step 3: Create Slack App

Guide to https://api.slack.com/apps → "Create New App" → "From a manifest"

Provide the manifest JSON (user must paste it):
```json
{
  "_metadata": { "major_version": 1, "minor_version": 1 },
  "display_information": {
    "name": "CC-remote",
    "description": "Claude Code remote session launcher"
  },
  "features": {
    "bot_user": { "display_name": "CC-remote", "always_online": true },
    "slash_commands": [{
      "command": "/claude",
      "description": "Start a new Claude Code remote session",
      "usage_hint": "new | list | resume [id] | kill-all",
      "should_escape": false
    }]
  },
  "oauth_config": { "scopes": { "bot": ["commands"] } },
  "settings": {
    "socket_mode_enabled": true,
    "is_hosted": false,
    "token_rotation_enabled": false
  }
}
```

Ask: "App created? Can you see the App ID?"

### Step 4: Enable Socket Mode & Get Tokens

1. **Socket Mode**: App settings → Socket Mode → toggle ON
2. **App-Level Token**: Same page → Generate Token → scope `connections:write` → copy `xapp-...`
3. **Bot Token**: OAuth & Permissions → Install to Workspace → copy `xoxb-...`
4. **Interactivity**: App settings → Interactivity & Shortcuts → toggle ON

Ask each token one at a time:
- "What is your App-Level Token (xapp-...)?"
- "What is your Bot Token (xoxb-...)?"
- "Did you enable Interactivity?"

**Important**: Remind the user not to share tokens in public channels.

### Step 5: Create Server Files

Copy server.py, start.sh, and .env.example from the repo root to the user's project.
Create `.env` with the tokens collected in Step 4.

Target directory structure:
```
claude-rc-server/
├── server.py
├── start.sh
└── .env
```

### Step 6: Slash Command URL

Slack requires a Request URL for slash commands even with Socket Mode.
Go to Slash Commands → edit `/claude` → set Request URL to `https://localhost/unused` → Save.
(Socket Mode intercepts before this URL is hit.)

Ask: "Did you set the Request URL?"

### Step 7: Start & Verify

```bash
./start.sh
```

Expected output:
```
================================
Claude RC (Socket Mode)
Work dir: /path/to/project
================================
Connected to Slack. Commands: /claude [new|list|resume|kill-all]
```

Ask: "Is the server running? Do you see output similar to the above?"

### Step 8: Test from Slack

Tell the user to type `/claude` in any Slack channel.
Expected: "Starting new session..." → a `claude.ai/code/session_...` URL.

Ask: "Did you receive a URL? Can you open it and see Claude Code running?"

### Step 9: Done

Congratulate. Remind them of available commands — point to `references/commands.md`.

## Answering Usage Questions

When the user asks about commands or usage, read `references/commands.md` for the full guide.
