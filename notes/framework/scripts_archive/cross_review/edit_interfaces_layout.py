"""One-off edit after the review of the cross-spectrum (framework_plan.md, Section 101): interfaces.md, Section 11.2's
equivalent count with the overlap, and Section 30.1's correlation forms (Hann frames of their own, the plain form's
normalisation by the frame energies, the phase transform not divided); and the comment on equivalent_segments in
engine/src/results_layout.h.

Argument: the repository root.
"""
import os
import sys

ROOT = sys.argv[1]


def edit(rel, pairs):
    p = os.path.join(ROOT, rel)
    t = open(p, encoding="utf-8", newline="").read()
    crlf = "\r\n" in t
    t = t.replace("\r\n", "\n")
    for old, new in pairs:
        if t.count(old) != 1:
            sys.exit(f"{rel}: expected one of {old[:70]!r}, found {t.count(old)}")
        t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    open(p, "w", encoding="utf-8", newline="").write(t)
    print("edited", rel)


edit("notes/framework/interfaces.md", [
    ("The equivalent count $1/q$ starts at $N$ and approaches $2N-1$. This estimate omits correlations due to overlap.\n",
     "The equivalent count $1/q$ starts at $N$ and approaches $2N-1$. With overlap, two segments $s$ samples apart count\n"
     "by $\\rho(s) = \\mathrm{OC}(s)^2$, the square of the window's overlap correlation at that distance, so that\n"
     "$q = \\sum_m \\sum_l v_m v_l\\, \\rho(t_l - t_m)$ over the weights $v$ and the first samples $t$ of the segments in\n"
     "the average, kept as each one enters (framework_plan.md, Sections 84.4 and 101.2); segments after a break, the\n"
     "vector average's triggered ones among them, count independent of those before.\n"),
    ("channel $a$), divided by the window's circular autocorrelation clamped below at $10^{-3}$. Bins below $10^{-12}$ of the\n"
     "largest $|G_{ab}|$ are zeroed before the phase transform's inverse FFT.\n",
     "channel $a$). For both forms the pair's products and frame energies come from transforms of their own with the Hann\n"
     "window, whatever the spectrum's window (the spectrum's own transforms when its window is Hann; framework_plan.md,\n"
     "Section 101.3). The plain form is normalised by the two channels' frame energies, averaged with the products'\n"
     "weights in every mode (Section 101.1), and divided by Hann's circular autocorrelation clamped below at $10^{-3}$;\n"
     "the phase transform is not divided. Bins below $10^{-12}$ of the largest $|G_{ab}|$ are zeroed before the phase\n"
     "transform's inverse FFT.\n"),
])

edit("engine/src/results_layout.h", [
    ("double equivalent_segments; // spectrum: the equivalent count of averaged segments (2N - 1 for a settled exponential)",
     "double equivalent_segments; // spectrum: what the average is worth in independent segments, overlap counted\n"
     "                                // (2N - 1 for a settled exponential without overlap; framework_plan.md, Section 101.2)"),
])
