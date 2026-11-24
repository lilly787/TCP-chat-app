"""
client.py — Interactive TCP Chat Client
========================================
Veritas University Abuja — Data Communication & Networking Assignment

How it works
------------
- Connects to the server via TCP (three-way handshake).
- Sends a JSON 'join' frame with the chosen username.
- Two threads run concurrently:
    • recv_thread  — continuously reads from the socket and prints messages.
    • main thread  — reads user input from the terminal and sends messages.
- Newline-delimited JSON framing identical to the server side (protocol.py).

Commands (typed in the terminal)
---------------------------------
    /msg <user> <text>   — private message to <user>
    /users               — list online users
    /quit                — disconnect and exit

Usage
-----
    python client.py [--host HOST] [--port PORT] [--username NAME]

Defaults: host=127.0.0.1, port=9999
"""

import argparse
import json
import socket
import sys
import threading
import time

# Allow running from anywhere by adding src/ to the path
sys.path.insert(0, __file__.rsplit("\\", 1)[0] if "\\" in __file__ else ".")

import protocol as proto

# ── ANSI colour helpers (graceful fallback on Windows without VT support) ─────
RESET  = "\033[0m"
BOLD   = "\033[1m"
GREEN  = "\033[92m"
CYAN   = "\033[96m"
YELLOW = "\033[93m"
RED    = "\033[91m"
GREY   = "\033[90m"

def colour(text: str, code: str) -> str:
    return f"{code}{text}{RESET}"

# ── Shared state ──────────────────────────────────────────────────────────────
running = threading.Event()
running.set()


# ── Display helpers ───────────────────────────────────────────────────────────

def fmt_time(ts: float) -> str:
    return time.strftime("%H:%M:%S", time.localtime(ts))


def print_msg(msg: dict) -> None:
    """Pretty-print a received message based on its type."""
    ts   = fmt_time(msg.get("ts", time.time()))
    from_= msg.get("from", "?")
    body = msg.get("body", "")
    mtype = msg.get("type", "")

    if mtype == "chat":
        print(f"\r{colour(ts, GREY)} {colour(from_, GREEN)}: {body}")
    elif mtype == "private":
        print(f"\r{colour(ts, GREY)} {colour('[PM]', YELLOW)} "
              f"{colour(from_, CYAN)} → {msg.get('to','?')}: {body}")
    elif mtype in ("server", "join", "leave", "userlist"):
        print(f"\r{colour(ts, GREY)} {colour('*** ' + body, CYAN)}")
    elif mtype == "error":
        print(f"\r{colour(ts, GREY)} {colour('[ERROR] ' + body, RED)}")
    else:
        print(f"\r{colour(ts, GREY)} {body}")

    # Re-print the prompt so the input line doesn't disappear
    print("> ", end="", flush=True)


# ── Receive thread ────────────────────────────────────────────────────────────

def recv_loop(sock: socket.socket) -> None:
    """
    Continuously reads bytes from the server socket.
    Buffers partial frames; splits on '\\n' to extract complete JSON messages.
    """
    buffer = ""
    while running.is_set():
        try:
            chunk = sock.recv(4096)
            if not chunk:
                print(colour("\n[Disconnected from server]", RED))
                running.clear()
                break
            buffer += chunk.decode("utf-8", errors="replace")
            messages, _, buffer = proto.decode_frames(buffer)
            for msg in messages:
                print_msg(msg)
        except OSError:
            if running.is_set():
                print(colour("\n[Connection lost]", RED))
            running.clear()
            break


# ── Main send loop ────────────────────────────────────────────────────────────

def send_loop(sock: socket.socket, username: str) -> None:
    """
    Reads user input from stdin and sends JSON-framed messages to the server.
    Handles /msg, /users and /quit commands.
    """
    print(colour(
        f"\nConnected as '{username}'. Commands: /msg <user> <text> | /users | /quit\n",
        CYAN))
    print("> ", end="", flush=True)

    while running.is_set():
        try:
            line = input()
        except (EOFError, KeyboardInterrupt):
            break

        line = line.strip()
        if not line:
            print("> ", end="", flush=True)
            continue

        if line.lower() == "/quit":
            sock.sendall(proto.encode(proto.make_message("leave", username, "")))
            running.clear()
            break

        elif line.lower() == "/users":
            sock.sendall(proto.encode(proto.make_message("userlist", username, "")))

        elif line.lower().startswith("/msg "):
            # /msg <target> <body...>
            parts = line[5:].split(" ", 1)
            if len(parts) < 2 or not parts[1].strip():
                print(colour("[Usage] /msg <username> <message>", YELLOW))
            else:
                target, body = parts[0].strip(), parts[1].strip()
                sock.sendall(proto.encode(proto.make_private(username, target, body)))

        elif line.startswith("/"):
            print(colour(f"[Unknown command] '{line}'. Try /msg /users /quit", YELLOW))

        else:
            sock.sendall(proto.encode(proto.make_chat(username, line)))

        print("> ", end="", flush=True)


# ── Connection & username handshake ──────────────────────────────────────────

def connect(host: str, port: int, username: str) -> socket.socket:
    """
    Establish TCP connection (triggers SYN → SYN-ACK → ACK handshake)
    and register the username with the server.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    print(colour(f"Connecting to {host}:{port}…", CYAN))
    sock.connect((host, port))               # TCP three-way handshake here
    print(colour(f"Connected. Registering as '{username}'…", CYAN))

    # Send join frame
    sock.sendall(proto.encode(proto.make_join(username)))
    return sock


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="TCP Chat Client")
    parser.add_argument("--host", default="127.0.0.1",
                        help="Server IP or hostname (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=9999,
                        help="Server port (default: 9999)")
    parser.add_argument("--username", default=None,
                        help="Your chat username (prompted if omitted)")
    args = parser.parse_args()

    # Prompt for username if not supplied on the command line
    username = args.username
    while not proto.validate_username(username or ""):
        username = input("Enter username (1-20 alphanumeric/_): ").strip()

    try:
        sock = connect(args.host, args.port, username)
    except ConnectionRefusedError:
        print(colour(f"[Error] Could not connect to {args.host}:{args.port}. "
                     "Is the server running?", RED))
        sys.exit(1)
    except OSError as exc:
        print(colour(f"[Error] {exc}", RED))
        sys.exit(1)

    # Start receiver thread
    t = threading.Thread(target=recv_loop, args=(sock,), daemon=True)
    t.start()

    # Main thread handles sending (blocking input loop)
    try:
        send_loop(sock, username)
    finally:
        running.clear()
        try:
            sock.shutdown(socket.SHUT_RDWR)   # sends FIN
        except OSError:
            pass
        sock.close()
        print(colour("Disconnected. Goodbye!", CYAN))


if __name__ == "__main__":
    main()
