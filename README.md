# TCP Multi-User Chat Application
**Veritas University Abuja — Data Communication & Networking Assignment**  
**Level:** 400 Level | **Topic:** TCP/IP Transport Layer

---

## Project Structure

```
TCP_Chat_Project/
├── src/
│   ├── protocol.py        # Shared message framing & validation
│   ├── server.py          # Multi-client TCP chat server
│   └── client.py          # Interactive TCP chat client
├── experiments/
│   ├── udp_sender.py      # UDP sender (TCP vs UDP comparison)
│   ├── udp_receiver.py    # UDP receiver (TCP vs UDP comparison)
│   └── latency_test.py    # RTT & throughput measurement (Experiment 4)
├── captures/              # Wireshark .pcap/.pcapng files go here
├── docs/                  # Report, diagrams, screenshots go here
└── README.md
```

---

## Requirements

- **Python 3.10+** (uses `str | None` union syntax)
- No external packages required — only the Python standard library

Verify your Python version:
```bash
python --version
```

---

## Quick Start

### 1. Start the Server

```bash
cd TCP_Chat_Project/src
python server.py
```

Default: listens on `0.0.0.0:9999`. Override with flags:
```bash
python server.py --host 0.0.0.0 --port 9999
```

Server logs are written to both stdout and `server.log`.

---

### 2. Connect Clients (open separate terminals)

```bash
cd TCP_Chat_Project/src
python client.py
```

Or specify host/port and username directly:
```bash
python client.py --host 127.0.0.1 --port 9999 --username alice
python client.py --host 127.0.0.1 --port 9999 --username bob
python client.py --host 127.0.0.1 --port 9999 --username charlie
```

---

### 3. Chat Commands

| Command | Description |
|---------|-------------|
| `Hello everyone!` | Send a group message (broadcast) |
| `/msg bob Hi there!` | Send a private message to bob |
| `/users` | List all online users |
| `/quit` | Disconnect gracefully |

---

## Message Protocol (Newline-Delimited JSON)

Each message is a single JSON object on one line, terminated by `\n`.

```json
{"type": "chat", "from": "alice", "to": "all", "body": "Hello!", "ts": 1700000000.123}
```

### Message Types

| Type | Direction | Description |
|------|-----------|-------------|
| `join` | Client → Server | Register username |
| `chat` | Both | Broadcast message |
| `private` | Both | Private message |
| `leave` | Client → Server | Graceful disconnect |
| `userlist` | Server → Client | List of online users |
| `server` | Server → Client | Server notifications |
| `error` | Server → Client | Error notifications |

### Why Framing?
TCP delivers an ordered **byte stream** — there are no built-in message boundaries. Without framing, the receiver cannot tell where one message ends and the next begins. The `\n` delimiter solves this: the receiver buffers bytes until `\n` appears, then parses the complete JSON object. This correctly handles:
- Messages **split** across multiple `recv()` calls
- Multiple messages arriving in a **single** `recv()` call

---

## Running the Experiments

### Experiment 1 — TCP Handshake (Wireshark)
1. Open Wireshark, select your loopback interface (`Loopback: lo` or `127.0.0.1`)
2. Start capture with filter: `tcp.port == 9999`
3. Start the server, then connect a client
4. Look for: **SYN → SYN-ACK → ACK** (the three-way handshake)
5. Save capture to `captures/exp1_handshake.pcapng`

### Experiment 2 — Packet Loss & Retransmission
Requires Linux with `tc netem` (run in WSL or a Linux VM):
```bash
# Add 10% packet loss on loopback
sudo tc qdisc add dev lo root netem loss 10%
# Run your chat session, then remove the rule:
sudo tc qdisc del dev lo root
```
Wireshark filter: `tcp.analysis.retransmission`  
Save to: `captures/exp2_retransmission.pcapng`

### Experiment 3 — Connection Termination
- **Graceful:** type `/quit` → Wireshark shows FIN → FIN-ACK → ACK
- **Abrupt:** kill the client process (Ctrl+C or Task Manager) → Wireshark shows RST  
Save to: `captures/exp3_termination.pcapng`

### Experiment 4 — Flow Control & Performance
```bash
cd TCP_Chat_Project/experiments
python latency_test.py --host 127.0.0.1 --port 9999 --count 50
```
Run while server is running. Records RTT and throughput under two conditions.  
Save Wireshark capture to: `captures/exp4_flow_control.pcapng`

---

## UDP Comparison Experiment

Run in two separate terminals:

**Terminal 1 — Receiver (start first):**
```bash
cd TCP_Chat_Project/experiments
python udp_receiver.py --port 9998 --expected 100
```

**Terminal 2 — Sender:**
```bash
cd TCP_Chat_Project/experiments
python udp_sender.py --host 127.0.0.1 --port 9998 --count 100 --delay 0.01
```

Repeat with simulated loss (Linux/WSL):
```bash
sudo tc qdisc add dev lo root netem loss 10%
# Run sender again, compare results
sudo tc qdisc del dev lo root
```

---

## Cloud Deployment (AWS Free Tier)

### Option A — AWS EC2 (Recommended)

1. **Launch EC2 instance:** Ubuntu 22.04, `t2.micro` (free tier)
2. **Security Group rules:**
   - Inbound TCP port `9999` — Source: `0.0.0.0/0` (or your IP only)
   - Inbound TCP port `22` — SSH (your IP only)
3. **Upload files via SCP:**
   ```bash
   scp -r TCP_Chat_Project/src ubuntu@<EC2-PUBLIC-IP>:~/chat/
   ```
4. **SSH into instance and run server:**
   ```bash
   ssh ubuntu@<EC2-PUBLIC-IP>
   cd ~/chat
   python3 server.py --host 0.0.0.0 --port 9999
   ```
5. **Connect from your local machine:**
   ```bash
   python client.py --host <EC2-PUBLIC-IP> --port 9999 --username alice
   ```

### Environment Variables (no hardcoded credentials)
```bash
export CHAT_HOST=0.0.0.0
export CHAT_PORT=9999
python3 server.py --host $CHAT_HOST --port $CHAT_PORT
```

---

## Testing Checklist

- [ ] Three simultaneous clients connected
- [ ] Broadcast messages visible to all clients
- [ ] Private `/msg` messages delivered only to target
- [ ] `/users` returns correct online list
- [ ] Client disconnect (graceful) notifies others
- [ ] Client crash (abrupt) detected and cleaned up
- [ ] Server stays running after client disconnects
- [ ] Malformed JSON input does not crash the server
- [ ] Username validation rejects invalid names
- [ ] Duplicate username rejected with error message
- [ ] New client joining while others are connected works
- [ ] Cloud deployment: two users exchange messages

---

## Transport-Layer Concepts Demonstrated

| Concept | Where in code |
|---------|---------------|
| TCP socket creation | `server.py` → `socket.SOCK_STREAM` |
| Three-way handshake | Triggered by `server_sock.accept()` |
| Reliable delivery | Kernel TCP stack (not application code) |
| Ordered byte stream | `recv()` returns bytes in send order |
| Message framing | `protocol.py` → `decode_frames()` |
| Concurrent clients | `threading.Thread` per client |
| Graceful close (FIN) | `sock.shutdown(SHUT_RDWR)` in client |
| Abrupt close (RST) | `ConnectionResetError` caught in server |
| SO_REUSEADDR | Avoids TIME_WAIT bind failure on restart |
| UDP connectionless | `socket.SOCK_DGRAM` in experiment scripts |
