# CC Remote — Command Reference

## Commands

All commands are issued as Slack slash commands.

| Command | Description |
|---|---|
| `/claude` or `/claude new` | Start a new Claude Code remote session |
| `/claude list` | Show recent resumable sessions (ID, timestamp, turn count, last messages) |
| `/claude resume` | Resume the most recent session |
| `/claude resume <id>` | Resume a specific session by ID prefix (first 8 chars) |
| `/claude kill-all` | Kill all active RC tmux sessions |

## Typical Workflow

1. `/claude` → get a bridge URL → open in browser → work with Claude
2. Session disconnects (environment timeout) → work is saved locally
3. `/claude list` → find the session ID
4. `/claude resume <id>` → resume with full conversation history + new bridge URL

## How Resume Works

```
claude --resume <session-id>   →   loads conversation from local JSONL
/remote-control                →   creates new bridge URL
```

The server automates both steps: starts `claude --resume` in tmux, waits for the
prompt, sends `/remote-control`, captures the bridge URL, returns it to Slack.

## Session Storage

Conversations are stored locally at:
```
~/.claude/projects/<encoded-cwd>/<session-id>.jsonl
```

These persist across disconnections. The bridge URL is ephemeral (dies on timeout),
but the conversation history is permanent.

## Architecture

```
Slack ←── WebSocket (Socket Mode) ──→ Local server (slack-bolt)
                                          │
                                          ├── /claude new    → tmux: claude rc
                                          ├── /claude resume → tmux: claude --resume + /remote-control
                                          ├── /claude list   → read ~/.claude/projects/ JSONL files
                                          └── /claude kill-all → tmux kill-session crc-*
```

- No ngrok, no public URL, no inbound ports
- Server connects outbound to Slack via WebSocket
- Automatic reconnection on network drops
- Each session runs in its own tmux session (named `crc-<timestamp>`)
- Starting a new session auto-kills existing `crc-*` sessions to avoid concurrent RC conflicts

## Troubleshooting

**`/claude` says "not a valid command"**
- Reinstall the app to workspace (OAuth & Permissions → Reinstall)
- Ensure Interactivity is enabled
- Ensure Socket Mode is enabled

**`No sessions found` on `/claude list`**
- Check `CLAUDE_WORK_DIR` matches where you run claude sessions
- The server derives the session path from the work directory

**Resume returns "Failed to resume session"**
- The session may need more time to load (large conversation history)
- Check tmux: `tmux list-sessions | grep crc`
- Attach to see what's happening: `tmux attach -t crc-<timestamp>`

**Server exits silently**
- Check `.env` has valid `SLACK_BOT_TOKEN` and `SLACK_APP_TOKEN`
- Ensure Socket Mode is enabled in Slack app settings
