"""Runs frontend/examples/rest_persist_example.py against a stand-in for the gateway's three REST routes (interfaces.md,
Sections 24.5 and 39), with no engine and nothing played, and checks its decoding of a persistence picture.

The stand-in answers the state (two input channels, the scope's settings), two scope traces (a 1 kHz tone of peak
0.0316 FS, then of 0.05 FS, so that the example's level range, 1.25 times the larger rounded up, is 0.1 FS, which a
range from the first trace alone, 0.05 FS, would not be), and under
persist first a picture of other settings (another seq), then the picture of the example's own settings: two channels
of a sine band, coded as the gateway codes it (gateway/src/zero_runs.cpp's tokens, with gaps of up to two zeros kept
in a literal, then deflated at level 1), with flag bits 16 to 19 set. Checks:

- decode_picture gives back the pictures byte for byte and the fields, with every combination of the four flag bits
  (the bytes after the header at 64, 88 or 96, coded or not, deflated or not), and refuses a damaged coding;
- the example's persist message (on, the size, the range from the trace, the length, its own seq), its printed line
  (32 traces held, the share of pixels lit) and its PNG and PDF;
- that it ends with the tone off, the persistence off and no views, in that order, also when no picture of its
  settings comes (exit 1 with the reason);
- --range given: no scope trace read, the range as given;
- --read-only (framework_plan.md, Section 50.13, the user's first way): the settings and each channel's range taken
  from the state's persist record (GET /api/v1/state?field=persist), no tone and no persistence message sent, the
  pictures read only while their seq is the record's, the record read again when a picture of other settings comes
  (settings changed during the read: the newer picture drawn with the newer ranges), each channel over its own range,
  and at its end only the views given up; with the persistence off, exit 1 with the reason.

Prints ok or FAIL per check.

    python standin_check.py <repository root> <output folder>"""
import importlib.util
import json
import math
import struct
import subprocess
import sys
import threading
import time
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

ROOT, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
FAILED = []
EXAMPLE = ROOT / "frontend" / "examples" / "rest_persist_example.py"


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + str(detail) if detail else ''}")


# ---- the gateway's coding, in Python --------------------------------------------------------------------------------

def varint(v):
    out = bytearray()
    while v >= 0x80:
        out.append((v & 0x7F) | 0x80)
        v >>= 7
    out.append(v)
    return bytes(out)


def zero_runs(b):
    """gateway/src/zero_runs.cpp, zero_runs_append: tokens (zeros, literal) and the literal; a gap of up to two zeros
    stays in the literal."""
    n, i, out = len(b), 0, bytearray()

    def skip(j):
        while j < n and b[j] == 0:
            j += 1
        return j

    while i < n:
        lit = skip(i)
        end = lit
        while end < n:
            if b[end] != 0:
                end += 1
                continue
            nxt = skip(end)
            if nxt == n or nxt - end > 2:
                break
            end = nxt
        out += varint(lit - i) + varint(end - lit) + bytes(b[lit:end])
        i = end
    return bytes(out)


W, H, C = 800, 400, 2
X0, DX = -0.001, 0.01 / W


def pictures():
    """Two channels' pictures as the engine makes them, 255 sqrt(share): a sine band of 1 kHz, amplitude 0.0316 FS
    in a range of +-0.1 FS, four rows thick, brighter at its middle; channel 2 at half the amplitude. Some pixels lie
    two apart along a row, to exercise the gaps kept in a literal."""
    p = np.zeros((C, H, W), dtype=np.uint8)
    t = X0 + DX * (np.arange(W) + 0.5)
    for ch, amp in enumerate((0.0316, 0.0158)):
        row = np.round((0.1 - amp * np.sin(2 * math.pi * 1000 * t)) / 0.2 * H).astype(int)
        for k, share in ((-2, 0.05), (-1, 0.4), (0, 1.0), (1, 0.4), (2, 0.05)):
            r = np.clip(row + k, 0, H - 1)
            p[ch, r, np.arange(W)] = np.maximum(p[ch, r, np.arange(W)], np.round(255 * math.sqrt(share)))
    p[0, 10, 100:160:3] = 77  # literal gaps of two zeros
    return p


PICS = pictures()


