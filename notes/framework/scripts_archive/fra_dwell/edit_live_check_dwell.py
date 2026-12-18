"""The live FRA check's part of the dwell per step (framework_plan.md, Section 90), and the git-ignored folder of the
figure's PDF:
- frontend/checks/fra_live_check.py: the result fields printed include dwell_max_ms, and two checks compare the
  shortest and the longest point's dwell with Eq. 335 at the highest and the lowest frequency, to one frame;
- .gitignore: notes/framework/research_records/fra_dwell/local/ (the PDF of Figure 234).
Usage: python edit_live_check_dwell.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: {s.count(old)} occurrences of {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, "edited;", "CRLF" if crlf else "LF")


edit("frontend/checks/fra_live_check.py", [
    ('''        "run", "level_dbfs", "settle_ms", "dwell_ms", "offset_frames", "sample_rate", "output", "response",
        "reference", "normalized", "filtered")))''',
     '''        "run", "level_dbfs", "settle_ms", "dwell_ms", "dwell_max_ms", "offset_frames", "sample_rate", "output",
        "response", "reference", "normalized", "filtered")))'''),
    ('''    check_at_least("stepped: result's dwell (ms, the minimum asked for or longer)", res.get("dwell_ms", 0.0), 240.0 - 1e-3)
''',
     '''    check_at_least("stepped: result's dwell (ms, the minimum asked for or longer)", res.get("dwell_ms", 0.0), 240.0 - 1e-3)
    # Each point dwells max(minimum, 16 periods of its own frequency), framework_plan.md Eq. 335: the shortest at the
    # highest frequency, the longest at the lowest; one frame of rounding allowed.
    check("stepped: shortest point's dwell, max(240 ms, 16 periods at the highest frequency) (ms, Eq. 335)",
          res.get("dwell_ms", math.nan), max(240.0, 16000.0 / high), 1000.0 / rate)
    check("stepped: longest point's dwell, max(240 ms, 16 periods at the lowest frequency) (ms, Eq. 335)",
          res.get("dwell_max_ms", math.nan), max(240.0, 16000.0 / low), 1000.0 / rate)
'''),
])

edit(".gitignore", [
    ("notes/framework/research_records/recording_trigger/local/\n",
     "notes/framework/research_records/recording_trigger/local/\n"
     "notes/framework/research_records/fra_dwell/local/\n"),
])
