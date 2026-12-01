"""
web_server.py — Multi-User Web Chat Server (WebSockets over TCP)
===============================================================
Veritas University Abuja — Department of Computer Science
Data Communication and Networking (400 Level)

Implementation Architecture:
- Single-port server listening on port 9999.
- Serves the modern HTML5/CSS3/JavaScript chat interface on HTTP GET /.
- Handles bidirectional real-time messaging via WebSockets on ws://.
- As required by Section 6 of the assignment, WebSockets run directly on top of
  the TCP transport layer (RFC 6455). Every WebSocket connection begins with an
  HTTP Upgrade request executed over a standard TCP 3-way handshake.
"""

import asyncio
import json
import logging
import re
import sys
import time

try:
    from websockets.asyncio.server import serve
    from websockets.http11 import Response
except ImportError:
    from websockets.server import serve
    Response = None

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)]
)
log = logging.getLogger("web-chat-server")

# Connected clients: websocket -> username
clients = {}
clients_lock = asyncio.Lock()

# ── Embedded HTML / CSS / JS Single-Page Application ─────────────────────────
HTML_CONTENT = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Veritas TCP Web Chat | 400L Networking</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
    body { background: #0f172a; color: #f8fafc; display: flex; height: 100vh; overflow: hidden; }
    
    /* Login Modal */
    #login-modal { position: fixed; inset: 0; background: rgba(15, 23, 42, 0.95); display: flex; align-items: center; justify-content: center; z-index: 100; }
    .login-box { background: #1e293b; padding: 32px; border-radius: 16px; width: 90%; max-width: 420px; box-shadow: 0 20px 25px -5px rgba(0,0,0,0.5); text-align: center; border: 1px solid #334155; }
    .login-box h2 { color: #38bdf8; font-size: 24px; margin-bottom: 8px; }
    .login-box p { color: #94a3b8; font-size: 14px; margin-bottom: 24px; }
    .login-box input { width: 100%; padding: 12px 16px; border-radius: 8px; border: 1px solid #475569; background: #0f172a; color: white; font-size: 16px; margin-bottom: 16px; outline: none; }
    .login-box input:focus { border-color: #38bdf8; }
    .login-box button { width: 100%; padding: 12px; background: #0284c7; color: white; border: none; border-radius: 8px; font-size: 16px; font-weight: bold; cursor: pointer; transition: 0.2s; }
    .login-box button:hover { background: #0369a1; }
    
    /* Sidebar */
    #sidebar { width: 280px; background: #1e293b; border-right: 1px solid #334155; display: flex; flex-direction: column; }
    .sidebar-header { padding: 16px; border-bottom: 1px solid #334155; }
    .sidebar-header h1 { font-size: 16px; color: #38bdf8; }
    .sidebar-header .status { font-size: 12px; color: #10b981; display: flex; align-items: center; gap: 6px; margin-top: 4px; }
    .status-dot { width: 8px; height: 8px; background: #10b981; border-radius: 50%; }
    .user-list { flex: 1; overflow-y: auto; padding: 12px; }
    .user-list h3 { font-size: 12px; text-transform: uppercase; color: #64748b; margin-bottom: 8px; letter-spacing: 0.05em; }
    .user-item { padding: 8px 12px; border-radius: 6px; margin-bottom: 4px; display: flex; align-items: center; gap: 8px; font-size: 14px; color: #cbd5e1; cursor: pointer; }
    .user-item:hover { background: #334155; }
    .user-item.me { color: #38bdf8; font-weight: bold; }
    
    /* Main Chat */
    #chat-area { flex: 1; display: flex; flex-direction: column; background: #0f172a; }
    
    /* TCP Transport Info Banner */
    .transport-bar { background: #1e293b; padding: 10px 16px; border-bottom: 1px solid #334155; font-size: 12px; color: #94a3b8; display: flex; justify-content: space-between; align-items: center; }
    .transport-tag { background: #0369a1; color: white; padding: 2px 8px; border-radius: 4px; font-weight: bold; font-size: 11px; }
    
    /* Messages Stream */
    #messages { flex: 1; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 12px; }
    .msg { max-width: 75%; padding: 10px 14px; border-radius: 12px; font-size: 14px; line-height: 1.4; word-break: break-word; }
    .msg-incoming { background: #1e293b; align-self: flex-start; border: 1px solid #334155; }
    .msg-outgoing { background: #0284c7; align-self: flex-end; color: white; }
    .msg-system { align-self: center; background: rgba(51, 65, 85, 0.4); color: #94a3b8; font-size: 12px; padding: 4px 12px; border-radius: 20px; }
    .msg-private { background: #4c1d95; align-self: flex-start; border: 1px solid #6d28d9; }
    .msg-header { font-size: 11px; font-weight: bold; margin-bottom: 2px; color: #38bdf8; }
    .msg-time { font-size: 10px; color: #94a3b8; margin-top: 4px; text-align: right; }
    .msg-outgoing .msg-time { color: #bae6fd; }
    
    /* Input Form */
    #input-bar { padding: 16px; background: #1e293b; border-top: 1px solid #334155; display: flex; gap: 8px; }
    #msg-input { flex: 1; padding: 12px 16px; border-radius: 8px; border: 1px solid #475569; background: #0f172a; color: white; font-size: 15px; outline: none; }
    #msg-input:focus { border-color: #38bdf8; }
    #send-btn { padding: 12px 24px; background: #0284c7; color: white; border: none; border-radius: 8px; font-weight: bold; cursor: pointer; }
    #send-btn:hover { background: #0369a1; }
    
    @media(max-width: 640px) {
      #sidebar { display: none; }
    }
  </style>
</head>
<body>

  <!-- Login Modal -->
  <div id="login-modal">
    <div class="login-box">
      <h2>Veritas TCP Web Chat</h2>
      <p>Data Communication & Networking (400L Practical)</p>
      <input type="text" id="username-input" placeholder="Enter your nickname..." autofocus maxlength="20">
      <button onclick="joinChat()">Join Chat Room</button>
    </div>
  </div>

  <!-- Sidebar -->
  <div id="sidebar">
    <div class="sidebar-header">
      <h1>Veritas TCP Chat</h1>
      <div class="status">
        <span class="status-dot"></span>
        <span id="conn-status">Connecting to TCP...</span>
      </div>
    </div>
    <div class="user-list">
      <h3>Active Users (<span id="user-count">0</span>)</h3>
      <div id="users-container"></div>
    </div>
  </div>

  <!-- Main Chat Area -->
  <div id="chat-area">
    <div class="transport-bar">
      <div>
        <span class="transport-tag">TRANSPORT: TCP</span>
        <span style="margin-left: 8px;">Protocol: WebSockets (RFC 6455 over TCP Port 9999)</span>
      </div>
      <div id="transport-meta">State: Handshake Completed</div>
    </div>

    <div id="messages"></div>

    <form id="input-bar" onsubmit="sendMessage(event)">
      <input type="text" id="msg-input" placeholder="Type a message... (Use /msg &lt;user&gt; &lt;text&gt; for private)" autocomplete="off">
      <button type="submit" id="send-btn">Send</button>
    </form>
  </div>

  <script>
    let ws = null;
    let myUsername = "";

    function joinChat() {
      const name = document.getElementById("username-input").value.trim();
      if (!name) return alert("Please enter a username");
      if (!/^[a-zA-Z0-9_]{1,20}$/.test(name)) return alert("Username must be 1-20 alphanumeric characters");
      
      myUsername = name;
      document.getElementById("login-modal").style.display = "none";
      connectWebSocket();
    }

    document.getElementById("username-input").addEventListener("keypress", (e) => {
      if (e.key === "Enter") joinChat();
    });

    function connectWebSocket() {
      const protocol = location.protocol === "https:" ? "wss:" : "ws:";
      const wsUrl = `${protocol}//${location.host}/ws`;
      
      ws = new WebSocket(wsUrl);

      ws.onopen = () => {
        document.getElementById("conn-status").innerText = "TCP Connected";
        document.getElementById("transport-meta").innerText = "TCP State: ESTABLISHED";
        // Send join frame
        ws.send(JSON.stringify({ type: "join", username: myUsername }));
      };

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          handleMessage(msg);
        } catch (e) {
          console.error("Invalid frame", event.data);
        }
      };

      ws.onclose = () => {
        document.getElementById("conn-status").innerText = "Disconnected";
        document.getElementById("transport-meta").innerText = "TCP State: CLOSED (FIN/RST)";
        addSystemMessage("Connection to chat server lost. Please refresh to reconnect.");
      };

      ws.onerror = (err) => {
        console.error("WebSocket Error:", err);
      };
    }

    function handleMessage(msg) {
      if (msg.type === "chat") {
        addChatMessage(msg.from, msg.body, msg.from === myUsername, msg.ts);
      } else if (msg.type === "private") {
        addPrivateMessage(msg.from, msg.to, msg.body, msg.from === myUsername, msg.ts);
      } else if (msg.type === "system" || msg.type === "server" || msg.type === "join" || msg.type === "leave") {
        addSystemMessage(msg.body);
      } else if (msg.type === "userlist") {
        updateUserList(msg.users);
      } else if (msg.type === "error") {
        alert("Server Error: " + msg.body);
      }
    }

    function addChatMessage(from, body, isMe, ts) {
      const c = document.getElementById("messages");
      const div = document.createElement("div");
      div.className = `msg ${isMe ? 'msg-outgoing' : 'msg-incoming'}`;
      
      const timeStr = new Date((ts || Date.now() / 1000) * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      div.innerHTML = `
        ${!isMe ? `<div class="msg-header">${escapeHtml(from)}</div>` : ''}
        <div>${escapeHtml(body)}</div>
        <div class="msg-time">${timeStr}</div>
      `;
      c.appendChild(div);
      c.scrollTop = c.scrollHeight;
    }

    function addPrivateMessage(from, to, body, isMe, ts) {
      const c = document.getElementById("messages");
      const div = document.createElement("div");
      div.className = "msg msg-private";
      const timeStr = new Date((ts || Date.now() / 1000) * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      div.innerHTML = `
        <div class="msg-header" style="color: #c084fc;">[PRIVATE] ${isMe ? 'To ' + escapeHtml(to) : 'From ' + escapeHtml(from)}</div>
        <div>${escapeHtml(body)}</div>
        <div class="msg-time">${timeStr}</div>
      `;
      c.appendChild(div);
      c.scrollTop = c.scrollHeight;
    }

    function addSystemMessage(text) {
      const c = document.getElementById("messages");
      const div = document.createElement("div");
      div.className = "msg msg-system";
      div.innerText = text;
      c.appendChild(div);
      c.scrollTop = c.scrollHeight;
    }

    function updateUserList(users) {
      const container = document.getElementById("users-container");
      document.getElementById("user-count").innerText = users.length;
      container.innerHTML = "";
      users.forEach(u => {
        const item = document.createElement("div");
        item.className = `user-item ${u === myUsername ? 'me' : ''}`;
        item.innerHTML = `<span class="status-dot"></span> ${escapeHtml(u)} ${u === myUsername ? '(You)' : ''}`;
        if (u !== myUsername) {
          item.onclick = () => {
            const input = document.getElementById("msg-input");
            input.value = `/msg ${u} `;
            input.focus();
          };
        }
        container.appendChild(item);
      });
    }

    function sendMessage(e) {
      e.preventDefault();
      const input = document.getElementById("msg-input");
      const text = input.value.trim();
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
      input.value = "";
    }

    function escapeHtml(str) {
      return (str || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }
  </script>
</body>
</html>
"""

# ── Broadcast & Messaging Helpers ─────────────────────────────────────────────
async def broadcast(message_dict, exclude=None):
    data = json.dumps(message_dict)
    async with clients_lock:
        targets = list(clients.keys())
    for ws in targets:
        if ws is not exclude:
            try:
                await ws.send(data)
            except Exception:
                pass

async def send_userlist():
    async with clients_lock:
        names = list(clients.values())
    msg = {"type": "userlist", "users": names}
    await broadcast(msg)

# ── WebSocket Handler ─────────────────────────────────────────────────────────
async def chat_handler(websocket):
    username = None
    peer = websocket.remote_address
    log.info("New TCP connection from %s:%s (WebSocket Handshake)", peer[0], peer[1])

    try:
        async for raw in websocket:
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send(json.dumps({"type": "error", "body": "Malformed JSON frame"}))
                continue

            msg_type = data.get("type")

            # Phase 1: User Registration
            if msg_type == "join" and username is None:
                candidate = (data.get("username") or "").strip()
                if not re.match(r"^\w{1,20}$", candidate):
                    await websocket.send(json.dumps({"type": "error", "body": "Invalid username (1-20 alphanumeric only)"}))
                    continue

                async with clients_lock:
                    if candidate in clients.values():
                        await websocket.send(json.dumps({"type": "error", "body": f"Nickname '{candidate}' is already taken"}))
                        continue
                    clients[websocket] = candidate
                    username = candidate

                log.info("User registered: '%s' from %s", username, peer)
                await websocket.send(json.dumps({"type": "system", "body": f"Welcome {username}! Connected via TCP WebSocket."}))
                await broadcast({"type": "system", "body": f"*** {username} has joined the chat"}, exclude=websocket)
                await send_userlist()

            # Phase 2: Message Relay
            elif msg_type == "chat" and username:
                body = data.get("body", "").strip()
                if body:
                    log.info("[GROUP] %s: %s", username, body)
                    out = {"type": "chat", "from": username, "body": body, "ts": time.time()}
                    await broadcast(out)

            elif msg_type == "private" and username:
                target = data.get("to", "").strip()
                body = data.get("body", "").strip()
                if target and body:
                    target_ws = None
                    async with clients_lock:
                        for ws_conn, name in clients.items():
                            if name == target:
                                target_ws = ws_conn
                                break
                    if target_ws:
                        out = {"type": "private", "from": username, "to": target, "body": body, "ts": time.time()}
                        await target_ws.send(json.dumps(out))
                        await websocket.send(json.dumps(out))
                        log.info("[PRIVATE] %s -> %s: %s", username, target, body)
                    else:
                        await websocket.send(json.dumps({"type": "system", "body": f"User '{target}' is offline."}))

    except Exception as exc:
        log.warning("Connection event for %s (%s): %s", peer, username, exc)
    finally:
        async with clients_lock:
            clients.pop(websocket, None)
        if username:
            log.info("User disconnected: '%s'", username)
            await broadcast({"type": "system", "body": f"*** {username} has left the chat"})
            await send_userlist()

# ── HTTP Request Handler (Serves the Web Interface on GET /) ──────────────────
async def process_http_request(connection, request):
    # If the browser requests the home page or root URL, serve the HTML app
    if request.path in ("/", "/index.html"):
        if Response:
            return Response(
                200, "OK",
                [
                    ("Content-Type", "text/html; charset=utf-8"),
                    ("Server", "Veritas-TCP-Chat/1.0"),
                    ("Connection", "keep-alive")
                ],
                HTML_CONTENT.encode("utf-8")
            )
        else:
            return (
                200,
                [("Content-Type", "text/html; charset=utf-8")],
                HTML_CONTENT.encode("utf-8")
            )
    # Allow WebSocket upgrade to proceed on /ws
    return None

# ── Main Entrypoint ───────────────────────────────────────────────────────────
async def main(host="0.0.0.0", port=9999):
    log.info("=" * 65)
    log.info("Starting Veritas TCP Web Chat Server on http://%s:%d", host, port)
    log.info("Transport Layer: TCP (WebSockets RFC 6455 + HTTP/1.1)")
    log.info("=" * 65)

    server = await serve(
        chat_handler,
        host,
        port,
        process_request=process_http_request
    )
    await server.wait_closed()

if __name__ == "__main__":
    port = 9999
    if len(sys.argv) > 1:
        port = int(sys.argv[1])
    try:
        asyncio.run(main("0.0.0.0", port))
    except KeyboardInterrupt:
        log.info("Server stopped.")
