"""frontend/checks/zoom_render_check.py, the FRA page: since the measurement history (79ec8cc8, plan Section 30.6) the
page draws the measurement picked last in the history (displayResult takes FraHistory.last()), and a result enters the
history through showResult, as a message from the gateway does. The check set steppedResult and gatedResult and called
displayResult, so nothing was drawn and the zoom's view stayed null (TypeError in expected_view, on Windows and Linux,
2026-12-17). The two results now go through showResult.
Usage: python edit_zoom_render_fra_history.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/checks/zoom_render_check.py"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")
pairs = [
    ("""    rows: [f, g1, p1, g2, p2, coh, thd, d2, d3, d4, snr]};
  displayResult();
  return n;""",
     """    rows: [f, g1, p1, g2, p2, coh, thd, d2, d3, d4, snr]};
  showResult(steppedResult);  // into the measurement history, which the page draws from (Section 30.6)
  return n;"""),
    ("""             t30_s: 0.69, curvature_pct: 1.5, c50_db: -1.2, c80_db: 1.1, d50_pct: 43, ts_ms: 70, inr_db: 60}]};
  displayResult();""",
     """             t30_s: 0.69, curvature_pct: 1.5, c50_db: -1.2, c80_db: 1.1, d50_pct: 43, ts_ms: 70, inr_db: 60}]};
  showResult(gatedResult);  // into the history as the measurement picked last"""),
]
for old, new in pairs:
    if s.count(old) != 1:
        raise SystemExit(f"{s.count(old)} occurrences of {old[:70]!r}")
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("frontend/checks/zoom_render_check.py edited;", "CRLF" if crlf else "LF")
