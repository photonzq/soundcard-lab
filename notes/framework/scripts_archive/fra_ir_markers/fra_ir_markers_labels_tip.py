"""The FRA page's Impulse response tip after the plot labelled its markers H1 to H5 and titled its time axis with its
direction, "Time (ms) →" (frontend/web/fra.js, drawImpulse): the markers named as drawn, the peak's line as H1, and
the direction of time. Edits the tip's LaTeX source in frontend_edits/info_tips_texts_fra.py, which info_tips_apply.py
then writes into fra.html (run it with --only fra-ir-help). Each old text must occur exactly once.

Run:  python fra_ir_markers_labels_tip.py
"""
from pathlib import Path

TEXTS = Path(__file__).resolve().parent.parent / "frontend_edits" / "info_tips_texts_fra.py"

EDITS = [
    (r"much ahead: the dashed lines marked 2, 3, 4 and 5 stand at $t_k=t_1-L\ln k$, $t_1$ being the time of the peak "
     r"(the linear response; Peak in the heading) and ",
     r"much ahead: the dashed lines labelled H2, H3, H4 and H5 stand at $t_k=t_1-L\ln k$, $t_1$ being the time of the "
     r"peak, the linear response, whose solid line is then labelled H1 (Peak in the heading), and "),
    (r"plot; they show for a complete Logarithmic sweep only.",
     r"plot; they show for a complete Logarithmic sweep only. Time runs to the right, as the axis's title Time (ms) → "
     r"says (µs or s at other spans), so the harmonics lie left of H1, earlier, at negative times."),
]


def main():
    t = TEXTS.read_text(encoding="utf-8")
    for old, new in EDITS:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{n} matches for {old[:60]!r}")
        t = t.replace(old, new)
    TEXTS.write_text(t, encoding="utf-8")
    print("edited", TEXTS.name)


if __name__ == "__main__":
    main()
