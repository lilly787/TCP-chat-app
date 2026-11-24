"""
server.py — Multi-User TCP Chat Server
=======================================
Veritas University Abuja — Data Communication & Networking Assignment

Architecture
------------
- One main thread listens on the TCP server socket (accept loop).
- Each accepted client gets its own daemon thread (handle_client).
- A shared dict `clients` maps socket → username (protected by a Lock).
- All messaging uses newline-delimited JSON framing (see protocol.py).

Transport-layer concepts demonstrated
--------------------------------------
- TCP three-way handshake (SYN → SYN-ACK → ACK) on every accept().
- Ordered, reliable byte-stream delivery via the kernel TCP stack.
- Application-level message framing: bytes are buffered until '\\n' found.
- Graceful FIN/ACK termination vs abrupt RST on unexpected disconnection.
- SO_REUSEADDR to avoid TIME_WAIT blocking on quick server restarts.

Usage
-----
    python server.py [--host HOST] [--port PORT]

Defaults: host=0.0.0.0, port=9999
"""

import argparse
import logging
import socket
import sys
import threading
from datetime import datetime

import protocol as proto

# ── Logging setup ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("server.log", encoding="utf-8"),
    ],
)
log = logging.getLogger("chat-server")

# ── Shared state ──────────────────────────────────────────────────────────────
clients: dict[socket.socket, str] = {}   # sock → username
clients_lock = threading.Lock()


# ── Broadcast helpers ─────────────────────────────────────────────────────────

def broadcast(msg: dict, exclude: socket.socket | None = None) -> None:
    """Send a message to every connected client (optionally excluding one)."""
    data = proto.encode(msg)
    with clients_lock:
        targets = list(clients.keys())
    for sock in targets:
        if sock is exclude:
            continue
        try:
            sock.sendall(data)
        except OSError:
            pass  # broken pipe — handle_client will detect and clean up


def send_to(sock: socket.socket, msg: dict) -> None:
    """Send a message to a single client socket."""
    try:
        sock.sendall(proto.encode(msg))
    except OSError:
        pass


def send_to_user(username: str, msg: dict) -> bool:
    """Send a message to a user by username. Returns True if found."""
    with clients_lock:
        for sock, name in clients.items():
            if name == username:
                send_to(sock, msg)
                return True
    return False


def online_users() -> list[str]:
    with clients_lock:
        return list(clients.values())


# ── Client handler ────────────────────────────────────────────────────────────

