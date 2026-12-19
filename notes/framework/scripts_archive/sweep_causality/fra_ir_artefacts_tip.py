"""The FRA page's Impulse response tip gains a paragraph of its own, before the one on how H1 to H5 are found and used:
for the linear response H2 to H5 are artefacts, the device's distortion; the Impulse gate must stay clear of them, with
the default gate's distance for the default sweep and a short wide sweep's (framework_plan.md, Section 103.3); and
their place ahead of H1 breaks no causality, since the k-th harmonic of the sweep repeats the sweep's own waveform
L ln k later (Eq. 418) and the deconvolution's time is a lag between two records (Section 103.3). Edits the tip's
LaTeX source in frontend_edits/info_tips_texts_fra.py, which info_tips_apply.py then writes into fra.html (run it with
--only fra-ir-help). The old text must occur exactly once.

Run:  python fra_ir_artefacts_tip.py
"""
from pathlib import Path

TEXTS = Path(__file__).resolve().parent.parent / "frontend_edits" / "info_tips_texts_fra.py"

ANCHOR = r"<br><br><b>How H1 to H5 are found and used.</b>"

ARTEFACTS = (
    r"<br><br><b>For the linear response, H2 to H5 are artefacts.</b> They are the device's distortion, not part of "
    r"its linear response: a linear, causal device puts nothing ahead of H1. Keep the Impulse gate clear of them. A "
    r"gate that starts before a harmonic's response has died away adds that harmonic to the Magnitude and Phase plots, "
    r"at $\nu$ the $k$-th harmonic made from $\nu/k$, an error that changes with the Stimulus peak (dBFS). The default gate, "
    r"Start −5 ms and End 50 ms, is far from them with the default sweep, H2 being 298 ms ahead of the peak; a short "
    r"sweep over a wide band brings them close (0.5 s from 20 Hz to 20 kHz puts H2 35 ms ahead), and a longer sweep "
    r"moves them away in proportion to $L$. For the Distortion plot the same responses are the signal. Their place "
    r"ahead of H1 breaks no causality. The device makes the $k$-th harmonic while the sweep plays $f$, after its "
    r"input, but that harmonic's waveform is, sample for sample, the sweep's own $L\ln k$ later,"
    "\n"
    r"$$\cos k\varphi(t)=\cos\varphi(t+L\ln k),$$"
    "\n"
    r"with $\varphi(t)=2\pi f_1L\left(e^{t/L}-1\right)$ the sweep's phase and $f_1L$ a whole number of cycles. The "
    r"deconvolution measures the time of each frequency of the response from the moment the sweep played that "
    r"frequency, so it files the harmonic $L\ln k$ ahead: its time axis is the lag between the recorded response and "
    r"the stimulus, computed once the whole record is in, not the time at which the device answered."
)


def main():
    t = TEXTS.read_text(encoding="utf-8")
    n = t.count(ANCHOR)
    if n != 1:
        raise SystemExit(f"{n} matches for {ANCHOR!r}")
    if "H2 to H5 are artefacts" in t:
        raise SystemExit("the paragraph is there already")
    t = t.replace(ANCHOR, ARTEFACTS + ANCHOR)
    TEXTS.write_text(t, encoding="utf-8")
    print("edited", TEXTS.name)


if __name__ == "__main__":
    main()