def picture_frame(seq, flags=(1 << 16) | (1 << 17) | (1 << 18) | (1 << 19), fade=1.0, held=32.0, counted=120.0):
    head = struct.pack("<IIIIdd", 7, C, W * H, flags, X0, DX)
    head += struct.pack("<IIII", W, H, 3, 1)
    head += struct.pack("<dd", counted, seq)
    if flags & (1 << 17):
        rows = np.nonzero(PICS.max(axis=(0, 2)))[0]
        head += struct.pack("<ddII", fade, 0.0, int(rows[0]), int(rows[-1]) + 1)
    if flags & (1 << 19):
        head += struct.pack("<d", held)
    body = PICS.tobytes()
    if flags & (1 << 16):
        body = zero_runs(body)
    if flags & (1 << 18):
        body = zlib.compress(body, 1)
    return head + body


def scope_frame(amp):
    pts = 480
    t = -0.001 + np.arange(pts) / 48000
    v = np.vstack([amp * np.sin(2 * math.pi * 1000 * t), amp / 2 * np.sin(2 * math.pi * 1000 * t)])
    return struct.pack("<IIIIdd", 1, 2, pts, 0, -0.001, 1 / 48000) + v.astype("<f4").tobytes()


# ---- decode_picture alone ---------------------------------------------------------------------------------------------

spec = importlib.util.spec_from_file_location("rest_persist_example", EXAMPLE)
ex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ex)

print("decode_picture")
for flags in range(16):
    bits = sum(1 << (16 + k) for k in range(4) if flags & (1 << k))
    p = ex.decode_picture(picture_frame(12345.0, bits))
    ok = (np.array_equal(p["pictures"], PICS) and (p["width"], p["height"], p["channels"]) == (W, H, C)
          and p["seq"] == 12345.0 and p["counted"] == 120.0 and math.isclose(p["x0"], X0)
          and p["held"] == (32.0 if bits & (1 << 19) else None))
    check(f"flag bits {bits >> 16:04b} (19 to 16): the pictures byte for byte and the fields", ok)
coded = zero_runs(PICS.tobytes())
check("the coding is shorter than the bytes", len(coded) < PICS.size, f"{len(coded)} of {PICS.size} bytes")
try:
    ex.zero_runs_decode(coded[:-5], PICS.size)
    check("a coding cut short is refused", False)
except ValueError as e:
    check("a coding cut short is refused", True, e)
try:
    ex.zero_runs_decode(varint(PICS.size) + varint(1) + b"\x01", PICS.size)
    check("a coding that runs past the picture is refused", False)
except ValueError as e:
    check("a coding that runs past the picture is refused", True, e)


# ---- the stand-in -----------------------------------------------------------------------------------------------------

