"""framework_plan.md, Section 29.4 and Table 56: the second way to realise the compensation stated plainly as an IIR
equaliser filter, a cascade of peaking and shelving biquads whose settings the gateway chooses by least squares (no FIR), with its cost per frame, its resolution, its
phase and what it cannot do. Keeps the line endings. Run from the repository root."""
import pathlib

P = pathlib.Path("notes/framework/framework_plan.md")


def once(t, old, new):
    n = t.count(old)
    assert n == 1, f"expected one occurrence, found {n}: {old[:90]!r}"
    return t.replace(old, new)


OLD_PARA = ("these cases. The other way fits second-order sections to the curve and loads them into the input filter's "
            "existing\n64-bit sections: no new engine code and no block's lag, but a fit whose residual must be shown and "
            "that may not\nconverge for an arbitrary curve. Minimum phase corrects the phase of a minimum-phase response "
            "along with its\nmagnitude; a curve whose file gives a phase can instead be used as measured (Section 29.7).")

NEW_PARA = r"""these cases.

The other way needs no FIR at all: an IIR equaliser filter, a cascade of second-order IIR sections (biquads, two poles
and two zeros each) of the kinds a parametric equaliser uses, peaking sections and low and high shelves. The gateway
chooses each one's centre frequency, gain and width by least squares, so that the equaliser's digital response matches
the target $-20 \log_{10} |C_n(f)|$ on a log-frequency grid, and loads the result into the input filter's existing
64-bit sections of Section 27, which the engine already runs. Each biquad costs nine operations per frame, the five
multiplications and four additions of Eq. (60), so ten cost 90, with no block's lag, since every frame is filtered as
it arrives. Its resolution does not depend on a length: a shelf at 20 Hz costs as much at 192 kHz as one at 2 kHz,
where the FIR needs 32768 taps for 5.86 Hz, and the 64-bit coefficients keep such low corners exact (Section 27.4).
Peaking and shelving biquads have their zeros inside the unit circle as well as their poles, so the equaliser is
minimum phase, as the FIR is. What it cannot promise is accuracy for every curve: a smooth curve, such as a
microphone's or an interface's roll-off, needs a handful of biquads, a curve with fine ripple needs many, and the
least squares may stop short of the tolerance, so the gateway shows the equaliser's remaining error against the target
before it loads the biquads. Minimum phase, in either way, corrects the phase of a minimum-phase response along with
its magnitude. A curve whose file gives a phase can instead be used as measured, which only the FIR can do, since such
a phase is in general not minimum phase (Section 29.7)."""

OLD_ROWS = ("| How the engine realises the compensation | A minimum-phase FIR by partitioned convolution (suggested) | "
            "Follows any curve within $f_s/N$; new engine code; the filtered ring lags by one block (Eq. 81) |\n"
            "| | Fitted second-order sections in the input filter's stage | No new engine code and no lag; a fit "
            "residual to show; may not converge for some curves |")

NEW_ROWS = ("| How the engine realises the compensation | A minimum-phase FIR by partitioned convolution (suggested) | "
            "Follows any curve within $f_s/N$, and can use a file's own phase; new engine code; the filtered ring lags "
            "by one block (Eq. 81) |\n"
            "| | An IIR equaliser filter: peaking and shelving biquads whose settings the gateway chooses by least "
            "squares, run in the input filter's 64-bit stage | No new engine code, no lag, nine operations per "
            "biquad and frame at any resolution; minimum phase; its remaining error shown, since a curve with fine "
            "ripple needs many biquads or misses the tolerance |")


def edit(t):
    t = once(t, OLD_PARA, NEW_PARA)
    t = once(t, OLD_ROWS, NEW_ROWS)
    return t


raw = P.read_bytes()
crlf = b"\r\n" in raw
t = raw.decode("utf-8").replace("\r\n", "\n")
out = edit(t)
out = out.replace("\n", "\r\n") if crlf else out
assert P.read_bytes() == raw
P.write_bytes(out.encode("utf-8"))
print("framework_plan.md edited")