def handle_client(conn: socket.socket, addr: tuple) -> None:
    """
    Runs in its own thread for each connected client.

    Phase 1 — Username registration
    Phase 2 — Message relay loop
    Phase 3 — Cleanup on disconnect
    """
    ip, port = addr
    log.info("New connection from %s:%d", ip, port)

    username: str | None = None
    buffer: str = ""   # accumulates raw bytes → decoded string; split on '\n'

    try:
        # ── Phase 1: username negotiation ─────────────────────────────────────
        send_to(conn, proto.make_server("Welcome! Please send your username as: "
                                        '{"type":"join","from":"<name>","to":"all","body":""}'))

        while username is None:
            chunk = conn.recv(4096)
            if not chunk:
                log.info("Client %s:%d disconnected before sending username.", ip, port)
                return

            buffer += chunk.decode("utf-8", errors="replace")
            messages, bad_lines, buffer = proto.decode_frames(buffer)

            for _ in bad_lines:
                send_to(conn, proto.make_error("Malformed message. Send valid JSON."))

            for msg in messages:
                if not proto.validate_message(msg):
                    send_to(conn, proto.make_error("Malformed message. Send valid JSON."))
                    continue

                candidate = proto.validate_username(msg.get("from", ""))
                if not candidate:
                    send_to(conn, proto.make_error(
                        "Invalid username. Use 1–20 alphanumeric/underscore characters."))
                    continue

                # Check for duplicate username
                with clients_lock:
                    taken = candidate in clients.values()
                    if not taken:
                        clients[conn] = candidate
                        username = candidate

                if taken:
                    send_to(conn, proto.make_error(
                        f"Username '{candidate}' is already taken. Choose another."))
                else:
                    log.info("User '%s' registered from %s:%d", username, ip, port)
                    # Confirm registration to new user
                    send_to(conn, proto.make_server(
                        f"Welcome, {username}! You are now connected."))
                    # Send current user list to the newcomer
                    send_to(conn, proto.make_userlist(online_users()))
                    # Announce join to everyone else
                    broadcast(proto.make_join(username), exclude=conn)
                    break

        # ── Phase 2: message relay loop ───────────────────────────────────────
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                # Client sent FIN — graceful disconnect
                break

            buffer += chunk.decode("utf-8", errors="replace")
            messages, bad_lines, buffer = proto.decode_frames(buffer)

            for bad in bad_lines:
                log.warning("Malformed JSON from '%s': %s", username, bad)
                send_to(conn, proto.make_error("Malformed message ignored. Send valid JSON."))

            for msg in messages:
                if not proto.validate_message(msg):
                    log.warning("Invalid message structure from '%s': %s", username, str(msg)[:200])
                    send_to(conn, proto.make_error("Malformed message ignored."))
                    continue

                msg_type = msg.get("type")
                body = msg.get("body", "").strip()

                if msg_type == "chat":
                    if not body:
                        continue
                    log.info("[GROUP] %s: %s", username, body)
                    out = proto.make_chat(username, body)
                    broadcast(out)   # including sender (echo-back for confirmation)

                elif msg_type == "private":
                    target = msg.get("to", "").strip()
                    if not body or not target:
                        send_to(conn, proto.make_error("Private message needs 'to' and 'body'."))
                        continue
                    if target == username:
                        send_to(conn, proto.make_error("You cannot message yourself."))
                        continue
                    out = proto.make_private(username, target, body)
                    if not send_to_user(target, out):
                        send_to(conn, proto.make_error(f"User '{target}' not found or offline."))
                    else:
                        # Echo private message back to sender
                        send_to(conn, out)
                        log.info("[PRIVATE] %s → %s: %s", username, target, body)

                elif msg_type == "userlist":
                    send_to(conn, proto.make_userlist(online_users()))

                elif msg_type == "leave":
                    log.info("User '%s' sent explicit leave.", username)
                    break

                else:
                    send_to(conn, proto.make_error(f"Unknown message type: {msg_type}"))

    except ConnectionResetError:
        # Abrupt termination — RST from client (e.g. process killed)
        log.warning("Connection reset by %s (user: %s) — RST received.", addr, username)
    except OSError as exc:
        log.error("Socket error for %s (user: %s): %s", addr, username, exc)
    finally:
        # ── Phase 3: cleanup ──────────────────────────────────────────────────
        with clients_lock:
            clients.pop(conn, None)
        conn.close()
        if username:
            log.info("User '%s' disconnected from %s:%d", username, ip, port)
            broadcast(proto.make_leave(username))
        else:
            log.info("Unauthenticated client %s:%d disconnected.", ip, port)


# ── Main server loop ──────────────────────────────────────────────────────────

def run_server(host: str = "0.0.0.0", port: int = 9999) -> None:
    """Create the TCP server socket and start accepting connections."""
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # SO_REUSEADDR avoids 'Address already in use' after a quick restart
    # (server enters TIME_WAIT; this lets us rebind immediately)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind((host, port))
    server_sock.listen(10)   # backlog of 10 pending connections

    log.info("=" * 60)
    log.info("TCP Chat Server started on %s:%d", host, port)
    log.info("Waiting for connections… (Ctrl+C to stop)")
    log.info("=" * 60)

    try:
        while True:
            conn, addr = server_sock.accept()
            # Each client runs in its own daemon thread so the server
            # continues to accept() without blocking.
            t = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
            t.start()
            log.info("Active clients: %d", len(clients))
    except KeyboardInterrupt:
        log.info("Server shutting down…")
    finally:
        # Notify all clients
        broadcast(proto.make_server("Server is shutting down. Goodbye!"))
        with clients_lock:
            for sock in list(clients.keys()):
                try:
                    sock.close()
                except OSError:
                    pass
        server_sock.close()
        log.info("Server stopped.")


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TCP Multi-User Chat Server")
    parser.add_argument("--host", default="0.0.0.0",
                        help="Interface to bind (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=9999,
                        help="TCP port to listen on (default: 9999)")
    args = parser.parse_args()
    run_server(args.host, args.port)