class StandIn(BaseHTTPRequestHandler):
    posts = []
    scope_reads = 0
    seq = None        # the example's persist seq, from its message
    own = True        # whether the stand-in ever sends a picture of the example's settings
    read = None       # --read-only runs: the state's persist record, and the record that replaces it with the second
    read_next = None  # picture (settings changed during the read), or None
    record_reads = 0

    def log_message(self, *a):
        pass

    def answer(self, code, body, seq=None, binary=False):
        data = body if binary else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/octet-stream" if binary else "application/json")
        self.send_header("Content-Length", str(len(data)))
        if seq is not None:
            self.send_header("Message-Sequence", str(seq))
        self.end_headers()
        self.wfile.write(data)

    def query(self, key, default):
        q = self.path.split("?", 1)[1] if "?" in self.path else ""
        for part in q.split("&"):
            if part.startswith(key + "="):
                return float(part[len(key) + 1:])
        return default

    def do_GET(self):
        if self.path.startswith("/api/v1/state?field=persist"):
            StandIn.record_reads += 1
            self.answer(200, StandIn.read)
        elif self.path.startswith("/api/v1/state"):
            self.answer(200, {"type": "state", "input": {"rate": 48000, "channels": 2},
                              "scope": {"span": 0.01, "mode": "auto", "run_state": "running"}, "persist": StandIn.read})
        elif self.path.startswith("/api/v1/traces/persist") and StandIn.read is not None:
            after, wait = self.query("after", 0), self.query("wait", 0)
            if after < 1:  # the newest picture of the record's settings
                self.answer(200, picture_frame(StandIn.read["seq"]), 1, binary=True)
            elif after < 2 and StandIn.read_next is not None:  # new settings: their picture, and the record follows
                StandIn.read = StandIn.read_next
                self.answer(200, picture_frame(StandIn.read["seq"], held=8.0, counted=8.0), 2, binary=True)
            else:
                time.sleep(min(wait, 1.0))
                self.send_response(204)
                self.send_header("Message-Sequence", str(int(after)))
                self.end_headers()
        elif self.path.startswith("/api/v1/traces/scope"):
            StandIn.scope_reads += 1
            after, wait = self.query("after", 0), self.query("wait", 0)
            if after < 5:  # the sequences say 4: the first trace after it, then a larger one
                self.answer(200, scope_frame(0.0316), 5, binary=True)
            elif after < 6:
                self.answer(200, scope_frame(0.05), 6, binary=True)
            else:
                time.sleep(min(wait, 1.0))
                self.send_response(204)
                self.send_header("Message-Sequence", str(int(after)))
                self.end_headers()
        elif self.path.startswith("/api/v1/traces/persist"):
            after, wait = self.query("after", 0), self.query("wait", 0)
            if after < 1:  # a picture of other settings first
                self.answer(200, picture_frame(7.0), 1, binary=True)
            elif after < 2 and StandIn.own:
                self.answer(200, picture_frame(StandIn.seq), 2, binary=True)
            else:
                time.sleep(min(wait, 1.0))
                self.send_response(204)
                self.send_header("Message-Sequence", str(int(after)))
                self.end_headers()
        else:
            self.answer(404, {"error": "no such route"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        msg = json.loads(self.rfile.read(n))
        StandIn.posts.append(msg)
        replies = {}
        if msg.get("type") == "persist" and msg.get("on"):
            StandIn.seq = msg.get("seq")
            replies = {"persist.message": "persistence on"}
        self.answer(200, {"type": msg.get("type"), "page": 1, "done": True, "waited_s": 0.0, "replies": replies,
                          "messages": [], "sequences": {"scope": 4, "persist": 0}})


server = ThreadingHTTPServer(("127.0.0.1", 0), StandIn)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_address[1]}"
ENDING = [{"type": "tone", "on": False}, {"type": "persist", "on": False},
          {"type": "views", "scope": False, "spectrum": False, "spectrogram": False, "readout": False}]

print("a run")
stem = OUT / "rest_persist_example"
r = subprocess.run([sys.executable, str(EXAMPLE), "--url", url, "--seconds", "1", "--save", str(stem), "--no-show"],
                   capture_output=True, text=True, timeout=120)
print("  " + (r.stdout + r.stderr).strip().replace("\n", "\n  "))
check("exit code 0", r.returncode == 0, r.returncode)
pm = next((m for m in StandIn.posts if m.get("type") == "persist" and m.get("on")), {})
check("the persist message: on, 800 x 400, count record, 32 traces, the range +-0.1 FS from both traces",
      (pm.get("width"), pm.get("height"), pm.get("count"), pm.get("length_by"), pm.get("length"), pm.get("ranges"))
      == (800, 400, "record", "records", 32.0, [[-0.1, 0.1], [-0.1, 0.1]]), pm)
check("both scope traces read, and one wait that ended with none", StandIn.scope_reads == 3, StandIn.scope_reads)
check("its seq is the example's own, above any page's count", isinstance(pm.get("seq"), float) and pm["seq"] >= 2 ** 30,
      pm.get("seq"))
lit = np.count_nonzero(PICS.max(axis=0)) / (W * H)
check("the printed line: 32 traces held, 120 counted, the share lit",
      f"persistence of 32 traces (120 counted), 800 x 400 pixels over +-0.1 FS, {100 * lit:.1f} % of the pixels lit"
      in r.stdout, f"{100 * lit:.1f} %")
check("the PNG and the PDF written", stem.with_suffix(".png").is_file() and stem.with_suffix(".pdf").is_file(), stem)
check("it ends with the tone off, the persistence off and no views", StandIn.posts[-3:] == ENDING, StandIn.posts[-3:])

print("--range 0.2, no tone")
StandIn.posts.clear()
StandIn.scope_reads = 0
r = subprocess.run([sys.executable, str(EXAMPLE), "--url", url, "--seconds", "1", "--range", "0.2", "--no-tone",
                    "--length", "2s", "--count", "sample", "--no-show"], capture_output=True, text=True, timeout=120)
check("exit code 0", r.returncode == 0, r.returncode)
check("no scope trace read", StandIn.scope_reads == 0, StandIn.scope_reads)
pm = next((m for m in StandIn.posts if m.get("type") == "persist" and m.get("on")), {})
check("the range as given, 2 s, every sample",
      (pm.get("ranges"), pm.get("length_by"), pm.get("length"), pm.get("count"))
      == ([[-0.2, 0.2], [-0.2, 0.2]], "seconds", 2.0, "sample"), pm)
check("no tone message", not any(m.get("type") == "tone" for m in StandIn.posts), StandIn.posts)
check("it ends with the persistence off and no views", StandIn.posts[-2:] == ENDING[1:], StandIn.posts[-2:])

print("no picture of its settings")
StandIn.posts.clear()
StandIn.own = False
r = subprocess.run([sys.executable, str(EXAMPLE), "--url", url, "--seconds", "1", "--no-show"], capture_output=True,
                   text=True, timeout=120)
check("exit code 1", r.returncode == 1, r.returncode)
check("the reason said", "no persistence picture with traces" in r.stderr, r.stderr.strip())
check("it ends with the tone off, the persistence off and no views, after the failure too",
      StandIn.posts[-3:] == ENDING, StandIn.posts[-3:])

RECORD = {"on": True, "count": "sample", "length_by": "seconds", "length": 2.0, "width": W, "height": H,
          "message": "persistence set", "records": 120, "skipped": 0, "dropped": 0, "seq": 5.0,
          "ranges": [[-0.05, 0.05], [-0.2, 0.2]]}
VIEWS_READ = {"type": "views", "persist": True, "scope": False, "spectrum": False, "spectrogram": False,
              "readout": False}

print("--read-only: a page's settings, each channel over its own range")
StandIn.posts.clear()
StandIn.read, StandIn.read_next, StandIn.record_reads = dict(RECORD), None, 0
stem = OUT / "rest_persist_read_only"
r = subprocess.run([sys.executable, str(EXAMPLE), "--url", url, "--seconds", "1", "--read-only", "--save", str(stem),
                    "--no-show"], capture_output=True, text=True, timeout=120)
print("  " + (r.stdout + r.stderr).strip().replace("\n", "\n  "))
check("exit code 0", r.returncode == 0, r.returncode)
check("its messages: the view persist, then no views; no tone, no persistence setting",
      StandIn.posts == [VIEWS_READ, ENDING[2]], StandIn.posts)
check("the printed line: 32 traces, each channel's range from the record",
      "persistence of 32 traces (120 counted), 800 x 400 pixels over input 1 -0.05 to 0.05 FS, input 2 -0.2 to 0.2 FS"
      in r.stdout, (r.stdout.strip().splitlines() or [""])[0])
check("the PNG and the PDF written", stem.with_suffix(".png").is_file() and stem.with_suffix(".pdf").is_file(), stem)

print("--read-only: the settings change during the read")
StandIn.posts.clear()
StandIn.read, StandIn.record_reads = dict(RECORD), 0
StandIn.read_next = dict(RECORD, seq=6.0, ranges=[[-0.1, 0.1], [-0.1, 0.1]])
r = subprocess.run([sys.executable, str(EXAMPLE), "--url", url, "--seconds", "1", "--read-only", "--no-show"],
                   capture_output=True, text=True, timeout=120)
check("exit code 0", r.returncode == 0, r.returncode)
check("the newer picture with the newer record's ranges",
      "persistence of 8 traces (8 counted), 800 x 400 pixels over +-0.1 FS" in r.stdout, r.stdout.strip())
check("the record read again when a picture of other settings came", StandIn.record_reads == 2, StandIn.record_reads)

print("--read-only: the persistence off")
StandIn.posts.clear()
StandIn.read, StandIn.read_next = dict(RECORD, on=False), None
r = subprocess.run([sys.executable, str(EXAMPLE), "--url", url, "--seconds", "1", "--read-only", "--no-show"],
                   capture_output=True, text=True, timeout=120)
check("exit code 1", r.returncode == 1, r.returncode)
check("the reason said", "the persistence is off" in r.stderr, r.stderr.strip())
check("its messages: the view persist, then no views; the persistence not switched",
      StandIn.posts == [VIEWS_READ, ENDING[2]], StandIn.posts)
server.shutdown()
print(f"{len(FAILED)} failed" if FAILED else "all checks passed")
sys.exit(1 if FAILED else 0)
