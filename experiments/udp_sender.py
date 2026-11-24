"""
udp_sender.py — UDP Sender for TCP vs UDP Comparison Experiment
================================================================
Veritas University Abuja — Data Communication & Networking Assignment

Sends N numbered UDP datagrams to the receiver and reports statistics.

Key differences from TCP demonstrated here:
- No connection establishment (no three-way handshake).
- No delivery guarantee — datagrams may be lost silently.
- No ordering guarantee — datagrams may arrive out of order.
- No retransmission — lost datagrams stay lost.
- Lower overhead (8-byte UDP header vs 20-byte TCP header).

Usage
-----
    # Terminal 1 — start receiver first:
    python udp_receiver.py [--port 9998]

    # Terminal 2 — run sender:
    python udp_sender.py [--host 127.0.0.1] [--port 9998] [--count 100] [--delay 0.01]

Arguments
---------
    --host    Receiver IP (default: 127.0.0.1)
    --port    Receiver port (default: 9998)
    --count   Number of datagrams to send (default: 100)
    --delay   Seconds between datagrams (default: 0.01 = 10 ms)
    --size    Payload size in bytes (default: 64)
"""

import argparse
import json
import socket
import time


def run(host: str, port: int, count: int, delay: float, size: int) -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)   # UDP socket

    print(f"UDP Sender → {host}:{port}")
    print(f"Sending {count} datagrams (delay={delay}s, payload~{size}B each)…\n")

    send_times: dict[int, float] = {}
    start = time.perf_counter()

    for seq in range(1, count + 1):
        payload = {
            "seq": seq,
            "ts": round(time.time(), 6),
            "data": "X" * max(0, size - 50),   # pad to approximate size
        }
        data = json.dumps(payload).encode("utf-8")
        sock.sendto(data, (host, port))
        send_times[seq] = time.perf_counter()

        if seq % 10 == 0:
            print(f"  Sent {seq}/{count}")
        time.sleep(delay)

    # Send a special END marker so receiver knows the test is done
    end_marker = json.dumps({"seq": -1, "ts": round(time.time(), 6), "data": "END"}).encode()
    sock.sendto(end_marker, (host, port))

    elapsed = time.perf_counter() - start
    print(f"\n✓ Sent {count} datagrams in {elapsed:.3f}s")
    print(f"  Throughput: {count / elapsed:.1f} msg/s")
    print(f"  Avg inter-message delay: {elapsed / count * 1000:.2f} ms")
    print("\nNote: UDP has NO delivery guarantee. Check the receiver for actual receipt count.")
    sock.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="UDP Sender — TCP vs UDP Experiment")
    parser.add_argument("--host",  default="127.0.0.1")
    parser.add_argument("--port",  type=int, default=9998)
    parser.add_argument("--count", type=int, default=100,  help="Number of datagrams")
    parser.add_argument("--delay", type=float, default=0.01, help="Delay between sends (s)")
    parser.add_argument("--size",  type=int, default=64, help="Approximate payload size (bytes)")
    args = parser.parse_args()
    run(args.host, args.port, args.count, args.delay, args.size)
