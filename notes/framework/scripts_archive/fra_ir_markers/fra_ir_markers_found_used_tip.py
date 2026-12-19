"""The FRA page's Impulse response tip after the plot's time axis was labelled at both ends, "← earlier" at the left
and "later →" at the right (frontend/web/fra.js, drawImpulse), with a paragraph on how the markers H1 to H5 are found
and used: H1 is the engine's peak, the sample of the largest |h| over the impulse kept (engine/src/fra_run.cpp,
run_sweep); H2 to H5 are not searched for but placed at t_k = t_1 - L ln k (gateway/src/sweep_harmonics.cpp); the
gateway cuts a window at each place, and the levels, the THD, the noise floors and the cut harmonics follow from those
windows (interfaces.md, Section 13.3). Edits the tip's LaTeX source in frontend_edits/info_tips_texts_fra.py, which
info_tips_apply.py then writes into fra.html (run it with --only fra-ir-help). Each old text must occur exactly once.

Run:  python fra_ir_markers_found_used_tip.py
"""
from pathlib import Path

TEXTS = Path(__file__).resolve().parent.parent / "frontend_edits" / "info_tips_texts_fra.py"

FOUND_USED = (
    r"<br><br><b>How H1 to H5 are found and used.</b> Only H1 is found in the data. The engine takes it at the sample "
    r"of the largest $|h[n]|$ over the whole impulse kept, from $b=\max\left(0.1\ \mathrm{s},\,L\ln(K+1)\right)$ "
    r"before time zero (less where the impulse kept would pass 524 288 samples) to the Decay tail after it: the same "
    r"sample as Peak in the heading. It is the peak of the linear response, not its onset, and it moves with the "
    r"path's delay. H2 to H5 are not searched for. The gateway computes their places from H1 and the sweep alone, "
    r"$t_k=t_1-L\ln k$, so each dashed line stands where the $k$-th harmonic's response would lie, whether or not "
    r"one is there: a linear device shows nothing at them, and a response well away from them is something else, not a harmonic of this "
    r"sweep. At each place the gateway cuts a window of the impulse from $t_k-p$ to $t_k+w$, with half-Hann tapers "
    r"of length $p$ at both ends,"
    "\n"
    r"$$w=\min\left(0.8\,L\ln\frac{K}{K-1},\ 0.1\ \mathrm{s}\right),\qquad p=\frac{w}{5};$$"
    "\n"
    r"$w+p$ is then at most $0.96\,L\ln(K/(K-1))$, so no window reaches the next response, that of harmonic $k-1$, which lies "
    r"$L\ln(k/(k-1))$ later (H1 for $k=2$). Each window, zero-padded to the power of two of at least twice its "
    r"length and half the sample rate, gives a spectrum $H_k$, and the levels at $f_j=f_1\,2^{j/24}$ are"
    "\n"
    r"$$\mathrm{HD}_k(f)=\sqrt{\frac{P_k(kf)}{P_1(f)}},\qquad \mathrm{THD}(f)=\sqrt{\sum_k\mathrm{HD}_k^2(f)},$$"
    "\n"
    r"with $P_k(\nu)$ the mean of $|H_k|^2$ from $\nu\,2^{-1/48}$ to $\nu\,2^{1/48}$ (interpolated at $\nu$ where "
    r"that band holds fewer than two bins), and the sum over the harmonics read at $f$. A level is read only where "
    r"$\max\left(f_1e^{\tau/L},\,f_1+5/(w+p)\right)\le f\le f_2e^{-\tau/L}/k$, $\tau=0.02$ s being the sweep's "
    r"fades. So the 2nd harmonic at $f$ is the response at $2f$ in the window at H2 over the linear response at $f$ "
    r"in the window at H1. These levels make the Distortion plot (the 2nd to the 4th harmonic, and the THD over all "
    r"read), its readout and Save harm.; with the input filter on, each is multiplied by $|F(f)|/|F(kf)|$, $F$ being "
    r"the filter's response. The window at H1 serves only as their reference: the Magnitude and Phase plots come "
    r"from the Impulse gate, wherever it is set. The noise floor of each level is the same reading of a window as "
    r"long that ends where the Decay tail ends, where no response lies. A harmonic whose window would start before "
    r"the first sample kept is cut, read nowhere, and the Distortion plot's note names it."
)

EDITS = [
    (r"plot; they show for a complete Logarithmic sweep only. Time runs to the right, as the axis's title Time (ms) → "
     r"says (µs or s at other spans), so the harmonics lie left of H1, earlier, at negative times.",
     r"plot; they show for a complete Logarithmic sweep only (how they are found and used: below). Time runs to the "
     r"right, as the axis's ends say, ← earlier at the left and later → at the right (its unit, ms, µs or s, in its "
     r"title), so the harmonics lie left of H1, earlier, at negative times unless the path's delay exceeds "
     r"$L\ln2$."),
    (r"its gated response (Impulse gate) is divided by the filter's response." + '"""',
     r"its gated response (Impulse gate) is divided by the filter's response." + FOUND_USED + '"""'),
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
