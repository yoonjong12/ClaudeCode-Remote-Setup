"""
Claude RC session launcher via Slack Socket Mode.

Commands:
  /claude new              - Start a new RC session
  /claude list             - Show resumable sessions
  /claude resume [id]      - Resume a session (default: most recent)
  /claude kill-all         - Kill all active RC sessions

Env vars:
  SLACK_BOT_TOKEN   - xoxb-...
  SLACK_APP_TOKEN   - xapp-...
  CLAUDE_WORK_DIR   - working directory for claude sessions (default: cwd)
"""

import glob
import json
import os
import re
import subprocess
import time
from typing import NamedTuple

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

WORK_DIR = os.environ.get("CLAUDE_WORK_DIR", os.getcwd())
ANSI = re.compile(r"\x1b\[[0-9;]*[a-zA-Z]")
BRIDGE = re.compile(r"https://claude\.ai/code/session_\S+")
CRC_PREFIX = "crc-"

PROJECT_DIR = os.path.expanduser(
    "~/.claude/projects/" + WORK_DIR.replace("/", "-")
)

app = App(token=os.environ["SLACK_BOT_TOKEN"])


class Session(NamedTuple):
    timestamp: str
    sid: str
    msg_count: int
    last_user: str
    last_assistant: str


# --- helpers ---

def _tmux(cmd, *args, check=True):
    """Run a tmux subcommand."""
    return subprocess.run(
        ["tmux", cmd, *args],
        capture_output=True, text=True, check=check,
    )


def _poll_tmux(name, predicate, scroll_back=50, timeout=30):
    """Poll tmux pane until predicate(content) returns a truthy value."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        result = _tmux("capture-pane", "-t", name, "-p", "-S", str(-scroll_back), check=False)
        content = ANSI.sub("", result.stdout)
        value = predicate(content)
        if value:
            return value
        time.sleep(1)
    return None


def _extract_text(content, max_len=80):
    """Extract first text snippet from a str-or-blocks content field."""
    if isinstance(content, str):
        return content[:max_len].replace("\n", " ")
    if isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                return block["text"][:max_len].replace("\n", " ")
    return ""


# --- core ---

def _kill_existing_crc_sessions():
    """Kill all existing crc-* tmux sessions to avoid concurrent RC conflicts."""
    result = _tmux("list-sessions", "-F", "#{session_name}", check=False)
    for s in result.stdout.strip().split("\n"):
        if s.startswith(CRC_PREFIX):
            _tmux("kill-session", "-t", s, check=False)


def _start_session(resume_id=None):
    """Start a new or resumed RC session in tmux."""
    _kill_existing_crc_sessions()
    name = f"{CRC_PREFIX}{int(time.time())}"
    _tmux("new-session", "-d", "-s", name, "-c", WORK_DIR)

    if resume_id:
        _tmux("send-keys", "-t", name, f"CLAUDECODE= claude --resume {resume_id}", "Enter")
        ready = _poll_tmux(name, lambda c: "\u276f" in c, scroll_back=10, timeout=30)
        if not ready:
            _tmux("kill-session", "-t", name, check=False)
            return None
        _tmux("send-keys", "-t", name, "/remote-control", "Enter")
    else:
        _tmux("send-keys", "-t", name, "CLAUDECODE= claude rc", "Enter")

    url = _poll_tmux(name, lambda c: (m := BRIDGE.findall(c)) and m[-1], timeout=40)
    if not url:
        _tmux("kill-session", "-t", name, check=False)
    return url


def _list_sessions(limit=10):
    """List recent sessions, sorted by mtime (newest first)."""
    files = glob.glob(os.path.join(PROJECT_DIR, "*.jsonl"))
    files.sort(key=os.path.getmtime, reverse=True)
    files = files[:limit * 3]

    sessions = []
    for f in files:
        sid = os.path.splitext(os.path.basename(f))[0]
        last_user = last_assistant = ""
        timestamp = ""
        msg_count = 0

        with open(f) as fh:
            for line in fh:
                if '"type": "user"' not in line and '"type": "assistant"' not in line:
                    continue
                row = json.loads(line)
                content = row.get("message", {}).get("content", "")

                if row.get("type") == "user" and not row.get("isMeta"):
                    msg_count += 1
                    timestamp = row.get("timestamp", "")
                    last_user = _extract_text(content)

                elif row.get("type") == "assistant":
                    last_assistant = _extract_text(content)

        if msg_count < 2:
            continue
        sessions.append(Session(timestamp, sid, msg_count, last_user, last_assistant))

    sessions.sort(key=lambda s: s.timestamp, reverse=True)
    return sessions[:limit]


def _format_session_list(sessions):
    """Format sessions for Slack display."""
    lines = []
    for s in sessions:
        date = s.timestamp[:16].replace("T", " ") if s.timestamp else "?"
        lines.append(f"{s.sid[:8]}  {date}  ({s.msg_count} turns)")
        lines.append(f"  U: {s.last_user}")
        if s.last_assistant:
            lines.append(f"  A: {s.last_assistant}")
        lines.append("")
    return "\n".join(lines)


# --- commands ---

def _cmd_new(ack, respond, _arg):
    ack("Starting new session...")
    url = _start_session()
    respond(url or "Failed to start session.")


def _cmd_list(ack, respond, _arg):
    ack("Loading sessions...")
    sessions = _list_sessions()
    if not sessions:
        respond("No sessions found.")
        return
    respond(f"Recent sessions (/claude resume <id>)\n\n{_format_session_list(sessions)}")


def _cmd_resume(ack, respond, arg):
    sessions = _list_sessions(limit=50)
    if not sessions:
        ack("No sessions to resume.")
        return
    if arg:
        matched = [s for s in sessions if s.sid.startswith(arg)]
        if not matched:
            ack(f"No session matching {arg}.")
            return
        target = matched[0]
    else:
        target = sessions[0]
    ack(f"Resuming {target.sid[:8]} ({target.msg_count} turns)...")
    url = _start_session(resume_id=target.sid)
    respond(url or "Failed to resume session.")


def _cmd_kill_all(ack, _respond, _arg):
    result = _tmux("list-sessions", "-F", "#{session_name}", check=False)
    count = sum(1 for s in result.stdout.strip().split("\n") if s.startswith(CRC_PREFIX))
    if not count:
        ack("No active sessions.")
        return
    _kill_existing_crc_sessions()
    ack(f"Killed {count} session(s).")


COMMANDS = {
    "new": _cmd_new,
    "list": _cmd_list,
    "resume": _cmd_resume,
    "kill-all": _cmd_kill_all,
}


@app.command("/claude")
def handle_claude(ack, respond, command):
    text = (command.get("text") or "").strip()
    parts = text.split(None, 1)
    subcmd = parts[0] if parts else "new"
    arg = parts[1].strip() if len(parts) > 1 else ""

    handler = COMMANDS.get(subcmd, _cmd_new)
    handler(ack, respond, arg)


if __name__ == "__main__":
    print(f"Work dir: {WORK_DIR}")
    print(f"Sessions: {PROJECT_DIR}")
    handler = SocketModeHandler(app, os.environ["SLACK_APP_TOKEN"])
    print("Connected to Slack. Commands: /claude [new|list|resume|kill-all]")
    handler.start()
