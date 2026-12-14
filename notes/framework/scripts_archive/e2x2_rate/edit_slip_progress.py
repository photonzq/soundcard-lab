"""The slip test's progress and defaults (framework_plan.md, Section 70): 100 s of recording per opening by default; a
line when each opening starts and one when it ends, with its result and the line of the results file it was appended
as; between them a live status (the seconds recorded, the tally so far, the time left in the series) rewritten every
second in a terminal and printed every 10 s otherwise, and "analysing" while the opening is analysed; the results file's
full path in the opening lines. Section 70's text follows. Each anchor must occur exactly once; the files' line endings
are kept. Argument: the repository root.

    python edit_slip_progress.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
SCRIPT = ROOT / "frontend" / "checks" / "loopback_slip_test.py"
PLAN = ROOT / "notes" / "framework" / "framework_plan.md"
SECTION = ROOT / "notes" / "framework" / "scripts_archive" / "e2x2_rate" / "section70.md"


def edit(path, pairs):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: anchor found {n} times: {old[:70]!r}")
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{path.name}: {len(pairs)} edits")


PROGRESS = '''

def duration(seconds):
    """A duration as minutes and seconds."""
    s = int(round(seconds))
    return f"{s // 60} min {s % 60:02d} s" if s >= 60 else f"{s} s"


class Progress:
    """The status of a series: a line when each opening starts and one when it ends; between them a status line with
    the seconds recorded, the tally so far and the time left, rewritten every second in a terminal and printed every
    10 s when the output goes to a file."""

    def __init__(self, total, seconds):
        self.tty = sys.stdout.isatty()
        self.total, self.seconds = total, seconds
        self.t0 = self.t_open = time.monotonic()
        self.done = self.slipped = self.slips = 0
        self.k = 0
        self.last = -1e9
        self.width = 0

    def left(self):
        now = time.monotonic()
        per = (self.t_open - self.t0) / self.done if self.done else self.seconds + 15.0
        return max(0.0, per * (self.total - self.done) - (now - self.t_open))

    def tally(self):
        return f"so far {self.slipped} of {self.done} openings slipped ({self.slips} slips)"

    def _status(self, text):
        if self.tty:
            self.width = max(self.width, len(text))
            sys.stdout.write("\\r" + text.ljust(self.width))
            sys.stdout.flush()
        else:
            print(text, flush=True)

    def _clear(self):
        if self.tty and self.width:
            sys.stdout.write("\\r" + " " * self.width + "\\r")
            sys.stdout.flush()
        self.width = 0

    def begin(self, k):
        self.k = k
        self.t_open = time.monotonic()
        self.last = -1e9
        print(f"opening {k}/{self.total} started at {time.strftime('%H:%M:%S')}", flush=True)

    def recording(self, recorded_s):
        """Called while an opening records (seconds recorded so far), and with None when its analysis begins."""
        now = time.monotonic()
        if recorded_s is None:
            self._status(f"  opening {self.k}/{self.total}: recorded {self.seconds:g} s, analysing; {self.tally()}")
            return
        if now - self.last < (1.0 if self.tty else 10.0):
            return
        self.last = now
        self._status(f"  opening {self.k}/{self.total}: recorded {recorded_s:.0f} of {self.seconds:g} s; "
                     f"{self.tally()}; about {duration(self.left())} left in the series")

    def end(self, text, slipped, slips):
        self.done += 1
        self.slipped += int(slipped)
        self.slips += slips
        self._clear()
        print(text, flush=True)
'''

MAIN_OLD = '''    engine_path = programs.engine_dir() / programs.ENGINE
    print(f"engine {engine_path}; {a.openings} openings of {a.seconds:g} s at {a.rate} Hz on '{a.device}', "
          f"{a.freq} Hz at {a.dbfs:g} dBFS on outputs {a.outputs}, inputs {a.inputs}; label '{a.label}'; results "
          f"appended to {a.results}", flush=True)
    for k in range(1, a.openings + 1):
        rec = one_opening(a, engine_path)
        rec["opening"] = k
        with open(a.results, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\\n")
        if "failed" in rec:
            print(f"opening {k}: failed: {rec['failed']}", flush=True)
            if k == 1:
                return 1
        else:
            ring = sum(len(c["events"]) for nm, c in rec["channels"].items() if nm.startswith("output ring"))
            print(f"opening {k:3d} ({rec['started'][11:]}): " + ("; ".join(
                f"slip of {s['frames']} frames ({s['packets']:g} packets) at {s['t_s']:.2f} s on "
                f"{', '.join(s['inputs'])}" + (f", {s['zero_frames']} zero frames" if s['zero_frames'] else "")
                for s in rec["slips"]) or "no slip") + (f"; output ring events {ring}" if ring else ""), flush=True)
        if k < a.openings:
            time.sleep(a.pause)
    summary(a.results)
    return 0
'''
MAIN_NEW = '''    engine_path = programs.engine_dir() / programs.ENGINE
    results = Path(a.results).resolve()
    held = sum(1 for ln in results.read_text(encoding="utf-8").splitlines() if ln.strip()) if results.exists() else 0
    print(f"Slip test: {a.openings} openings of {a.seconds:g} s each at {a.rate} Hz on '{a.device}', {a.freq} Hz at "
          f"{a.dbfs:g} dBFS on outputs {a.outputs}, recording inputs {a.inputs}", flush=True)
    print(f"  engine:  {engine_path}", flush=True)
    print(f"  label:   '{a.label}'", flush=True)
    print(f"  results: appended to {results} ({held} openings in it before this run)", flush=True)
    prog = Progress(a.openings, a.seconds)
    for k in range(1, a.openings + 1):
        prog.begin(k)
        rec = one_opening(a, engine_path, prog.recording)
        rec["opening"] = k
        with open(results, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\\n")
        held += 1
        where = f"appended as opening {held} of {results}"
        ended = time.strftime("%H:%M:%S")
        if "failed" in rec:
            prog.end(f"opening {k}/{a.openings} ended at {ended}: FAILED: {rec['failed']}; {where}", False, 0)
            if k == 1:
                return 1
        else:
            ring = sum(len(c["events"]) for nm, c in rec["channels"].items() if nm.startswith("output ring"))
            result = "; ".join(
                f"SLIP of {s['frames']} frames ({s['packets']:g} packets) at {s['t_s']:.2f} s on "
                f"{', '.join(s['inputs'])}" + (f", {s['zero_frames']} zero frames" if s['zero_frames'] else "")
                for s in rec["slips"]) or "no slip"
            prog.end(f"opening {k}/{a.openings} ended at {ended}: {result}"
                     + (f"; output ring events {ring}" if ring else "") + f"; {where}", bool(rec["slips"]),
                     len(rec["slips"]))
        if k < a.openings:
            time.sleep(a.pause)
    print(f"\\nseries done: {prog.slipped} of {prog.done} openings slipped ({prog.slips} slips); all openings of "
          f"{results}:", flush=True)
    summary(results)
    return 0
'''

SCRIPT_PAIRS = [
    ("def one_opening(a, engine_path):\n", "def one_opening(a, engine_path, report=None):\n"),
    ('''                got[name] = end - i0
            time.sleep(0.02)
''', '''                got[name] = end - i0
            time.sleep(0.02)
            if report is not None:
                report(got["capture"] / a.rate)
        if report is not None:
            report(None)
'''),
    ('    ap.add_argument("--seconds", type=float, default=45.0, help="recording per opening")',
     '    ap.add_argument("--seconds", type=float, default=100.0, help="recording per opening")'),
    ("[--openings 30] [--seconds 45]", "[--openings 30] [--seconds 100]"),
    ('''        [--outputs 1,3] [--inputs 1,2,3] [--freq 1000] [--dbfs -10] [--label NAME] [--results FILE] [--pause 3]
    python frontend/checks/loopback_slip_test.py --summary FILE
''', '''        [--outputs 1,3] [--inputs 1,2,3] [--freq 1000] [--dbfs -10] [--label NAME] [--results FILE] [--pause 3]
    python frontend/checks/loopback_slip_test.py --summary FILE

It prints a line when each opening starts and one when it ends (its result and where it was appended), and between them
a status line with the seconds recorded, the tally so far and the time left in the series.
'''),
    ("\n\ndef channel_list(text):", PROGRESS + "\n\ndef channel_list(text):"),
    (MAIN_OLD, MAIN_NEW),
]

DOC_PAIRS = [
    ("records the inputs given (1 to 3) and the engine's output ring for `--seconds` (45 by\ndefault)",
     "records the inputs given (1 to 3) and the engine's output ring for `--seconds` (100 by\ndefault)"),
    ("""An opening of 45 s takes about 53 s with the engine's start and stop and the pause between openings, so 30 openings take
about 27 minutes.""",
     """An opening of 100 s takes about 115 s with the engine's start and stop, its analysis and the pause between openings, so 30
openings take close to an hour. The test prints a line when each opening starts and one when it ends, with its result
and the line of the results file it was appended as, and between them a status line with the seconds recorded, the
tally so far and the time left in the series; the results file's full path is printed when the run starts."""),
]


def main():
    edit(SCRIPT, SCRIPT_PAIRS)
    edit(PLAN, DOC_PAIRS)
    edit(SECTION, DOC_PAIRS)


if __name__ == "__main__":
    main()
