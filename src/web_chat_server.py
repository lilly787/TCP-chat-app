"""
web_chat_server.py — Multi-User TCP Web Chat Server
===============================================
Veritas University Abuja — Department of Computer Science
Data Communication and Networking (400 Level)

Architecture:
- TCP/WebSocket (Port 9999): Text chat, voice-note delivery, and call signalling.
- WebRTC: Browser-to-browser live audio when a compatible peer-to-peer route is available.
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

clients = {}  # socket -> username
clients_lock = threading.Lock()

HTML_APP = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Veritas University — TCP Chat</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
    body { background: radial-gradient(circle at top right, #1e3a5f, #0b1220 46%); color: #f8fafc; display: flex; height: 100vh; overflow: hidden; }

    /* Modals */
    .overlay { position: fixed; inset: 0; background: rgba(5, 12, 25, 0.88); backdrop-filter: blur(8px); display: flex; align-items: center; justify-content: center; z-index: 1000; }
    .card { background: linear-gradient(145deg, #1e293b, #111827); padding: 32px; border-radius: 20px; width: 90%; max-width: 440px; text-align: center; border: 1px solid #475569; box-shadow: 0 25px 50px -12px rgba(0,0,0,0.7); }
    .card h2 { color: #38bdf8; font-size: 24px; margin-bottom: 6px; }
    .card p { color: #94a3b8; font-size: 13px; margin-bottom: 24px; line-height: 1.5; }
    .card input { width: 100%; padding: 14px 16px; border-radius: 8px; border: 1px solid #475569; background: #0f172a; color: #fff; font-size: 16px; margin-bottom: 16px; outline: none; }
    .card input:focus { border-color: #38bdf8; }
    .btn { padding: 12px 20px; border-radius: 8px; font-weight: bold; cursor: pointer; border: none; transition: 0.15s; }
    .btn-primary { background: #0284c7; color: white; width: 100%; font-size: 16px; }
    .btn-primary:hover { background: #0369a1; }
    .btn-secondary { background: #475569; color: white; }
    .btn-danger { background: #dc2626; color: white; }

    /* Sidebar */
    #sidebar { width: 300px; background: rgba(15, 23, 42, 0.94); border-right: 1px solid #334155; display: flex; flex-direction: column; }
    .sidebar-header { padding: 20px 16px; border-bottom: 1px solid #334155; background: linear-gradient(145deg, #172554, #0f172a); }
    .sidebar-header h1 { font-size: 18px; letter-spacing: -0.02em; color: #7dd3fc; }
    .sidebar-header .sub { font-size: 11px; color: #94a3b8; margin-top: 2px; }
    .status-badge { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: #10b981; margin-top: 6px; }
    .status-dot { width: 8px; height: 8px; background: #10b981; border-radius: 50%; box-shadow: 0 0 8px #10b981; }

    .user-list { flex: 1; overflow-y: auto; padding: 14px; }
    .user-list h3 { font-size: 11px; text-transform: uppercase; color: #64748b; margin-bottom: 10px; letter-spacing: 0.05em; }
    .user-item { padding: 10px 12px; border-radius: 10px; margin-bottom: 8px; display: flex; align-items: center; justify-content: space-between; font-size: 14px; color: #e2e8f0; background: #172033; border: 1px solid #334155; }
    .user-info { display: flex; align-items: center; gap: 8px; }
    .call-btn { background: #059669; color: white; border: 0; border-radius: 7px; padding: 7px 10px; font-weight: 700; cursor: pointer; box-shadow: 0 2px 7px rgba(5,150,105,.25); }
    .call-btn:hover { background: #10b981; }

    /* Main Chat */
    #chat-main { flex: 1; min-width: 0; display: flex; flex-direction: column; background: rgba(11, 18, 32, 0.72); }
    .transport-banner { background: rgba(15, 23, 42, 0.86); padding: 14px 18px; border-bottom: 1px solid #334155; font-size: 12px; color: #cbd5e1; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }
    .badge { background: linear-gradient(90deg, #0284c7, #2563eb); color: white; padding: 5px 9px; border-radius: 999px; font-weight: 700; font-size: 11px; }
    /* Messages */
    #messages-area { flex: 1; overflow-y: auto; padding: 22px clamp(14px, 3vw, 38px); display: flex; flex-direction: column; gap: 12px; }
    .msg { max-width: min(75%, 620px); padding: 11px 14px; border-radius: 16px; font-size: 14px; line-height: 1.45; word-break: break-word; box-shadow: 0 5px 16px rgba(0,0,0,.12); }
    .msg-incoming { background: #1e293b; align-self: flex-start; border: 1px solid #334155; border-bottom-left-radius: 4px; }
    .msg-outgoing { background: linear-gradient(135deg, #0284c7, #2563eb); align-self: flex-end; color: white; border-bottom-right-radius: 4px; }
    .msg-system { align-self: center; background: rgba(51, 65, 85, 0.5); color: #94a3b8; font-size: 12px; padding: 4px 14px; border-radius: 20px; text-align: center; }
    .msg-private { background: #4c1d95; align-self: flex-start; border: 1px solid #6d28d9; }
    .msg-header { font-size: 11px; font-weight: bold; margin-bottom: 2px; color: #38bdf8; }
    .msg-time { font-size: 10px; color: #94a3b8; margin-top: 4px; text-align: right; }
    .msg-outgoing .msg-time { color: #bae6fd; }

    /* Input */
    #input-bar { padding: 14px 18px calc(14px + env(safe-area-inset-bottom)); background: rgba(15, 23, 42, 0.94); border-top: 1px solid #334155; display: flex; gap: 10px; }
    #msg-input { flex: 1; min-width: 0; padding: 12px 16px; border-radius: 11px; border: 1px solid #475569; background: #0b1220; color: white; font-size: 15px; outline: none; }
    #msg-input:focus { border-color: #38bdf8; }
    #send-btn { padding: 12px 20px; background: linear-gradient(135deg, #0284c7, #2563eb); color: white; border: none; border-radius: 11px; font-weight: 700; cursor: pointer; }
    #voice-btn { min-width: 48px; padding: 12px 12px; background: #334155; color: white; border: 0; border-radius: 11px; font-weight: bold; cursor: pointer; }
    #voice-btn.recording { background: #dc2626; }
    .voice-note { display: block; width: 260px; margin-top: 5px; }
    #call-bar { display: none; padding: 9px 18px; background: #064e3b; color: #d1fae5; font-size: 13px; justify-content: space-between; align-items: center; }

    @media (max-width: 680px) {
      body { display: flex; flex-direction: column; height: 100dvh; }
      #sidebar { width: 100%; flex: 0 0 auto; border-right: 0; border-bottom: 1px solid #334155; }
      .sidebar-header { padding: 11px 14px; display: grid; grid-template-columns: 1fr auto; column-gap: 12px; align-items: center; }
      .sidebar-header h1 { font-size: 15px; }
      .sidebar-header .sub { display: none; }
      .status-badge { grid-column: 2; grid-row: 1; margin: 0; }
      .user-list { padding: 9px 12px; overflow-x: auto; overflow-y: hidden; }
      .user-list h3 { margin: 0 0 7px; }
      #users-box { display: flex; gap: 8px; min-width: max-content; }
      .user-item { margin: 0; min-width: 162px; padding: 8px 9px; }
      #chat-main { min-height: 0; }
      .transport-banner { padding: 9px 14px; font-size: 11px; }
      #messages-area { padding: 15px 12px; }
      .msg { max-width: 88%; }
      #input-bar { padding: 10px 12px calc(10px + env(safe-area-inset-bottom)); gap: 7px; }
      #send-btn { padding: 12px 14px; }
    }
  </style>
</head>
<body>

  <!-- Login Modal -->
  <div id="login-overlay" class="overlay">
    <div class="card">
      <h2>Veritas TCP Chat</h2>
      <p>Data Communication & Networking (400L Practical)<br>Multi-user TCP text chat</p>
      <input type="text" id="name-input" placeholder="Enter your nickname..." autofocus maxlength="20">
      <button class="btn btn-primary" onclick="startSession()">Join Chat Room</button>
    </div>
  </div>

  <!-- Sidebar -->
  <div id="sidebar">
    <div class="sidebar-header">
      <h1>Veritas TCP Chat</h1>
      <div class="sub">400L Computer Science • AWS EC2</div>
      <div class="status-badge">
        <span class="status-dot"></span>
        <span id="socket-status">Connecting...</span>
      </div>
    </div>
    <div class="user-list">
      <h3>Active Users (<span id="count">0</span>)</h3>
      <div id="users-box"></div>
    </div>
  </div>

  <!-- Main Chat -->
  <div id="chat-main">
    <div class="transport-banner">
      <div>
        <span class="badge">CHAT: TCP (PORT 9999)</span>
      </div>
      <div id="tcp-state">TCP State: ESTABLISHED</div>
    </div>

    <div id="messages-area"></div>
    <div id="call-bar"><span id="call-status">Call active</span><button class="btn btn-danger" onclick="endCall()">End call</button></div>

    <form id="input-bar" onsubmit="postMessage(event)">
      <input type="text" id="msg-input" placeholder="Type a message..." autocomplete="off">
      <button type="button" id="voice-btn" onclick="toggleVoiceNote()" title="Record voice note">&#127908;</button>
      <button type="submit" id="send-btn">Send</button>
    </form>
  </div>

  <script>
    let ws = null;
    let username = "";
    let recorder = null;
    let recordChunks = [];
    let peerConnection = null;
    let localCallStream = null;
    let remoteCallAudio = null;
    let callPartner = null;
    let pendingOffer = null;
    let pendingIceCandidates = [];
    const rtcConfig = { iceServers: [{ urls: "stun:stun.l.google.com:19302" }] };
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
        ws.send(JSON.stringify({ type: "join", from: username }));
      };

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          handleMessage(msg);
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

    function handleMessage(msg) {
      if (msg.type === "chat") {
        printChat(msg.from, msg.body, msg.from === username, msg.ts);
      } else if (msg.type === "private") {
        printPrivate(msg.from, msg.to, msg.body, msg.from === username, msg.ts);
      } else if (msg.type === "system" || msg.type === "server" || msg.type === "join" || msg.type === "leave") {
        printSystem(msg.body);
      } else if (msg.type === "userlist") {
        renderUsers(msg.users);
      } else if (msg.type === "error") {
        alert("Error: " + msg.body);
      } else if (msg.type === "voice-note") {
        printVoiceNote(msg.from, msg.audio, msg.from === username, msg.ts);
      } else if (msg.type === "call-offer") {
        incomingCall(msg.from, msg.offer);
      } else if (msg.type === "call-answer") {
        acceptCallAnswer(msg.answer);
      } else if (msg.type === "ice-candidate") {
        addIceCandidate(msg.candidate);
      } else if (msg.type === "call-end") {
        closeCall(`${msg.from} ended the call.`);
      }
    }

    // ── Chat UI Functions ────────────────────────────────────────────────────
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

    function printVoiceNote(from, audio, isMe, ts) {
      const area = document.getElementById("messages-area");
      const div = document.createElement("div");
      div.className = `msg ${isMe ? 'msg-outgoing' : 'msg-incoming'}`;
      const timeStr = new Date((ts || Date.now() / 1000) * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      div.innerHTML = `${!isMe ? `<div class="msg-header">${escape(from)}</div>` : ''}<div>Voice note</div><audio class="voice-note" controls src="${audio}"></audio><div class="msg-time">${timeStr}</div>`;
      area.appendChild(div);
      area.scrollTop = area.scrollHeight;
    }

    async function toggleVoiceNote() {
      const button = document.getElementById("voice-btn");
      if (recorder && recorder.state === "recording") {
        recorder.stop();
        button.classList.remove("recording");
        button.textContent = "🎙";
        return;
      }
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        alert("Voice notes require HTTPS (or localhost) and microphone access.");
        return;
      }
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        recordChunks = [];
        recorder = new MediaRecorder(stream);
        recorder.ondataavailable = e => { if (e.data.size) recordChunks.push(e.data); };
        recorder.onstop = async () => {
          stream.getTracks().forEach(track => track.stop());
          const blob = new Blob(recordChunks, { type: recorder.mimeType || "audio/webm" });
          if (blob.size > 500000) { alert("Voice note is too large. Please record a shorter note (about 20 seconds or less)."); return; }
          const dataUrl = await new Promise(resolve => { const reader = new FileReader(); reader.onload = () => resolve(reader.result); reader.readAsDataURL(blob); });
          if (!ws || ws.readyState !== WebSocket.OPEN) { alert("Voice note was not sent because the chat connection is closed."); return; }
          button.disabled = true;
          button.textContent = "Sending...";
          ws.send(JSON.stringify({ type: "voice-note", audio: dataUrl }));
          button.disabled = false;
          button.textContent = "🎙";
        };
        recorder.start();
        button.classList.add("recording");
        button.textContent = "Stop";
      } catch (error) { alert("Microphone access was not available: " + error.message); }
    }

    async function startCall(callee) {
      if (!navigator.mediaDevices?.getUserMedia) { alert("Calls require HTTPS (or localhost) and microphone access."); return; }
      callPartner = callee;
      try {
        localCallStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        setupPeerConnection(callee);
        localCallStream.getTracks().forEach(track => peerConnection.addTrack(track, localCallStream));
        const offer = await peerConnection.createOffer();
        await peerConnection.setLocalDescription(offer);
        ws.send(JSON.stringify({ type: "call-offer", to: callee, offer }));
        showCallBar(`Calling ${callee}...`);
      } catch (error) { closeCall(); alert("Could not start call: " + error.message); }
    }

    function incomingCall(caller, offer) {
      if (callPartner) { ws.send(JSON.stringify({ type: "call-end", to: caller })); return; }
      if (confirm(`${caller} is calling you. Accept?`)) {
        callPartner = caller; pendingOffer = offer; answerCall();
      } else { ws.send(JSON.stringify({ type: "call-end", to: caller })); }
    }

    async function answerCall() {
      try {
        localCallStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        setupPeerConnection(callPartner);
        localCallStream.getTracks().forEach(track => peerConnection.addTrack(track, localCallStream));
        await peerConnection.setRemoteDescription(new RTCSessionDescription(pendingOffer));
        await flushIceCandidates();
        const answer = await peerConnection.createAnswer();
        await peerConnection.setLocalDescription(answer);
        ws.send(JSON.stringify({ type: "call-answer", to: callPartner, answer }));
        showCallBar(`Call with ${callPartner}`);
      } catch (error) { closeCall(); alert("Could not answer call: " + error.message); }
    }

    async function acceptCallAnswer(answer) { await peerConnection.setRemoteDescription(new RTCSessionDescription(answer)); await flushIceCandidates(); showCallBar(`Call with ${callPartner}`); }
    function setupPeerConnection(partner) {
      peerConnection = new RTCPeerConnection(rtcConfig);
      pendingIceCandidates = [];
      peerConnection.onicecandidate = event => { if (event.candidate) ws.send(JSON.stringify({ type: "ice-candidate", to: partner, candidate: event.candidate })); };
      peerConnection.ontrack = event => { remoteCallAudio = new Audio(); remoteCallAudio.autoplay = true; remoteCallAudio.srcObject = event.streams[0]; remoteCallAudio.play().catch(() => {}); };
      peerConnection.onconnectionstatechange = () => { if (["failed", "disconnected"].includes(peerConnection.connectionState)) closeCall("Call disconnected."); };
    }
    async function addIceCandidate(candidate) { if (!peerConnection || !candidate) return; if (!peerConnection.remoteDescription) { pendingIceCandidates.push(candidate); return; } try { await peerConnection.addIceCandidate(new RTCIceCandidate(candidate)); } catch (error) { console.warn(error); } }
    async function flushIceCandidates() { while (pendingIceCandidates.length) { const candidate = pendingIceCandidates.shift(); try { await peerConnection.addIceCandidate(new RTCIceCandidate(candidate)); } catch (error) { console.warn(error); } } }
    function endCall() { if (callPartner && ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: "call-end", to: callPartner })); closeCall(); }
    function closeCall(message) { if (peerConnection) { peerConnection.close(); peerConnection = null; } if (localCallStream) { localCallStream.getTracks().forEach(track => track.stop()); localCallStream = null; } if (remoteCallAudio) { remoteCallAudio.srcObject = null; remoteCallAudio = null; } callPartner = null; document.getElementById("call-bar").style.display = "none"; if (message) printSystem(message); }
    function showCallBar(message) { document.getElementById("call-status").textContent = message; document.getElementById("call-bar").style.display = "flex"; }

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
        item.className = "user-item";
        item.innerHTML = `
          <div class="user-info">
            <span class="status-dot"></span>
            <span style="${u === username ? 'color: #38bdf8; font-weight: bold;' : ''}">${escape(u)} ${u === username ? '(You)' : ''}</span>
          </div>
          ${u !== username ? `<button class="call-btn" onclick="startCall('${escape(u)}')">Call</button>` : ''}
        `;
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

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

def create_ws_accept(sec_key: str) -> str:
    raw = (sec_key.strip() + WS_GUID).encode("utf-8")
    return base64.b64encode(hashlib.sha1(raw).digest()).decode("utf-8")

def encode_ws_frame(text: str) -> bytes:
    payload = text.encode("utf-8")
    length = len(payload)
    if length <= 125:
        header = bytes([0x81, length])
    elif length <= 65535:
        header = struct.pack("!BBH", 0x81, 126, length)
    else:
        header = struct.pack("!BBQ", 0x81, 127, length)
    return header + payload

def recv_exact(conn: socket.socket, size: int) -> bytes | None:
    """Read exactly size bytes, even when TCP splits a WebSocket frame."""
    data = b""
    while len(data) < size:
        chunk = conn.recv(size - len(data))
        if not chunk:
            return None
        data += chunk
    return data


def decode_ws_frame(conn: socket.socket) -> str | None:
    try:
        head = recv_exact(conn, 2)
        if head is None: return None
        if (head[0] & 0x0F) == 0x08: return None
        is_masked = (head[1] & 0x80) != 0
        length = head[1] & 0x7F
        if length == 126:
            ext = recv_exact(conn, 2)
            if ext is None: return None
            length = struct.unpack("!H", ext)[0]
        elif length == 127:
            ext = recv_exact(conn, 8)
            if ext is None: return None
            length = struct.unpack("!Q", ext)[0]
        mask = recv_exact(conn, 4) if is_masked else b""
        if mask is None: return None
        payload = recv_exact(conn, length)
        if payload is None: return None
        if is_masked:
            payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        return payload.decode("utf-8", errors="replace")
    except (socket.error, ConnectionResetError):
        return None

def ws_send(conn: socket.socket, msg_dict: dict):
    try:
        conn.sendall(encode_ws_frame(json.dumps(msg_dict)))
    except OSError:
        pass

def ws_broadcast(msg_dict: dict, exclude: socket.socket | None = None):
    data = encode_ws_frame(json.dumps(msg_dict))
    with clients_lock:
        targets = list(clients.keys())
    for sock in targets:
        if sock is not exclude:
            try: sock.sendall(data)
            except OSError: pass

def ws_broadcast_userlist():
    with clients_lock: names = list(clients.values())
    ws_broadcast({"type": "userlist", "users": names})

def handle_connection(conn: socket.socket, addr: tuple):
    ip, port = addr
    username = None

    try:
        initial_bytes = conn.recv(4096)
        if not initial_bytes:
            conn.close()
            return
        
        req_text = initial_bytes.decode("utf-8", errors="replace")
        lines = req_text.split("\r\n")
        req_line = lines[0] if lines else ""

        # Serve Web Application
        if req_line.startswith("GET / ") or req_line.startswith("GET /index.html "):
            html_bytes = HTML_APP.encode("utf-8")
            response = (
                "HTTP/1.1 200 OK\r\n"
                "Content-Type: text/html; charset=utf-8\r\n"
                f"Content-Length: {len(html_bytes)}\r\n"
                "Connection: close\r\n\r\n"
            ).encode("utf-8") + html_bytes
            conn.sendall(response)
            conn.close()
            return

        if req_line.startswith("GET /favicon.ico "):
            conn.sendall(b"HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n")
            conn.close()
            return

        # Upgrade WebSocket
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
            conn.sendall((
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept_token}\r\n\r\n"
            ).encode("utf-8"))

            while True:
                frame_text = decode_ws_frame(conn)
                if frame_text is None:
                    break

                try:
                    data = json.loads(frame_text)
                except json.JSONDecodeError:
                    continue

                msg_type = data.get("type")

                # User Registration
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
                    ws_send(conn, {"type": "system", "body": f"Welcome {username}! You are connected to the TCP chat."})
                    ws_broadcast({"type": "system", "body": f"*** {username} has joined the chat"}, exclude=conn)
                    ws_broadcast_userlist()

                # Broadcast Text Message
                elif msg_type == "chat" and username:
                    body = data.get("body", "").strip()
                    if body:
                        out = {"type": "chat", "from": username, "body": body, "ts": time.time()}
                        ws_broadcast(out)

                elif msg_type == "voice-note" and username:
                    audio = data.get("audio", "")
                    if isinstance(audio, str) and audio.startswith("data:audio/") and len(audio) <= 700_000:
                        ws_broadcast({"type": "voice-note", "from": username, "audio": audio, "ts": time.time()})
                    else:
                        ws_send(conn, {"type": "error", "body": "Invalid or oversized voice note."})

                # Private Message
                elif msg_type == "private" and username:
                    target = data.get("to", "").strip()
                    body = data.get("body", "").strip()
                    if target and body:
                        target_sock = None
                        with clients_lock:
                            for s, name in clients.items():
                                if name == target:
                                    target_sock = s; break
                        if target_sock:
                            out = {"type": "private", "from": username, "to": target, "body": body, "ts": time.time()}
                            ws_send(target_sock, out)
                            ws_send(conn, out)

                elif msg_type in ("call-offer", "call-answer", "ice-candidate", "call-end") and username:
                    target = data.get("to", "").strip()
                    if target:
                        with clients_lock:
                            target_sock = next((sock for sock, name in clients.items() if name == target), None)
                        if target_sock:
                            outbound = {"type": msg_type, "from": username, "to": target}
                            for field in ("offer", "answer", "candidate"):
                                if field in data: outbound[field] = data[field]
                            ws_send(target_sock, outbound)

        else:
            conn.close()

    except (ConnectionResetError, socket.error):
        pass
    finally:
        with clients_lock: clients.pop(conn, None)
        conn.close()
        if username:
            log.info("User disconnected: '%s'", username)
            ws_broadcast({"type": "system", "body": f"*** {username} has left the chat"})
            ws_broadcast_userlist()

def run_server(host="0.0.0.0", port=9999):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((host, port))
    server.listen(25)

    log.info("=" * 65)
    log.info("Veritas TCP Chat Server LIVE on http://%s:%d", host, port)
    log.info("=" * 65)

    try:
        while True:
            conn, addr = server.accept()
            threading.Thread(target=handle_connection, args=(conn, addr), daemon=True).start()
    except KeyboardInterrupt:
        pass
    finally:
        server.close()

if __name__ == "__main__":
    p = 9999
    if len(sys.argv) > 1: p = int(sys.argv[1])
    run_server("0.0.0.0", p)
