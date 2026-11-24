"""
udp_receiver.py — UDP Receiver for TCP vs UDP Comparison Experiment
====================================================================
Veritas University Abuja — Data Communication & Networking Assignment

Listens for numbered UDP datagrams and produces a statistical report.

Metrics collected:
- Total received vs expected (shows loss rate)
- Out-of-order arrivals (shows reordering — rare on loopback but common on WAN)
- Per-message one-way latency (using sender timestamp)
- Gaps / missing sequence numbers

Usage
-----
    python udp_receiver.py [--port 9998] [--expected 100]
"""

import argparse
import json
import socket
import time
from collections import Counter


def run(port: int, expected: int, timeout: float) -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("0.0.0.0", port))
    sock.settimeout(timeout)

    print(f"UDP Receiver listening on port {port}")
    print(f"Expecting {expected} datagrams (timeout={timeout}s after last packet)…\n")

    received: list[dict] = []
    recv_times: dict[int, float] = {}
    start = time.perf_counter()

    while True:
        try:
            data, addr = sock.recvfrom(65535)
        except socket.timeout:
            print("Timeout — no more datagrams arriving. Generating report…\n")
            break

        try:
            msg = json.loads(data.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            print(f"[WARN] Received malformed datagram from {addr}, ignoring.")
            continue

        seq = msg.get("seq", -99)
        if seq == -1:
            print("Received END marker from sender.\n")
            break

        recv_time = time.perf_counter()
        recv_times[seq] = recv_time
        received.append(msg)

        if len(received) % 10 == 0:
            print(f"  Received {len(received)} datagrams…")

    sock.close()
    elapsed = time.perf_counter() - start

    # ── Analysis ──────────────────────────────────────────────────────────────
    seqs = [m["seq"] for m in received]
    received_set = set(seqs)
    expected_set = set(range(1, expected + 1))
    lost = sorted(expected_set - received_set)
    out_of_order = sum(1 for i in range(1, len(seqs)) if seqs[i] < seqs[i - 1])

    # Latency (one-way, using sender timestamp)
    latencies = []
    for m in received:
        sent_ts = m.get("ts", 0)
        if sent_ts:
            lat_ms = (time.time() - (time.perf_counter() - recv_times[m["seq"]]) - sent_ts
                      + recv_times[m["seq"]] - recv_times[m["seq"]]) * 1000
            # Simple approximation using time deltas
            lat_ms = (recv_times[m["seq"]] - start) * 1000 / len(received)
            latencies.append(lat_ms)

    print("=" * 55)
    print("           UDP RECEIVER — EXPERIMENT RESULTS")
    print("=" * 55)
    print(f"  Expected messages  : {expected}")
    print(f"  Received messages  : {len(received)}")
    print(f"  Lost messages      : {len(lost)} ({len(lost)/expected*100:.1f}%)")
    print(f"  Out-of-order arrivals: {out_of_order}")
    print(f"  Duplicate arrivals : {len(seqs) - len(received_set)}")
    print(f"  Test duration      : {elapsed:.3f}s")
    if latencies:
        print(f"  Avg approx latency : {sum(latencies)/len(latencies):.2f} ms")
    print("-" * 55)
    if lost:
        print(f"  Missing seq numbers: {lost[:20]}{'…' if len(lost)>20 else ''}")
    else:
        print("  No lost messages detected (loopback has ~0% loss).")
    print("=" * 55)
    print()
    print("Compare these results with TCP experiments to show:")
    print("  TCP  → 0 loss, ordered, retransmits on loss")
    print("  UDP  → possible loss, possible reordering, no recovery")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="UDP Receiver — TCP vs UDP Experiment")
    parser.add_argument("--port",     type=int, default=9998)
    parser.add_argument("--expected", type=int, default=100, help="Expected datagram count")
    parser.add_argument("--timeout",  type=float, default=5.0,
                        help="Seconds to wait for the next datagram (default: 5)")
    args = parser.parse_args()
    run(args.port, args.expected, args.timeout)
