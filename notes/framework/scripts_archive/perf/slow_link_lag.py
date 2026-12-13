"""How late the spectrogram's rows reach a page on a slow link: a WebSocket client of a running gateway that asks for
the main page's views (scope, spectrum, spectrogram) and reads at a fixed byte rate, so that the gateway sees a slow
page, and that compares each spectrogram message's arrival with its newest row's capture time.

The rows' capture time is time0 + (rows - 1) row_interval (interfaces.md, Section 8); the client's clock and the
capture's differ by an offset, so the lag is the arrival time minus the capture time, less the smallest of that
difference over the first seconds read at full speed. The client's socket has a 64 kB receive buffer, so that the
kernel holds little of what the gateway sends on top of the gateway's own queue; the gateway's send buffer still holds
some (the lag measured includes it). Prints the lag every few seconds, the rows received and the gateway's queue
reports. No browser is used and nothing is played.

    python slow_link_lag.py PORT KBPS [SECONDS]"""
import base64
import json
import os
import socket
import struct
import sys
import time

PORT, KBPS = int(sys.argv[1]), float(sys.argv[2])
SECONDS = float(sys.argv[3]) if len(sys.argv) > 3 else 60.0
FULL_SPEED_S = 4.0  # read at full speed first, for the offset between the two clocks


def connect():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
    s.connect(("127.0.0.1", PORT))
    key = base64.b64encode(os.urandom(16)).decode()
    s.sendall((f"GET /ws HTTP/1.1\r\nHost: 127.0.0.1:{PORT}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
    head = b""
    while b"\r\n\r\n" not in head:
        head += s.recv(1)
    if b" 101 " not in head.split(b"\r\n")[0]:
        raise SystemExit(f"no WebSocket: {head[:80]!r}")
    return s


def send_text(s, text):
    data = text.encode()
    mask = os.urandom(4)
    n = len(data)
    hdr = bytes([0x81]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack(">H", n))
    s.sendall(hdr + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))


def recv_exact(s, n):
    buf = bytearray()
    while len(buf) < n:
        chunk = s.recv(min(65536, n - len(buf)))
        if not chunk:
            raise ConnectionError("closed")
        buf += chunk
    return bytes(buf)


def recv_message(s):
    """One whole message (fragments joined): (opcode, payload)."""
    op0, parts = None, []
    while True:
        b0, b1 = recv_exact(s, 2)
        op, n = b0 & 0x0F, b1 & 0x7F
        if n == 126:
            n = struct.unpack(">H", recv_exact(s, 2))[0]
        elif n == 127:
            n = struct.unpack(">Q", recv_exact(s, 8))[0]
        payload = recv_exact(s, n)
        if op == 9:  # ping: answer, keep reading
            continue
        if op != 0:
            op0 = op
        parts.append(payload)
        if b0 & 0x80:
            return op0, b"".join(parts)


s = connect()
send_text(s, json.dumps({"type": "views", "scope": True, "spectrum": True, "spectrogram": True}))
t_start = time.monotonic()
offset = None
lags, report_at, reports, rows_total, bytes_total = [], t_start + FULL_SPEED_S + 5, [], 0, 0
print(f"reading at full speed for {FULL_SPEED_S:g} s, then at {KBPS:g} kbit/s for {SECONDS:g} s")
while time.monotonic() - t_start < FULL_SPEED_S + SECONDS:
    op, data = recv_message(s)
    now = time.monotonic()
    bytes_total += len(data)
    if op == 1 and data.startswith(b'{"type":"queue"'):
        reports.append(json.loads(data))
    if op == 2 and len(data) >= 56 and struct.unpack_from("<I", data, 0)[0] == 3:
        rows = struct.unpack_from("<I", data, 32)[0]
        interval, time0 = struct.unpack_from("<dd", data, 40)
        newest = time0 + (rows - 1) * interval
        rows_total += rows
        d = now - newest
        if now - t_start < FULL_SPEED_S:
            offset = d if offset is None else min(offset, d)
        elif offset is not None:
            lags.append((now - t_start - FULL_SPEED_S, d - offset))
    if now - t_start >= FULL_SPEED_S:
        time.sleep(len(data) * 8 / (KBPS * 1000))  # the slow link: this message's bytes at the rate
    if now >= report_at and lags:
        recent = [l for t, l in lags if t >= lags[-1][0] - 5]
        print(f"  t = {lags[-1][0]:5.1f} s: rows' lag {min(recent):6.2f} to {max(recent):6.2f} s; rows so far "
              f"{rows_total}; queue reports {len(reports)}"
              + (f", last: waiting {reports[-1]['waiting_bytes']} B, dropped {reports[-1]['dropped']}" if reports else ""),
              flush=True)
        report_at = now + 5
s.close()
if lags:
    tail = [l for t, l in lags if t >= SECONDS - 10]
    print(f"last 10 s: lag {min(tail):.2f} to {max(tail):.2f} s (median {sorted(tail)[len(tail) // 2]:.2f}); "
          f"received {bytes_total / 1e6:.2f} MB; queue reports {len(reports)}; rows dropped in them "
          f"{sum(r.get('kinds', {}).get('spectrogram', {}).get('messages', 0) for r in reports)} messages")
