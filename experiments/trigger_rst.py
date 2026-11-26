"""
trigger_rst.py — Experiment 3: Abrupt Termination (TCP RST)
===========================================================
Connects to the server, then immediately resets the connection
using SO_LINGER (l_onoff=1, l_linger=0).
This forces the operating system kernel to send a TCP RST packet
instead of a graceful FIN handshake.
"""

import socket
import struct
import time

HOST = "127.0.0.1"
PORT = 9999

print(f"Connecting to {HOST}:{PORT}...")
sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.connect((HOST, PORT))
print("Connected! Sending join...")
sock.sendall(b'{"type":"join","from":"abrupt_user","to":"all","body":"","ts":0}\n')
time.sleep(0.5)

print("Forcing abrupt TCP RST (Reset)...")
# SO_LINGER with linger time = 0 tells OS kernel to abort connection immediately with RST!
sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
sock.close()
print("Done! Check Wireshark for the [RST] packet.")
