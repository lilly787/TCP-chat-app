"""
latency_test.py — TCP Round-Trip Time & Throughput Measurement
===============================================================
Veritas University Abuja — Data Communication & Networking Assignment
Experiment 4: Flow control and performance

Sends a series of chat messages via the TCP chat server and measures:
- Round-trip time (RTT) per message (echo-based)
- Throughput (messages per second)
- Runs under two conditions: normal and simulated high load

NOTE: Run the chat server first (python server.py), then run this script
      as a special test client.

Usage
-----
    python latency_test.py [--host 127.0.0.1] [--port 9999] [--count 50]
"""

import argparse
import json
import socket
import sys
import time

sys.path.insert(0, "..")
sys.path.insert(0, ".")

try:
    import protocol as proto
except ImportError:
    sys.path.insert(0, "../src")
    import protocol as proto


def recv_until(sock: socket.socket, expected_type: str, timeout: float = 5.0) -> dict | None:
    """Read frames until one matching expected_type is received."""
    sock.settimeout(timeout)
    buffer = ""
    deadline = time.perf_counter() + timeout
    while time.perf_counter() < deadline:
        try:
            chunk = sock.recv(4096)
        except socket.timeout:
            break
        if not chunk:
            break
        buffer += chunk.decode("utf-8", errors="replace")
        messages, _, buffer = proto.decode_frames(buffer)
        for msg in messages:
            if msg.get("type") == expected_type:
                return msg
    return None


def run_test(host: str, port: int, count: int, label: str) -> dict:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((host, port))

    username = f"latency_tester"
    sock.sendall(proto.encode(proto.make_join(username)))

    # Wait for welcome
    if not recv_until(sock, "server"):
        print("[WARN] Did not receive welcome from server.")

    print(f"\n[{label}] Sending {count} messages and measuring RTT…")
    rtts = []
    start_all = time.perf_counter()

    for i in range(1, count + 1):
        body = f"PING_{i}_{time.time()}"
        msg = proto.make_chat(username, body)
        t0 = time.perf_counter()
        sock.sendall(proto.encode(msg))
        # Wait for the echo (server broadcasts back to us)
        reply = recv_until(sock, "chat", timeout=3.0)
        t1 = time.perf_counter()
        if reply:
            rtt_ms = (t1 - t0) * 1000
            rtts.append(rtt_ms)

    elapsed = time.perf_counter() - start_all

    sock.sendall(proto.encode(proto.make_message("leave", username, "")))
    sock.close()

    results = {
        "label": label,
        "sent": count,
        "received": len(rtts),
        "loss_pct": (count - len(rtts)) / count * 100,
        "avg_rtt_ms": sum(rtts) / len(rtts) if rtts else 0,
        "min_rtt_ms": min(rtts) if rtts else 0,
        "max_rtt_ms": max(rtts) if rtts else 0,
        "throughput_msg_s": len(rtts) / elapsed if elapsed > 0 else 0,
    }
    return results


def print_results(r: dict) -> None:
    print(f"\n{'='*50}")
    print(f"  Test: {r['label']}")
    print(f"{'='*50}")
    print(f"  Messages sent     : {r['sent']}")
    print(f"  Messages received : {r['received']}")
    print(f"  Loss              : {r['loss_pct']:.1f}%")
    print(f"  Avg RTT           : {r['avg_rtt_ms']:.2f} ms")
    print(f"  Min RTT           : {r['min_rtt_ms']:.2f} ms")
    print(f"  Max RTT           : {r['max_rtt_ms']:.2f} ms")
    print(f"  Throughput        : {r['throughput_msg_s']:.1f} msg/s")
    print(f"{'='*50}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TCP Latency & Throughput Test")
    parser.add_argument("--host",  default="127.0.0.1")
    parser.add_argument("--port",  type=int, default=9999)
    parser.add_argument("--count", type=int, default=50)
    args = parser.parse_args()

    print("TCP Chat — Latency & Throughput Measurement (Experiment 4)")
    print("Make sure the server is running before this test.")

    r1 = run_test(args.host, args.port, args.count, "Baseline (loopback)")
    print_results(r1)

    print("\nSleeping 2 seconds before condition 2…")
    time.sleep(2)

    # Condition 2: burst (no delay between messages)
    r2 = run_test(args.host, args.port, args.count, "Burst (high load)")
    print_results(r2)

    print("\nComparison:")
    print(f"  Baseline avg RTT : {r1['avg_rtt_ms']:.2f} ms")
    print(f"  Burst    avg RTT : {r2['avg_rtt_ms']:.2f} ms")
    print(f"  Baseline thrput  : {r1['throughput_msg_s']:.1f} msg/s")
    print(f"  Burst    thrput  : {r2['throughput_msg_s']:.1f} msg/s")
