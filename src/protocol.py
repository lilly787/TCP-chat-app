"""
protocol.py — Shared message framing utilities for the TCP Chat Application.

TCP provides an ordered byte stream, NOT discrete message boundaries.
This module implements newline-delimited JSON framing to solve that problem.

Each message is a JSON object serialized to a single line, terminated by '\n'.
The receiver buffers incoming bytes and splits on '\n' to extract complete messages.

Message Schema:
{
    "type":  "join" | "leave" | "chat" | "private" | "server" | "error" | "userlist",
    "from":  <username or "SERVER">,
    "to":    <username or "all">,
    "body":  <message text>,
    "ts":    <unix timestamp as float>
}
"""

import json
import time


# ── Message builders ──────────────────────────────────────────────────────────

def make_message(msg_type: str, from_user: str, body: str, to: str = "all") -> dict:
    """Create a structured message dict."""
    return {
        "type": msg_type,
        "from": from_user,
        "to": to,
        "body": body,
        "ts": round(time.time(), 3),
    }


def make_chat(from_user: str, body: str) -> dict:
    return make_message("chat", from_user, body, to="all")


def make_private(from_user: str, to_user: str, body: str) -> dict:
    return make_message("private", from_user, body, to=to_user)


def make_server(body: str) -> dict:
    return make_message("server", "SERVER", body, to="all")


def make_error(body: str, to_user: str = "all") -> dict:
    return make_message("error", "SERVER", body, to=to_user)


def make_join(username: str) -> dict:
    return make_message("join", username, f"{username} has joined the chat.", to="all")


def make_leave(username: str) -> dict:
    return make_message("leave", username, f"{username} has left the chat.", to="all")


def make_userlist(users: list) -> dict:
    return make_message("userlist", "SERVER", ", ".join(users) if users else "(none)", to="all")


# ── Framing: encode / decode ──────────────────────────────────────────────────

def encode(msg: dict) -> bytes:
    """
    Serialize a message dict to newline-terminated UTF-8 bytes.
    The trailing '\\n' is the frame boundary.
    """
    return (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")


def decode_frames(buffer: str) -> tuple[list[dict], list[str], str]:
    """
    Extract all complete newline-delimited JSON frames from the buffer string.

    Returns:
        (messages, bad_lines, leftover)
        messages  — list of successfully decoded message dicts
        bad_lines — list of raw lines that failed JSON decoding (malformed frames)
        leftover  — the partial (incomplete) frame still in the buffer

    This correctly handles:
        - Messages split across multiple TCP reads  → accumulate in buffer
        - Multiple messages in a single TCP read    → split on '\\n', parse each
        - Malformed frames                          → collected in bad_lines so
                                                      the caller can send an error
    """
    messages = []
    bad_lines = []
    lines = buffer.split("\n")
    # The last element is either empty (complete frame ended with \n)
    # or a partial frame that hasn't received its terminating \n yet.
    leftover = lines[-1]
    for line in lines[:-1]:
        line = line.strip()
        if not line:
            continue
        try:
            messages.append(json.loads(line))
        except json.JSONDecodeError:
            # Malformed frame — record it so the server can reply with an error
            bad_lines.append(line[:200])   # truncate for safety
    return messages, bad_lines, leftover


# ── Validation ────────────────────────────────────────────────────────────────

USERNAME_MAX = 20
MESSAGE_MAX = 1024
VALID_TYPES = {"join", "leave", "chat", "private", "server", "error", "userlist"}


def validate_username(name: str) -> str | None:
    """
    Return a cleaned username, or None if invalid.
    Rules: 1–20 chars, alphanumeric + underscore only.
    """
    import re
    if not isinstance(name, str):
        return None
    name = name.strip()
    if not name or len(name) > USERNAME_MAX:
        return None
    if not re.match(r"^\w+$", name):
        return None
    return name


def validate_message(msg: dict) -> bool:
    """Basic structural validation of a decoded message dict."""
    if not isinstance(msg, dict):
        return False
    if msg.get("type") not in VALID_TYPES:
        return False
    if not isinstance(msg.get("body", ""), str):
        return False
    if len(msg.get("body", "")) > MESSAGE_MAX:
        return False
    return True
