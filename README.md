# ClaudeCode Remote Setup

Launch and manage [Claude Code](https://docs.anthropic.com/en/docs/claude-code) remote sessions from Slack — no ngrok, no public URL, no port forwarding.

## How It Works

```
Slack ←── WebSocket (Socket Mode) ──→ Local server (slack-bolt) ──→ claude rc (tmux)
```

A lightweight Python server connects to Slack via **Socket Mode** (outbound WebSocket). When someone types `/claude` in any channel, the server spins up `claude rc` inside a tmux session and returns the bridge URL.

**Key properties:**
- No inbound ports or public URLs required
- Automatic reconnection on network drops
- Session history persists locally — resume anytime
- One concurrent RC session (auto-cleanup on new session)

## Commands

| Command | Description |
|---|---|
| `/claude` or `/claude new` | Start a new remote session |
| `/claude list` | Show recent resumable sessions |
| `/claude resume` | Resume the most recent session |
| `/claude resume <id>` | Resume a specific session by ID prefix |
| `/claude kill-all` | Kill all active RC tmux sessions |

## Prerequisites

- Python 3.8+
- `tmux`
- `claude` CLI installed and authenticated
- A Slack workspace where you can create apps

## Setup

### 1. Install dependency

```bash
pip install slack-bolt
```

### 2. Create a Slack App

Go to [api.slack.com/apps](https://api.slack.com/apps) → **Create New App** → **From a manifest** → paste the contents of [`manifest.json`](manifest.json).

### 3. Enable Socket Mode & get tokens

1. **Socket Mode**: App Settings → Socket Mode → toggle **ON**
2. **App-Level Token**: Same page → Generate Token → scope `connections:write` → copy the `xapp-...` token
3. **Bot Token**: OAuth & Permissions → Install to Workspace → copy the `xoxb-...` token
4. **Interactivity**: App Settings → Interactivity & Shortcuts → toggle **ON**

### 4. Configure environment

```bash
cp .env.example .env
```

Edit `.env` with your tokens:

```
SLACK_BOT_TOKEN=xoxb-your-bot-token
SLACK_APP_TOKEN=xapp-your-app-level-token
```

### 5. Set slash command URL

Even with Socket Mode, Slack requires a Request URL for slash commands.
Go to **Slash Commands** → edit `/claude` → set Request URL to `https://localhost/unused` → **Save**.

Socket Mode intercepts the request before this URL is ever hit.

### 6. Start the server

```bash
./start.sh
```

Expected output:

```
================================
Claude RC (Socket Mode)
Work dir: /your/working/directory
================================
Connected to Slack. Commands: /claude [new|list|resume|kill-all]
```

### 7. Test from Slack

Type `/claude` in any Slack channel. You should receive a `claude.ai/code/session_...` URL.

## Typical Workflow

1. `/claude` → get a bridge URL → open in browser → work with Claude
2. Session disconnects (environment timeout) → work is saved locally
3. `/claude list` → find the session ID
4. `/claude resume <id>` → resume with full conversation history + new bridge URL

## Session Storage

Conversations persist locally at:

```
~/.claude/projects/<encoded-cwd>/<session-id>.jsonl
```

The bridge URL is ephemeral (expires on timeout), but conversation history is permanent.

## Architecture

```
Slack ←── WebSocket (Socket Mode) ──→ Local server (slack-bolt)
                                          │
                                          ├── /claude new      → tmux: claude rc
                                          ├── /claude resume   → tmux: claude --resume + /remote-control
                                          ├── /claude list     → read ~/.claude/projects/ JSONL files
                                          └── /claude kill-all → tmux kill-session crc-*
```

Each session runs in its own tmux session (named `crc-<timestamp>`). Starting a new session automatically cleans up any existing `crc-*` sessions to avoid Claude RC's concurrent environment limit.

## Claude Code Skill

This repo also includes a **Claude Code skill** (`skill/SKILL.md`) that provides an interactive setup guide. Install it by copying the `skill/` directory to your Claude Code skills folder:

```bash
cp -r skill/ ~/.claude/skills/cc-remote-setup/
```

Then invoke it with `/cc-remote-setup` in Claude Code.

## Troubleshooting

**`/claude` says "not a valid command"**
- Reinstall the app to workspace (OAuth & Permissions → Reinstall)
- Ensure Interactivity is enabled
- Ensure Socket Mode is enabled

**`No sessions found` on `/claude list`**
- Check that `CLAUDE_WORK_DIR` matches where you run Claude sessions
- The server derives the session path from the working directory

**Resume returns "Failed to resume session"**
- The session may need more time to load (large conversation history)
- Check tmux: `tmux list-sessions | grep crc`
- Attach to debug: `tmux attach -t crc-<timestamp>`

**Server exits silently**
- Verify `.env` has valid `SLACK_BOT_TOKEN` and `SLACK_APP_TOKEN`
- Ensure Socket Mode is enabled in Slack app settings

## License

MIT
