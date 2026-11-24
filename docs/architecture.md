# Application Architecture Diagram

This document contains the labeled architecture diagrams for the TCP Multi-User Chat Application.

---

## 1. Application Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                        TCP Chat Application                          │
│                                                                      │
│   CLIENT A (alice)          SERVER                 CLIENT B (bob)   │
│   ┌─────────────┐      ┌─────────────────┐      ┌─────────────┐    │
│   │  client.py  │      │   server.py      │      │  client.py  │    │
│   │             │      │                  │      │             │    │
│   │ send_loop() │─────▶│ accept()         │◀─────│ send_loop() │    │
│   │ recv_loop() │◀─────│ handle_client()  │─────▶│ recv_loop() │    │
│   │             │      │ (thread / client)│      │             │    │
│   └──────┬──────┘      └────────┬─────────┘      └──────┬──────┘   │
│          │                      │                        │           │
│   ┌──────▼──────┐      ┌────────▼─────────┐      ┌──────▼──────┐   │
│   │ protocol.py │      │   protocol.py     │      │ protocol.py │   │
│   │  encode()   │      │  decode_frames()  │      │  encode()   │   │
│   │  decode_    │      │  validate_msg()   │      │  decode_    │   │
│   │  frames()   │      │  broadcast()      │      │  frames()   │   │
│   └─────────────┘      └───────────────────┘      └─────────────┘   │
│                                                                      │
│   CLIENT C (charlie)                                                 │
│   ┌─────────────┐                                                    │
│   │  client.py  │─────────────────────────────────────────────────▶ │
│   │             │◀──────────────────── server.py ────────────────── │
│   └─────────────┘                                                    │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 2. TCP Connection & Message Flow

```
CLIENT                              SERVER
  │                                   │
  │──── SYN ────────────────────────▶ │   Step 1: Client initiates
  │◀─── SYN-ACK ──────────────────── │   Step 2: Server acknowledges
  │──── ACK ────────────────────────▶ │   Step 3: Connection established
  │                                   │
  │──── JOIN {"from":"alice",...}\n ▶ │   Step 4: Username registration
  │◀─── server {"Welcome, alice"} ── │   Step 5: Server confirms
  │◀─── userlist {"body":"alice"} ── │   Step 6: Online user list sent
  │                                   │
  │──── chat {"body":"Hello!"}\n ───▶ │   Step 7: Alice sends message
  │◀─── chat {"from":"alice",...} ── │   Step 8: Echoed back to alice
  │                            │      │           Broadcast to bob, charlie
  │                            └────▶ BOB, CHARLIE receive message
  │                                   │
  │──── FIN ────────────────────────▶ │   Step 9: Alice disconnects
  │◀─── FIN-ACK ──────────────────── │   Step 10: Server acknowledges
  │◀─── ACK ────────────────────────  │   Step 11: Connection closed
  │                                   │
```

---

## 3. Message Framing Diagram (TCP Byte Stream Problem)

```
PROBLEM: TCP delivers a byte stream — no message boundaries

  TCP Stream (raw bytes arriving):
  ┌────────────────────────────────────────────────────────────────┐
  │ {"type":"chat","from":"alice"... │ ,"body":"Hello!"}\n{"type" │
  │◀─────── recv() call 1 ─────────▶│◀──── recv() call 2 ───────▶│
  └────────────────────────────────────────────────────────────────┘
         ↑ Message split across two reads!

SOLUTION: Newline-delimited JSON framing in decode_frames()

  Buffer accumulates bytes:
  ┌────────────────────────────────────────────────────────────────┐
  │ {"type":"chat","from":"alice","body":"Hello!"}\n               │
  └────────────────────────────────────────────────────────────────┘
  Split on '\n' → extract complete message → parse JSON → deliver
```

---

## 4. Protocol.py Message Schema

```json
{
    "type":  "chat | private | join | leave | server | error | userlist",
    "from":  "alice",
    "to":    "all | bob",
    "body":  "Hello everyone!",
    "ts":    1700000000.123
}
```

| Type | Sent By | Received By | Meaning |
|------|---------|-------------|---------|
| `join` | Client | Server | Register username |
| `chat` | Client/Server | All clients | Broadcast message |
| `private` | Client/Server | Sender + Target | Private message |
| `leave` | Client | Server | Graceful disconnect |
| `userlist` | Server | Requesting client | Online user list |
| `server` | Server | Client | Info/welcome messages |
| `error` | Server | Client | Error notification |
