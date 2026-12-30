"""Runs frontend/examples/rest_fra_example.py and rest_fra_progress_example.py against a stand-in for the gateway's
three REST routes (interfaces.md, Section 39), with no engine and nothing played. Prints ok or FAIL per check.

rest_fra_example.py, against a stand-in whose start is answered done with the FRA's reply among its messages, whose
status is complete, and whose fra_result gives first a partial result of the run and then the final one (a first-order
low-pass at 2 kHz, Section 13's fifteen rows over 15 points, H_r's two rows null as without a reference input):
checks that it skips the partial result, prints the 15 points, writes its PNG, PDF and CSV (the fifteen columns named
as the gateway's fra_columns names them without a reference input, 15 lines, empty for null, the values as sent),
exits 0 and ends with a views message that asks for nothing, the start naming the lowest output ticked on the FRA
page as the one measured against, as the gateway takes it, and the example saying so; and that a run whose status ends
failed exits 2 with the status's message.

rest_fra_progress_example.py, against a stand-in that plays a run in time from its start: the views answer's
sequences naming an older run's status and result, then aligning, measuring 5, 10 and 15 points with a partial result
after each of the first two, another run's result in between, complete, and the final result just after the status
that says complete. Checks that the start is sent without a wait, that each of the 15 points is printed once and in
order, the older and the other run's points never, that the phases are printed, that it prints the final table and
writes the PNG, PDF and CSV, exits 0 and asks for no views at its end; that a failed run exits 2 with its message;
and that a run that never ends is cancelled after --timeout with exit code 1.

With no output ticked on the FRA page (the state's fra_out.outputs 0), both examples refuse to start, sending no start,
since the gateway would run the FRA's external mode (interfaces.md, Section 13.14); with --outputs given they start,
measured against the mask's lowest output, and a mask naming an output the stream lacks is refused before any start.
A run that turns out external (its result carrying the `external` object, or its status the kind "external") ends
the example with exit code 2 and that reason, the progress example cancelling the run, and nothing is plotted.

    python standin_check.py <repository root> <output folder>"""
import csv
import json
import math
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
FAILED = []
NO_VIEWS = {"type": "views", "scope": False, "spectrum": False, "spectrogram": False, "readout": False}
COLUMNS = ["frequency_hz", "gain_db", "phase_deg", "unused_db", "unused_deg", "unused", "thd_dbc", "hd2_dbc", "hd3_dbc",
           "hd4_dbc", "snr_db", "drive_dbfs", "auto_level_mark", "unused_hr_db", "unused_hr_phase_deg"]


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + str(detail) if detail else ''}")


def result(run, n_points=15, partial=False, corner=2000.0):
    """A stepped sine's result: a first-order low-pass at `corner`, the first n_points of 15."""
    n = 15
    f = [100.0 * 100.0 ** (i / (n - 1)) for i in range(n)]
    h = [1.0 / complex(1.0, x / corner) for x in f]
    rows = [f, [20 * math.log10(abs(z)) for z in h], [math.degrees(math.atan2(z.imag, z.real)) for z in h]]
    rows += [[None] * n, [None] * n, [None] * n, [-90.0] * n, [-100.0] * n, [-110.0] * n, [-120.0] * n,
             [50.0 + i for i in range(n)], [-30.0] * n, [0] * n, [None] * n, [None] * n]
    r = {"type": "fra_result", "run": run, "level_dbfs": -30.0, "dwell_ms": 100, "dwell_max_ms": 160,
         "sample_rate": 48000, "output": 0, "response": 0, "reference": -1, "normalized": False,
         "rows": [row[:n_points] for row in rows]}
    if partial:
        r["partial"] = True
    if StandIn.external:  # the FRA's external mode (interfaces.md, Section 13.14)
        r.update(output=-1, level_dbfs=None, reference=1,
                 external={"mode": 1, "segments": 12, "equivalent": 12.0, "rejected": 0, "breaks": 0, "missed": 0,
                           "nfft": 8192, "hop": 4096, "bin_hz": 5.86, "delay_s": 0.0, "tau_w_s": 0.0, "hits": 1,
                           "low_hz": 100.0, "high_hz": 10000.0})
    return r


def status(run, phase, done, total=15, message=""):
    return {"type": "fra_status", "run": run, "phase": phase, "done": done, "total": total, "message": message}


