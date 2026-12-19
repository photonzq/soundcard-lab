"""The FRA page's Impulse response tip defines the dashed lines marked 2 to 5 that the plot draws for a logarithmic sweep
(fra.js, drawImpulse: one per harmonic of the run's fra_harmonics, at its offset_ms from the peak; interfaces.md,
Sections 13 and 13.3): where they stand, what L is, which harmonics are marked and when. Edits the tip's LaTeX source in
frontend_edits/info_tips_texts_fra.py, which info_tips_apply.py then writes into fra.html (run it with
--only fra-ir-help). The old text must occur exactly once.

Run:  python fra_ir_markers_tip.py
"""
from pathlib import Path

TEXTS = Path(__file__).resolve().parent.parent / "frontend_edits" / "info_tips_texts_fra.py"

OLD = "the harmonics of a Logarithmic sweep fall at negative times, ahead of the linear response."
NEW = (r"the harmonics of a Logarithmic sweep fall at negative times, ahead of the linear response. The sweep reaches "
       r"$kf$ a time $L\ln k$ after it reaches $f$, so the deconvolution puts the response of the $k$-th harmonic that "
       r"much ahead: the dashed lines marked 2, 3, 4 and 5 stand at $t_k=t_1-L\ln k$, $t_1$ being the time of the peak "
       r"(the linear response; Peak in the heading) and "
       r"$L=\max\left(1,\mathrm{round}\left(f_1T/\ln(f_2/f_1)\right)\right)/f_1$ the sweep's rate constant, with $T$ the "
       r"Sweep (s) and $f_1$ to $f_2$ Start (Hz) to Stop (Hz). They mark the harmonics from the 2nd to the $K$-th, "
       r"$K=\min\left(5,\lfloor f_2/f_1\rfloor\right)$, whose levels the program reads from this impulse (the "
       r"Distortion plot's 2nd to 4th harmonic, its THD over all of them, and its CSV), each where it lies within the "
       r"plot; they show for a complete Logarithmic sweep only.")


def main():
    t = TEXTS.read_text(encoding="utf-8")
    n = t.count(OLD)
    if n != 1:
        raise SystemExit(f"{n} matches for the old text")
    TEXTS.write_text(t.replace(OLD, NEW), encoding="utf-8")
    print("edited", TEXTS.name)


if __name__ == "__main__":
    main()
