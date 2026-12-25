"""Runs frontend/examples/rest_fra_example.py against a stand-in for the gateway's three REST routes (interfaces.md,
Section 39), with no engine and nothing played: the state with an input and an output, a start answered done with the
FRA's reply among its messages, the status complete, and under fra_result first a partial result of the run and then
the final one (a first-order low-pass at 2 kHz, Section 13's thirteen rows over 15 points). Checks that the example
skips the partial result, prints the 15 points, writes its PNG and PDF, and exits 0; and that a run whose status ends
failed exits 2 with the status's message; and that both end with a views message that asks for nothing, since a
program's views last after it has ended (interfaces.md, Section 39.1). Prints ok or FAIL per check.

    python standin_check.py <repository root> <output folder>"""
import json
import math
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
FAILED = []


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + str(detail) if detail else ''}")


def result(run, partial):
    n = 15
    f = [100.0 * 100.0 ** (i / (n - 1)) for i in range(n)]
    h = [1.0 / complex(1.0, x / 2000.0) for x in f]
    rows = [f, [20 * math.log10(abs(z)) for z in h], [math.degrees(math.atan2(z.imag, z.real)) for z in h]]
    rows += [[None] * n, [None] * n, [None] * n, [-90.0] * n, [-100.0] * n, [-110.0] * n, [-120.0] * n,
             [50.0 + i for i in range(n)], [-30.0] * n, [None] * n]
    r = {"type": "fra_result", "run": run, "level_dbfs": -30.0, "dwell_ms": 100, "dwell_max_ms": 160,
         "sample_rate": 48000, "output": 0, "response": 0, "reference": -1, "normalized": False, "rows": rows}
    if partial:
        r["partial"] = True
        r["rows"] = [row[:5] for row in rows]
    return r


class StandIn(BaseHTTPRequestHandler):
    phase = "complete"
    starts = []
    posts = []
    result_seq = 0

    def log_message(self, *a):
        pass

    def answer(self, code, body, seq=None):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        if seq is not None:
            self.send_header("Message-Sequence", str(seq))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.startswith("/api/v1/state"):
            self.answer(200, {"type": "state", "input": {"rate": 48000, "channels": 2},
                              "output": {"rate": 48000, "channels": 2}})
        elif self.path.startswith("/api/v1/traces/fra_status"):
            self.answer(200, {"type": "fra_status", "run": 5, "phase": StandIn.phase, "done": 15, "total": 15,
                              "message": "Measurement complete." if StandIn.phase == "complete"
                              else "No alignment signal found."}, 1)
        elif self.path.startswith("/api/v1/traces/fra_result"):
            after = int(self.path.split("after=")[1].split("&")[0]) if "after=" in self.path else 0
            # the partial result first; the final one for a request after it
            if after < 1:
                self.answer(200, result(5, True), 1)
            else:
                self.answer(200, result(5, False), 2)
        else:
            self.answer(404, {"error": "no such route"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        msg = json.loads(self.rfile.read(n))
        StandIn.posts.append(msg)
        messages = []
        if msg.get("type") == "fra" and msg.get("action") == "start":
            StandIn.starts.append(msg)
            messages = [{"type": "fra_reply", "action": "start", "ok": True, "message": "Aligning output and input.",
                         "warning": "", "run": 5, "total": 15}]
        self.answer(200, {"type": msg.get("type"), "page": 1, "done": True, "waited_s": 2.5, "replies": {},
                          "messages": messages, "sequences": {}})


server = ThreadingHTTPServer(("127.0.0.1", 0), StandIn)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_address[1]}"
example = ROOT / "frontend" / "examples" / "rest_fra_example.py"

print("a complete run")
stem = OUT / "rest_fra_example"
r = subprocess.run([sys.executable, str(example), "--url", url, "--points", "15", "--low", "100", "--high", "10000",
                    "--output", "2", "--response", "1", "--save", str(stem), "--no-show"],
                   capture_output=True, text=True, timeout=120)
print("  " + (r.stdout + r.stderr).strip().replace("\n", "\n  "))
check("exit code 0", r.returncode == 0, r.returncode)
start = StandIn.starts[-1] if StandIn.starts else {}
check("the start: method stepped, 15 points, output 2 sent as 1, response 1 as 0, the generator as -1",
      (start.get("method"), start.get("points"), start.get("output"), start.get("response"), start.get("reference"))
      == ("stepped", 15, 1, 0, -1), start)
check("no outputs mask sent without --outputs", "outputs" not in start)
table = [ln for ln in r.stdout.splitlines() if ln.strip() and ln.strip()[0].isdigit()]
check("the final result's 15 points printed, not the partial result's 5", len(table) == 15, len(table))
check("the PNG and the PDF written", stem.with_suffix(".png").is_file() and stem.with_suffix(".pdf").is_file(), stem)
NO_VIEWS = {"type": "views", "scope": False, "spectrum": False, "spectrogram": False, "readout": False}
check("its last message asks for no views", StandIn.posts and StandIn.posts[-1] == NO_VIEWS,
      StandIn.posts[-1] if StandIn.posts else None)

print("a failed run")
StandIn.phase = "failed"
r = subprocess.run([sys.executable, str(example), "--url", url, "--no-show"], capture_output=True, text=True,
                   timeout=120)
check("exit code 2", r.returncode == 2, r.returncode)
check("the status's message said", "No alignment signal found." in r.stderr, r.stderr.strip())
check("its last message asks for no views, after the failed run too", StandIn.posts and StandIn.posts[-1] == NO_VIEWS,
      StandIn.posts[-1] if StandIn.posts else None)
server.shutdown()
print(f"{len(FAILED)} failed" if FAILED else "all checks passed")
sys.exit(1 if FAILED else 0)