class StandIn(BaseHTTPRequestHandler):
    mode = "simple"       # "simple": rest_fra_example.py's stand-in; "timeline": a run played in time from its start
    phase = "complete"    # the simple stand-in's status
    plan = "complete"     # the timeline's run: "complete", "failed", "stuck" or "external"
    shared = 1            # the state's fra_out.outputs, the FRA page's output boxes
    external = False      # the simple stand-in's results of the external mode
    t0 = None             # the timeline's start
    posts, paths = [], []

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

    def no_content(self):
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    @staticmethod
    def events(name):
        """The timeline's messages under a name: (time from the start, sequence number, message); the older run's at
        sequence 1, before the start."""
        if name == "fra_status":
            ev = [(-1e9, 1, status(4, "complete", 7, 7, "Measurement complete."))]
            if StandIn.plan == "complete":
                ev += [(0.0, 2, status(5, "aligning", 0)), (0.3, 3, status(5, "measuring", 5)),
                       (0.6, 4, status(5, "measuring", 10)), (0.9, 5, status(5, "measuring", 15)),
                       (1.0, 6, status(5, "complete", 15, message="Measurement complete."))]
            elif StandIn.plan == "failed":
                ev += [(0.0, 2, status(5, "aligning", 0)),
                       (0.3, 3, status(5, "failed", 0, message="No alignment signal found."))]
            elif StandIn.plan == "external":  # running free: no end, segments counted, total 0
                ev += [(0.0, 2, dict(status(5, "measuring", 3, total=0), kind="external"))]
            else:  # stuck: measuring for ever
                ev += [(0.0, 2, status(5, "measuring", 3))]
            return ev
        ev = [(-1e9, 1, result(4, 7, corner=500.0))]
        if StandIn.plan == "complete":
            ev += [(0.3, 2, result(5, 5, True)), (0.45, 3, result(4, 7, corner=500.0)),
                   (0.6, 4, result(5, 10, True)), (1.05, 5, result(5))]
        return ev

    def timeline_trace(self, name, after, wait):
        t_end = time.monotonic() + wait
        while True:
            now = time.monotonic() - StandIn.t0 if StandIn.t0 is not None else -1.0
            due = [e for e in StandIn.events(name) if e[0] <= now and e[1] > after]
            if due:
                _, seq, msg = due[-1]  # the newest after `after`, as the route gives it
                return self.answer(200, msg, seq)
            if time.monotonic() >= t_end:
                return self.no_content()
            time.sleep(0.02)

    def do_GET(self):
        StandIn.paths.append(self.path)
        query = dict(p.split("=") for p in self.path.split("?")[1].split("&")) if "?" in self.path else {}
        after, wait = int(query.get("after", 0)), float(query.get("wait", 0))
        if self.path.startswith("/api/v1/state"):
            self.answer(200, {"type": "state", "input": {"rate": 48000, "channels": 2},
                              "output": {"rate": 48000, "channels": 2},
                              "fra_out": {"outputs": StandIn.shared, "playing": False, "shared": {}}})
        elif StandIn.mode == "timeline" and self.path.startswith("/api/v1/traces/fra_"):
            self.timeline_trace(self.path.split("/api/v1/traces/")[1].split("?")[0], after, wait)
        elif self.path.startswith("/api/v1/traces/fra_status"):
            self.answer(200, status(5, StandIn.phase, 15, message="Measurement complete." if StandIn.phase ==
                                    "complete" else "No alignment signal found."), 1)
        elif self.path.startswith("/api/v1/traces/fra_result"):
            # the partial result first; the final one for a request after it
            self.answer(200, result(5, 5, True), 1) if after < 1 else self.answer(200, result(5), 2)
        else:
            self.answer(404, {"error": "no such route"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        msg = json.loads(self.rfile.read(n))
        StandIn.posts.append(msg)
        StandIn.paths.append(self.path)
        messages, sequences = [], {}
        if msg.get("type") == "views" and StandIn.mode == "timeline":
            sequences = {"fra_status": 1, "fra_result": 1}
        if msg.get("type") == "fra" and msg.get("action") == "start":
            StandIn.t0 = time.monotonic()
            messages = [{"type": "fra_reply", "action": "start", "ok": True, "message": "Aligning output and input.",
                         "warning": "", "run": 5, "total": 15}]
        self.answer(200, {"type": msg.get("type"), "page": 1, "done": True, "waited_s": 2.5, "replies": {},
                          "messages": messages, "sequences": sequences})


def run_example(name, *args, timeout=120):
    r = subprocess.run([sys.executable, str(ROOT / "frontend" / "examples" / name), "--url", url, *args],
                       capture_output=True, text=True, timeout=timeout)
    print("  " + (r.stdout + r.stderr).strip().replace("\n", "\n  "))
    return r


def check_files(stem, final):
    check("the PNG and the PDF written", stem.with_suffix(".png").is_file() and stem.with_suffix(".pdf").is_file(), stem)
    if not stem.with_suffix(".csv").is_file():
        check("the CSV written", False, stem.with_suffix(".csv"))
        return
    with open(stem.with_suffix(".csv"), newline="", encoding="utf-8") as f:
        lines = list(csv.reader(f))
    check("the CSV's head: the fifteen columns as the gateway names them without a reference input",
          lines[0] == COLUMNS, lines[0])
    check("the CSV: 15 lines of 15 values", len(lines) == 16 and all(len(ln) == 15 for ln in lines[1:]),
          [len(ln) for ln in lines[1:]])
    rows = final["rows"]
    want = [["" if rows[k][i] is None else repr(rows[k][i]) for k in range(15)] for i in range(15)]
    check("the CSV's values as sent, empty for null", lines[1:] == want, lines[1] if len(lines) > 1 else None)


def table_lines(stdout):
    return [ln for ln in stdout.splitlines() if ln.strip() and ln.strip()[0].isdigit()]


server = ThreadingHTTPServer(("127.0.0.1", 0), StandIn)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_address[1]}"

print("rest_fra_example.py, a complete run")
stem = OUT / "rest_fra_example"
r = run_example("rest_fra_example.py", "--points", "15", "--low", "100", "--high", "10000", "--response", "1",
                "--save", str(stem), "--no-show")
check("exit code 0", r.returncode == 0, r.returncode)
starts = [m for m in StandIn.posts if m.get("type") == "fra" and m.get("action") == "start"]
start = starts[-1] if starts else {}
check("the start: method stepped, 15 points, output 1 (the lowest ticked) sent as 0, response 1 as 0, the "
      "generator as -1", (start.get("method"), start.get("points"), start.get("output"), start.get("response"),
                          start.get("reference")) == ("stepped", 15, 0, 0, -1), start)
check("it names the output measured against", "against output 1" in r.stdout, r.stdout.splitlines()[:1])
check("no outputs mask sent without --outputs", "outputs" not in start)
check("the final result's 15 points printed, not the partial result's 5", len(table_lines(r.stdout)) == 15,
      len(table_lines(r.stdout)))
check_files(stem, result(5))
check("its last message asks for no views", StandIn.posts and StandIn.posts[-1] == NO_VIEWS,
      StandIn.posts[-1] if StandIn.posts else None)

print("rest_fra_example.py, a failed run")
StandIn.phase = "failed"
r = run_example("rest_fra_example.py", "--no-show")
check("exit code 2", r.returncode == 2, r.returncode)
check("the status's message said", "No alignment signal found." in r.stderr, r.stderr.strip())
check("its last message asks for no views, after the failed run too", StandIn.posts and StandIn.posts[-1] == NO_VIEWS,
      StandIn.posts[-1] if StandIn.posts else None)

print("rest_fra_progress_example.py, a complete run")
StandIn.mode, StandIn.plan, StandIn.t0 = "timeline", "complete", None
StandIn.posts.clear()
StandIn.paths.clear()
stem = OUT / "rest_fra_progress_example"
r = run_example("rest_fra_progress_example.py", "--points", "15", "--low", "100", "--high", "10000", "--save",
                str(stem), "--no-show")
check("exit code 0", r.returncode == 0, r.returncode)
start_paths = [p for p, m in zip([p for p in StandIn.paths if p.startswith("/api/v1/message")], StandIn.posts)
               if m.get("type") == "fra" and m.get("action") == "start"]
check("the start sent without a wait (wait=0.0)", start_paths == ["/api/v1/message?wait=0.0"], start_paths)
points = [ln for ln in r.stdout.splitlines() if ln.startswith("point ")]
want = [f"point {i + 1} of 15: " for i in range(15)]
check("each of the 15 points printed once, in order, as it came",
      len(points) == 15 and all(p.startswith(w) for p, w in zip(points, want)), len(points))
low = result(5)["rows"]
check("the points are run 5's, not the older or the other run's (the gain at point 15)",
      bool(points) and f"{low[1][14]:.2f} dB" in points[-1], points[-1] if points else None)
phases = [ln for ln in r.stdout.splitlines() if ln.startswith("run 5: ")]
check("the phases printed: aligning, measuring, complete",
      all(any(f"run 5: {p}" in ln for ln in phases) for p in ("aligning", "measuring", "complete")), phases)
check("the final table's 15 points printed", len(table_lines(r.stdout)) == 15, len(table_lines(r.stdout)))
check_files(stem, result(5))
check("its last message asks for no views", StandIn.posts and StandIn.posts[-1] == NO_VIEWS,
      StandIn.posts[-1] if StandIn.posts else None)

print("rest_fra_progress_example.py, a failed run")
StandIn.plan, StandIn.t0 = "failed", None
r = run_example("rest_fra_progress_example.py", "--no-show")
check("exit code 2", r.returncode == 2, r.returncode)
check("the status's message said", "No alignment signal found." in r.stderr, r.stderr.strip())
check("its last message asks for no views", StandIn.posts and StandIn.posts[-1] == NO_VIEWS,
      StandIn.posts[-1] if StandIn.posts else None)

print("rest_fra_progress_example.py, a run that never ends")
StandIn.plan, StandIn.t0 = "stuck", None
StandIn.posts.clear()
r = run_example("rest_fra_progress_example.py", "--timeout", "1.5", "--no-show")
check("exit code 1", r.returncode == 1, r.returncode)
check("the run cancelled", {"type": "fra", "action": "cancel"} in StandIn.posts and "cancelled" in r.stderr,
      r.stderr.strip())
check("its last message asks for no views", StandIn.posts and StandIn.posts[-1] == NO_VIEWS,
      StandIn.posts[-1] if StandIn.posts else None)

print("no output ticked on the FRA page")
StandIn.mode, StandIn.plan, StandIn.t0, StandIn.shared = "simple", "complete", None, 0
StandIn.phase = "complete"
for name in ("rest_fra_example.py", "rest_fra_progress_example.py"):
    StandIn.posts.clear()
    r = run_example(name, "--no-show")
    starts = [m for m in StandIn.posts if m.get("type") == "fra" and m.get("action") == "start"]
    check(f"{name}: refused, exit code 1, no start sent", r.returncode == 1 and not starts, (r.returncode, starts))
    check(f"{name}: the reason said", "no output is ticked on the FRA page" in r.stderr, r.stderr.strip())
    check(f"{name}: its last message asks for no views", StandIn.posts and StandIn.posts[-1] == NO_VIEWS,
          StandIn.posts[-1] if StandIn.posts else None)
StandIn.posts.clear()
r = run_example("rest_fra_example.py", "--outputs", "2", "--no-show")
starts = [m for m in StandIn.posts if m.get("type") == "fra" and m.get("action") == "start"]
check("with --outputs 2 the run starts with that mask, against output 2 (sent as 1), and completes",
      r.returncode == 0 and starts and starts[-1].get("outputs") == 2 and starts[-1].get("output") == 1 and
      "against output 2" in r.stdout, (r.returncode, starts[-1:] if starts else None))
StandIn.posts.clear()
r = run_example("rest_fra_example.py", "--outputs", "4", "--no-show")
starts = [m for m in StandIn.posts if m.get("type") == "fra" and m.get("action") == "start"]
check("--outputs 4 (output 3, which the stand-in's two outputs lack) refused, exit code 1, no start sent",
      r.returncode == 1 and not starts and "the stream has outputs 1 to 2" in r.stderr, r.stderr.strip())

print("a run that turns out external")
StandIn.shared, StandIn.external = 1, True
r = run_example("rest_fra_example.py", "--no-show")
check("rest_fra_example.py: an external result ends it with exit code 2, not plotted",
      r.returncode == 2 and "external mode" in r.stderr and "Traceback" not in r.stderr, r.stderr.strip())
StandIn.external = False
StandIn.mode, StandIn.plan, StandIn.t0 = "timeline", "external", None
StandIn.posts.clear()
r = run_example("rest_fra_progress_example.py", "--no-show")
check("rest_fra_progress_example.py: a status of the kind external cancels the run, exit code 2",
      r.returncode == 2 and {"type": "fra", "action": "cancel"} in StandIn.posts and "external mode" in r.stderr,
      (r.returncode, r.stderr.strip()))
check("its last message asks for no views", StandIn.posts and StandIn.posts[-1] == NO_VIEWS,
      StandIn.posts[-1] if StandIn.posts else None)

server.shutdown()
print(f"{len(FAILED)} failed" if FAILED else "all checks passed")
sys.exit(1 if FAILED else 0)
