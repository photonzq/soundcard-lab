"""The FRA page's Measurements tip for the 1k Norm switch (framework_plan.md, Section 88): edits the tip's LaTeX source
in frontend_edits/info_tips_texts_fra.py, which info_tips_apply.py then writes into fra.html (run it with
--only fra-history-help). Each old text must occur exactly once.

Run:  python fra_norm_tip.py
"""
from pathlib import Path

TEXTS = Path(__file__).resolve().parent.parent / "frontend_edits" / "info_tips_texts_fra.py"

EDITS = [
    ("1k Norm marks a measurement normalized at 1 kHz and Ref the reference.",
     "1k Norm marks a measurement shown normalized at 1 kHz and Ref the reference."),
    ("The buttons act on that one: Delete removes it for good; Ref marks it as the reference, or unmarks it; Save "
     "writes its result as CSV;",
     r"The buttons act on that one: Delete removes it for good; Ref marks it as the reference, or unmarks it; 1k Norm "
     r"switches it between normalized at 1 kHz and as measured, kept per measurement in this browser. Normalized, H1 "
     r"(and H2 with a reference input) is divided by its own value at $f_0=1\,\mathrm{kHz}$: the 1 kHz point where the "
     r"run measured one, otherwise the value between the nearest points $f_1<f_0<f_2$ either side, "
     r"$L(f_0)=L(f_1)+t\,\left(L(f_2)-L(f_1)\right)$ with $t=\log(f_0/f_1)/\log(f_2/f_1)$ for the gain $L$ in dB, and "
     r"likewise for the phase, which so read 0 dB and 0° at 1 kHz; a measurement without points on both sides of 1 kHz "
     r"is not normalized, and the line under Relative to Ref says why. A run measured with Normalize at 1 kHz is shown "
     r"as measured by adding back the value it was divided by, after the filter's and the calibration's corrections; "
     r"one measured before the program kept that value stays normalized. Save writes its result as shown, as CSV;"),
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
