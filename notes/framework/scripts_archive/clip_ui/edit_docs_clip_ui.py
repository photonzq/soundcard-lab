"""../../interfaces.md after the clipping displays changed (the user's choices): the Generator page's sum strip shows
the output's clipping state at the limiter's symbol and no count (Section 9, the diagram's "Sum and output"), and the
main page's input clipped samples stand on their own line with a × that sends the input's counters reset (the reset
table of Section 8 and the input panel of Section 28.7). Each anchor must occur exactly once; the file's line endings
are kept. Run once:  python edit_docs_clip_ui.py
"""
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "interfaces.md"

EDITS = [
    ("  sum, the limiter's clipped transfer characteristic as a bare curve (flat, rising, flat; IEC 60617 draws it in a box)\n"
     "  and the output stream's `clipped_samples`, with \"Sum and level limit\" in its tooltip; it widens to the left if the\n"
     "  count needs room.",
     "  sum and the limiter's clipped transfer characteristic as a bare curve (flat, rising, flat; IEC 60617 draws it in a\n"
     "  box), with no count: the curve is drawn in the error colour while the output clips, that is while the output\n"
     "  stream's `clipped_samples` has risen within the last 5 s (the rule of the header's clipping badge), and greyed\n"
     "  without an output stream; its tooltip, the strip's (\"Sum and level limit: the output clips\" or \"does not clip\")\n"
     "  and the strip's label say the same, and the count stays in the output stream's counters under the diagram."),
    ("| capture thread (ingest) | code 66 bit 0, `counters` `reset` `input`; the first repeat after it is reported again | "
     "Main page, Engine panel: Reset counters |",
     "| capture thread (ingest) | code 66 bit 0, `counters` `reset` `input`; the first repeat after it is reported again | "
     "Main page, Engine panel: Reset counters; Input panel: the × beside the clipped samples |"),
    ("The cumulative clip counter uses both int16 rails or absolute amplitude ≥ 0.99999 FS for other formats.",
     "The cumulative clip counter uses both int16 rails or absolute amplitude ≥ 0.99999 FS for other formats.\n"
     "It stands on a line of its own under the levels, which stays while the levels are rebuilt: \"Clipped samples\"\n"
     "and the count, in the error colour above zero, then a × that sends the input's counters reset (`counters`\n"
     "`reset` `input`, code 66 bit 0), as Reset counters in the Engine panel does, so that every count of the input\n"
     "stream returns to zero (the user's choice: one reset for all the input's counts); its reply shows on the\n"
     "Engine panel's line. The × is off while the count is zero or unknown, and the line reads \"Clipped samples -\"\n"
     "without an input stream."),
]


def main():
    raw = DOC.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace(nl, "\n")
    for old, new in EDITS:
        if text.count(old) != 1:
            raise SystemExit(f"anchor found {text.count(old)} times: {old[:70]!r}")
        text = text.replace(old, new, 1)
    DOC.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("three passages written;", "CRLF" if nl == "\r\n" else "LF")


if __name__ == "__main__":
    main()
