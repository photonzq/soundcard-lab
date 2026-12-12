"""../../interfaces.md, Sections 25.4 to 25.6, after the generator filter's plots gained the frequencies of the sections'
poles and zeros: the preview's grid and the null's level, phase and group delay (25.4), the filter boxes' curves that a
narrow notch now reaches the bottom of (25.5), and the checks (25.6). Each anchor must occur exactly once; the file's
line endings are kept. Run once:  python edit_docs_notch_grid.py
"""
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "interfaces.md"

EDITS = [
    ("`problems`, the plots `f`, `mag_db`, `phase_deg`, `gd_ms` on a log grid from 10 Hz to $0.45 f_s$, and `roots`, the",
     "`problems`, the plots `f`, `mag_db`, `phase_deg`, `gd_ms` on a log grid of 600 points from 10 Hz to $0.45 f_s$ with\n"
     "the frequency of every complex zero and pole of the sections, and of the parallel group's poles, added from its "
     "angle\nin the $z$-plane (a notch's null, or a narrow peak or cut, lies between the log grid's points, 1.29 % apart, "
     "and shows\nin full only at its own frequency; at a point on a section's zero `mag_db` is −300, the floor, and "
     "`phase_deg` and\n`gd_ms` are null, the phase being unwrapped over the other points), and `roots`, the"),
    ("the frequency on a log axis over the preview's span (10 Hz\nto 0.45 $f_s$) and the level from +12 dB at the top to "
     "−60 dB at the bottom, clipped.",
     "the frequency on a log axis over the preview's span (10 Hz\nto 0.45 $f_s$) and the level from +12 dB at the top to "
     "−60 dB at the bottom, clipped; a notch's null is a point of\nthe preview's grid (Section 25.4), so a notch of any "
     "width reaches the bottom."),
    ("line drawn far outside its box clipped, with nothing\nresized or scrolled).",
     "line drawn far outside its box clipped, with nothing\nresized or scrolled; the stand-in answers with "
     "`scm_client/genfilter.py`'s plots, and a notch at 50 Hz with $Q = 30$\nreaches the curve's bottom). The plots' "
     "grid: `gateway/checks/gen_check.cpp` against `gen_design.json` and\n`gen_messages.json`, whose plots "
     "`regen_plot_references.py` (`notes/framework/scripts_archive/notch_grid`) computed\nagain with the roots' "
     "frequencies, the rest of both files kept. Live: `genfilter_curves_live_check.py` applies a\nhigh-pass and a "
     "notch at 50 Hz with $Q = 30$ through the gateway, asks for a preview of the applied blocks as a box\ndoes, and "
     "compares the summary, the sections and the rate, and the notch's null on the grid at the floor."),
]


def main():
    raw = DOC.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace(nl, "\n")
    for old, new in EDITS:
        if text.count(old) != 1:
            raise SystemExit(f"anchor found {text.count(old)} times: {old[:60]!r}")
        text = text.replace(old, new, 1)
    DOC.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("Sections 25.4 to 25.6 written;", "CRLF" if nl == "\r\n" else "LF")


if __name__ == "__main__":
    main()
