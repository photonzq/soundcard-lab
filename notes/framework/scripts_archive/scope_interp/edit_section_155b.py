"""Second one-off edit of section_155.md (beside this script), after its first rewrap: the taps that 0.1 dB needs, what
BS.1770-4's procedure reads with the 32-tap sinc, the sentence on drifting tones, and the term peak-sample without
quotation marks. Old texts are matched with any run of white space where they have a space, since the rewrap has
broken the lines; each must occur exactly once. Rewrap again afterwards (cross_review/reflow_section.py).

Run:  python edit_section_155b.py
"""
import re
from pathlib import Path

P = Path(__file__).resolve().parent / "section_155.md"

EDITS = [
    ("the sinc needs 24 to 32 taps to stay within 0.1 dB up to $0.45\\,f_\\mathrm{s}$.",
     "the sinc needs 24 taps to stay within 0.1 dB up to $0.40\\,f_\\mathrm{s}$ and 32 up to $0.45\\,f_\\mathrm{s}$."),
    ("so a meter that follows its procedure may use a better filter; with the 32-tap sinc it reads within 0.1 dB of the "
     "true peak up to $0.45\\,f_\\mathrm{s}$.",
     "so a meter that follows its procedure may use a better filter. With the 32-tap sinc its largest point reads within "
     "the 0.58 dB that four points allow, and with the parabola within 0.1 dB of the true peak up to "
     "$0.45\\,f_\\mathrm{s}$."),
    ("A tone that drifts against the samples is read over many peaks at many places, and a long enough window catches "
     "one near its top (p. 19); on the scope, the moiré is exactly the stretch between those windows.",
     "A tone that drifts against the samples is read over many peaks at many places, and a long enough window catches "
     "one near its top (p. 19). On the scope a column is too short a window for a tone near $f_\\mathrm{s}/m$, whose "
     "phases drift slowly, and the moiré is that under-read changing from column to column."),
    ("describes \"peak-sample\" meters and their", "describes peak-sample meters and their"),
]


def main():
    t = P.read_text(encoding="utf-8")
    for a, b in EDITS:
        pat = re.compile(r"\s+".join(re.escape(w) for w in a.split(" ")))
        hits = pat.findall(t)
        if len(hits) != 1:
            raise SystemExit(f"not once ({len(hits)}): {a[:70]}")
        t = pat.sub(lambda m: b, t)
    P.write_text(t, encoding="utf-8", newline="\n")
    print("edited")


if __name__ == "__main__":
    main()
