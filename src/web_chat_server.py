"""
web_chat_server.py — Standalone Multi-User TCP Web Chat Server
==============================================================
Veritas University Abuja — Department of Computer Science
Data Communication and Networking (400 Level)

Architecture & Transport Layer Demonstrations:
- Built strictly with Python's STANDARD LIBRARY (socket, threading, json).
  Zero third-party dependencies required.
- Listens on TCP port 9999 (0.0.0.0).
- Dual-Mode Socket Communication:
  1. HTTP/1.1 Engine: Serves the responsive web chat application to any browser.
  2. WebSocket Engine (RFC 6455): Handles bidirectional, full-duplex framing
     directly over the TCP socket connection.
- Demonstrates:
  • TCP 3-Way Handshake on accept()
  • Application-level HTTP & WebSocket framing over raw byte streams
  • Thread-per-client concurrency with mutex thread-safety
  • Graceful connection termination & state cleanup
"""

import base64
import hashlib
import json
import logging
import re
import socket
import struct
import sys
import threading
import time

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)]
)
log = logging.getLogger("tcp-web-server")

# ── Shared State ──────────────────────────────────────────────────────────────
clients = {}  # socket -> username
clients_lock = threading.Lock()

# ── Embedded Responsive Web Chat Interface (HTML5 / CSS3 / JS) ────────────────
HTML_APP = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Veritas University — Multi-User TCP Chat</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
    body { background: #0f172a; color: #f8fafc; display: flex; height: 100vh; overflow: hidden; }

    /* Login Modal */
    #login-overlay { position: fixed; inset: 0; background: rgba(15, 23, 42, 0.95); display: flex; align-items: center; justify-content: center; z-index: 1000; }
    .login-card { background: #1e293b; padding: 36px; border-radius: 16px; width: 90%; max-width: 440px; text-align: center; border: 1px solid #334155; box-shadow: 0 25px 50px -12px rgba(0,0,0,0.7); }
    .login-card h2 { color: #38bdf8; font-size: 24px; margin-bottom: 6px; }
    .login-card p { color: #94a3b8; font-size: 13px; margin-bottom: 24px; line-height: 1.5; }
    .login-card input { width: 100%; padding: 14px 16px; border-radius: 8px; border: 1px solid #475569; background: #0f172a; color: #fff; font-size: 16px; margin-bottom: 16px; outline: none; }
    .login-card input:focus { border-color: #38bdf8; }
    .login-card button { width: 100%; padding: 14px; background: #0284c7; color: white; border: none; border-radius: 8px; font-size: 16px; font-weight: bold; cursor: pointer; transition: 0.2s; }
    .login-card button:hover { background: #0369a1; }

    /* Sidebar */
    #sidebar { width: 280px; background: #1e293b; border-right: 1px solid #334155; display: flex; flex-direction: column; }
    .sidebar-header { padding: 18px 16px; border-bottom: 1px solid #334155; background: #131c2e; }
    .sidebar-header h1 { font-size: 16px; color: #38bdf8; }
    .sidebar-header .sub { font-size: 11px; color: #94a3b8; margin-top: 2px; }
    .status-badge { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: #10b981; margin-top: 6px; }
    .status-dot { width: 8px; height: 8px; background: #10b981; border-radius: 50%; box-shadow: 0 0 8px #10b981; }
    .user-list { flex: 1; overflow-y: auto; padding: 14px; }
    .user-list h3 { font-size: 11px; text-transform: uppercase; color: #64748b; margin-bottom: 10px; letter-spacing: 0.05em; }
    .user-item { padding: 10px 12px; border-radius: 6px; margin-bottom: 4px; display: flex; align-items: center; gap: 8px; font-size: 14px; color: #cbd5e1; cursor: pointer; transition: 0.15s; }
    .user-item:hover { background: #334155; color: #fff; }
    .user-item.me { color: #38bdf8; font-weight: bold; background: rgba(56, 189, 248, 0.1); }

    /* Main Chat */
    #chat-main { flex: 1; display: flex; flex-direction: column; background: #0f172a; }
    
    /* Live Transport Layer Banner */
    .transport-banner { background: #1e293b; padding: 10px 18px; border-bottom: 1px solid #334155; font-size: 12px; color: #94a3b8; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }
    .badge { background: #0369a1; color: white; padding: 3px 8px; border-radius: 4px; font-weight: bold; font-size: 11px; }

    /* Messages Stream */
    #messages-area { flex: 1; overflow-y: auto; padding: 18px; display: flex; flex-direction: column; gap: 12px; }
    .msg { max-width: 75%; padding: 10px 14px; border-radius: 12px; font-size: 14px; line-height: 1.45; word-break: break-word; }
    .msg-incoming { background: #1e293b; align-self: flex-start; border: 1px solid #334155; }
    .msg-outgoing { background: #0284c7; align-self: flex-end; color: white; }
    .msg-system { align-self: center; background: rgba(51, 65, 85, 0.5); color: #94a3b8; font-size: 12px; padding: 4px 14px; border-radius: 20px; text-align: center; }
    .msg-private { background: #4c1d95; align-self: flex-start; border: 1px solid #6d28d9; }
    .msg-header { font-size: 11px; font-weight: bold; margin-bottom: 2px; color: #38bdf8; }
    .msg-time { font-size: 10px; color: #94a3b8; margin-top: 4px; text-align: right; }
    .msg-outgoing .msg-time { color: #bae6fd; }

    /* Input Bar */
    #input-bar { padding: 14px 18px; background: #1e293b; border-top: 1px solid #334155; display: flex; gap: 10px; }
    #msg-input { flex: 1; padding: 12px 16px; border-radius: 8px; border: 1px solid #475569; background: #0f172a; color: white; font-size: 15px; outline: none; }
    #msg-input:focus { border-color: #38bdf8; }
    #send-btn { padding: 12px 24px; background: #0284c7; color: white; border: none; border-radius: 8px; font-weight: bold; cursor: pointer; transition: 0.15s; }
    #send-btn:hover { background: #0369a1; }

    @media (max-width: 680px) {
      #sidebar { display: none; }
      .transport-banner { font-size: 11px; }
    }
  </style>
</head>
<body>

  <!-- Login Modal -->
  <div id="login-overlay">
    <div class="login-card">
      <h2>Veritas TCP Chat</h2>
      <p>Data Communication & Networking (400L Practical)<br>Deployed Live on AWS EC2</p>
      <input type="text" id="name-input" placeholder="Enter your nickname..." autofocus maxlength="20">
      <button onclick="startSession()">Join Chat Room</button>
    </div>
  </div>

  <!-- Sidebar -->
  <div id="sidebar">
    <div class="sidebar-header">
      <h1>Veritas TCP Chat</h1>
      <div class="sub">400L Computer Science</div>
      <div class="status-badge">
        <span class="status-dot"></span>
        <span id="socket-status">Connecting...</span>
      </div>
    </div>
    <div class="user-list">
      <h3>Online Users (<span id="count">0</span>)</h3>
      <div id="users-box"></div>
    </div>
  </div>

  <!-- Main Chat -->
  <div id="chat-main">
    <div class="transport-banner">
      <div>
        <span class="badge">TRANSPORT LAYER: TCP</span>
        <span style="margin-left: 6px;">Port 9999 (Full-Duplex Sockets)</span>
      </div>
      <div id="tcp-state">State: Handshake Complete</div>
    </div>

    <div id="messages-area"></div>

    <form id="input-bar" onsubmit="postMessage(event)">
      <input type="text" id="msg-input" placeholder="Type a message... (Tip: /msg &lt;username&gt; &lt;text&gt; for private)" autocomplete="off">
      <button type="submit" id="send-btn">Send</button>
    </form>
  </div>

  <script>
    let ws = null;
    let username = "";

    function startSession() {
      const val = document.getElementById("name-input").value.trim();
      if (!val) return alert("Please enter your name");
      if (!/^[a-zA-Z0-9_]{1,20}$/.test(val)) return alert("Name must be 1-20 alphanumeric characters");
      
      username = val;
      document.getElementById("login-overlay").style.display = "none";
      openWebSocket();
    }

    document.getElementById("name-input").addEventListener("keypress", (e) => {
      if (e.key === "Enter") startSession();
    });

    function openWebSocket() {
      const loc = window.location;
      const wsProto = loc.protocol === "https:" ? "wss:" : "ws:";
      const target = `${wsProto}//${loc.host}/ws`;

      ws = new WebSocket(target);

      ws.onopen = () => {
        document.getElementById("socket-status").innerText = "TCP Connected";
        document.getElementById("tcp-state").innerText = "TCP State: ESTABLISHED";
        // Send join frame
        ws.send(JSON.stringify({ type: "join", from: username }));
      };

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          onMessageReceived(msg);
        } catch (e) {
          console.error("Frame parse error:", event.data);
        }
      };

      ws.onclose = () => {
        document.getElementById("socket-status").innerText = "Disconnected";
        document.getElementById("tcp-state").innerText = "TCP State: CLOSED (FIN/RST)";
        printSystem("Disconnected from server. Please reload page to reconnect.");
      };
    }

    function onMessageReceived(msg) {
      if (msg.type === "chat") {
        printChat(msg.from, msg.body, msg.from === username, msg.ts);
      } else if (msg.type === "private") {
        printPrivate(msg.from, msg.to, msg.body, msg.from === username, msg.ts);
      } else if (msg.type === "system" || msg.type === "server" || msg.type === "join" || msg.type === "leave") {
        printSystem(msg.body);
      } else if (msg.type === "userlist") {
        renderUsers(msg.users);
      } else if (msg.type === "error") {
        alert("Error from server: " + msg.body);
      }
    }

    function printChat(from, body, isMe, ts) {
      const area = document.getElementById("messages-area");
      const div = document.createElement("div");
      div.className = `msg ${isMe ? 'msg-outgoing' : 'msg-incoming'}`;
      const timeStr = new Date((ts || Date.now() / 1000) * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      div.innerHTML = `
        ${!isMe ? `<div class="msg-header">${escape(from)}</div>` : ''}
        <div>${escape(body)}</div>
        <div class="msg-time">${timeStr}</div>
      `;
      area.appendChild(div);
      area.scrollTop = area.scrollHeight;
    }

    function printPrivate(from, to, body, isMe, ts) {
      const area = document.getElementById("messages-area");
      const div = document.createElement("div");
      div.className = "msg msg-private";
      const timeStr = new Date((ts || Date.now() / 1000) * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      div.innerHTML = `
        <div class="msg-header" style="color: #c084fc;">[PRIVATE] ${isMe ? 'To ' + escape(to) : 'From ' + escape(from)}</div>
        <div>${escape(body)}</div>
        <div class="msg-time">${timeStr}</div>
      `;
      area.appendChild(div);
      area.scrollTop = area.scrollHeight;
    }

    function printSystem(text) {
      const area = document.getElementById("messages-area");
      const div = document.createElement("div");
      div.className = "msg msg-system";
      div.innerText = text;
      area.appendChild(div);
      area.scrollTop = area.scrollHeight;
    }

    function renderUsers(list) {
      const box = document.getElementById("users-box");
      document.getElementById("count").innerText = list.length;
      box.innerHTML = "";
      list.forEach(u => {
        const item = document.createElement("div");
        item.className = `user-item ${u === username ? 'me' : ''}`;
        item.innerHTML = `<span class="status-dot"></span> ${escape(u)} ${u === username ? '(You)' : ''}`;
        if (u !== username) {
          item.onclick = () => {
            const inp = document.getElementById("msg-input");
            inp.value = `/msg ${u} `;
            inp.focus();
          };
        }
        box.appendChild(item);
      });
    }

    function postMessage(e) {
      e.preventDefault();
      const inp = document.getElementById("msg-input");
      const text = inp.value.trim();
      if (!text || !ws || ws.readyState !== WebSocket.OPEN) return;

      if (text.startsWith("/msg ")) {
        const parts = text.substring(5).split(" ", 1);
        const to = parts[0];
        const body = text.substring(5 + to.length).trim();
        if (to && body) {
          ws.send(JSON.stringify({ type: "private", to: to, body: body }));
        }
      } else {
        ws.send(JSON.stringify({ type: "chat", body: text }));
      }
      inp.value = "";
    }

    function escape(str) {
      return (str || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }
  </script>
</body>
</html>
"""

# ── RFC 6455 WebSocket Handshake & Frame Utilities ───────────────────────────
WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

def create_ws_accept(sec_key: str) -> str:
    """Computes Sec-WebSocket-Accept token required by RFC 6455 Section 4.2.2."""
    raw = (sec_key.strip() + WS_GUID).encode("utf-8")
    return base64.b64encode(hashlib.sha1(raw).digest()).decode("utf-8")

def encode_ws_frame(text: str) -> bytes:
    """Encodes a UTF-8 text string into an RFC 6455 unmasked server frame."""
    payload = text.encode("utf-8")
    length = len(payload)
    if length <= 125:
        header = bytes([0x81, length])
    elif length <= 65535:
        header = struct.pack("!BBH", 0x81, 126, length)
    else:
        header = struct.pack("!BBQ", 0x81, 127, length)
    return header + payload

def decode_ws_frame(conn: socket.socket) -> str | None:
    """Reads and unmasks an incoming client WebSocket frame over the TCP stream."""
    try:
        head = conn.recv(2)
        if not head or len(head) < 2:
            return None
        
        opcode = head[0] & 0x0F
        if opcode == 0x08:  # Client sent Close frame
            return None
        
        is_masked = (head[1] & 0x80) != 0
        length = head[1] & 0x7F

        if length == 126:
            ext = conn.recv(2)
            if len(ext) < 2: return None
            length = struct.unpack("!H", ext)[0]
        elif length == 127:
            ext = conn.recv(8)
            if len(ext) < 8: return None
            length = struct.unpack("!Q", ext)[0]

        mask = conn.recv(4) if is_masked else b""
        payload = b""
        while len(payload) < length:
            chunk = conn.recv(min(4096, length - len(payload)))
            if not chunk:
                return None
            payload += chunk

        if is_masked:
            payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))

        return payload.decode("utf-8", errors="replace")
    except (socket.error, ConnectionResetError):
        return None

# ── Broadcast Helpers ─────────────────────────────────────────────────────────
def ws_send(conn: socket.socket, msg_dict: dict):
    try:
        data = encode_ws_frame(json.dumps(msg_dict))
        conn.sendall(data)
    except OSError:
        pass

def ws_broadcast(msg_dict: dict, exclude: socket.socket | None = None):
    data = encode_ws_frame(json.dumps(msg_dict))
    with clients_lock:
        targets = list(clients.keys())
    for sock in targets:
        if sock is not exclude:
            try:
                sock.sendall(data)
            except OSError:
                pass

def ws_broadcast_userlist():
    with clients_lock:
        names = list(clients.values())
    ws_broadcast({"type": "userlist", "users": names})

# ── Client Connection Lifecycle ───────────────────────────────────────────────
def handle_connection(conn: socket.socket, addr: tuple):
    ip, port = addr
    username = None

    try:
        # Read the initial HTTP request over the raw TCP socket
        initial_bytes = conn.recv(4096)
        if not initial_bytes:
            conn.close()
            return
        
        req_text = initial_bytes.decode("utf-8", errors="replace")
        lines = req_text.split("\r\n")
        req_line = lines[0] if lines else ""

        # Case 1: Standard Browser HTTP GET request (Serve the Web Application)
        if req_line.startswith("GET / ") or req_line.startswith("GET /index.html "):
            log.info("HTTP GET from %s:%d -> Serving Web Chat HTML App", ip, port)
            html_bytes = HTML_APP.encode("utf-8")
            response = (
                "HTTP/1.1 200 OK\r\n"
                "Content-Type: text/html; charset=utf-8\r\n"
                f"Content-Length: {len(html_bytes)}\r\n"
                "Connection: close\r\n"
                "\r\n"
            ).encode("utf-8") + html_bytes
            conn.sendall(response)
            conn.close()
            return

        # Case 2: WebSocket Upgrade Handshake (Upgrade TCP socket to WebSocket)
        headers = {}
        for line in lines[1:]:
            if ": " in line:
                k, v = line.split(": ", 1)
                headers[k.lower()] = v.strip()

        if "upgrade" in headers.get("connection", "").lower() and headers.get("upgrade", "").lower() == "websocket":
            sec_key = headers.get("sec-websocket-key")
            if not sec_key:
                conn.close()
                return

            accept_token = create_ws_accept(sec_key)
            handshake_resp = (
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept_token}\r\n"
                "\r\n"
            ).encode("utf-8")
            conn.sendall(handshake_resp)
            log.info("WebSocket Handshake Complete for %s:%d (TCP Socket Upgraded)", ip, port)

            # WebSocket Message Relay Loop
            while True:
                frame_text = decode_ws_frame(conn)
                if frame_text is None:
                    break  # Disconnect (TCP FIN or RST)

                try:
                    data = json.loads(frame_text)
                except json.JSONDecodeError:
                    ws_send(conn, {"type": "error", "body": "Malformed JSON frame"})
                    continue

                msg_type = data.get("type")

                # Phase 1: User Registration
                if msg_type == "join" and username is None:
                    candidate = (data.get("from") or data.get("username") or "").strip()
                    if not re.match(r"^\w{1,20}$", candidate):
                        ws_send(conn, {"type": "error", "body": "Username must be 1-20 alphanumeric characters."})
                        continue

                    with clients_lock:
                        if candidate in clients.values():
                            ws_send(conn, {"type": "error", "body": f"Nickname '{candidate}' is already taken."})
                            continue
                        clients[conn] = candidate
                        username = candidate

                    log.info("User registered: '%s' from %s:%d", username, ip, port)
                    ws_send(conn, {"type": "system", "body": f"Welcome {username}! Connected via TCP Sockets."})
                    ws_broadcast({"type": "system", "body": f"*** {username} has joined the chat"}, exclude=conn)
                    ws_broadcast_userlist()

                # Phase 2: Broadcast Chat
                elif msg_type == "chat" and username:
                    body = data.get("body", "").strip()
                    if body:
                        log.info("[GROUP] %s: %s", username, body)
                        out = {"type": "chat", "from": username, "body": body, "ts": time.time()}
                        ws_broadcast(out)

                # Phase 3: Private Messaging
                elif msg_type == "private" and username:
                    target = data.get("to", "").strip()
                    body = data.get("body", "").strip()
                    if target and body:
                        target_sock = None
                        with clients_lock:
                            for s, name in clients.items():
                                if name == target:
                                    target_sock = s
                                    break
                        if target_sock:
                            out = {"type": "private", "from": username, "to": target, "body": body, "ts": time.time()}
                            ws_send(target_sock, out)
                            ws_send(conn, out)
                            log.info("[PRIVATE] %s -> %s: %s", username, target, body)
                        else:
                            ws_send(conn, {"type": "system", "body": f"User '{target}' is offline."})

        else:
            # Fallback HTTP 400
            conn.sendall(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n")
            conn.close()

    except (ConnectionResetError, socket.error):
        pass
    finally:
        with clients_lock:
            clients.pop(conn, None)
        conn.close()
        if username:
            log.info("User disconnected: '%s'", username)
            ws_broadcast({"type": "system", "body": f"*** {username} has left the chat"})
            ws_broadcast_userlist()

# ── Main Server Loop ──────────────────────────────────────────────────────────
def run_server(host="0.0.0.0", port=9999):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((host, port))
    server.listen(25)

    log.info("=" * 65)
    log.info("Veritas TCP Web Chat Server is LIVE on http://%s:%d", host, port)
    log.info("Open this URL in any browser (Chrome, Safari, Edge, Mobile)")
    log.info("=" * 65)

    try:
        while True:
            conn, addr = server.accept()
            t = threading.Thread(target=handle_connection, args=(conn, addr), daemon=True)
            t.start()
    except KeyboardInterrupt:
        log.info("Server shutting down...")
    finally:
        server.close()

if __name__ == "__main__":
    p = 9999
    if len(sys.argv) > 1:
        p = int(sys.argv[1])
    run_server("0.0.0.0", p)
