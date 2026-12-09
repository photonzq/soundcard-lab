"""framework_plan.md: Sections 24.2 and 26 brought to the built lock-in (K means over the D frames before each output; a
one-period mean and one section as the fast demodulators' second setting, interfaces.md Section 16.7). Section 26's
analysis of picking is framed as such, Tables 47 and 49 describe what is built. Hash-guarded; keeps CRLF. Run from the
repository root.
"""
import hashlib
import pathlib

P = pathlib.Path("notes/framework/framework_plan.md")
EXPECT = "3c079a963b3f4d8d"


def once(t, old, new):
    n = t.count(old)
    assert n == 1, f"expected one occurrence, found {n}: {old[:80]!r}"
    return t.replace(old, new)


def edit(t):
    t = once(t,
             "is converted twice. A fast demodulator is the bank's demodulator with one or two poles, no statistics and "
             "no ratio;\n",
             "is converted twice. A fast demodulator is the bank's demodulator with one pole, or a mean over one period "
             "of its\nfrequency and one pole (Section 26), no statistics and no ratio;\n")
    t = once(t,
             "in the lock-in alike. This section lists where the program filters before it keeps fewer values, derives "
             "what folding\ndoes and what it cannot do, bounds its effect on the lock-in as built, states what a zoom "
             "spectrum needs, derives a\nproper decimation for the lock-in and its delay, also for the value that the "
             "feedback controller reads, and lists the\nchoices.",
             "in the lock-in alike. This section lists where the program filters before it keeps fewer values, derives "
             "what folding\ndoes and what it cannot do, bounds what keeping the filter's value at every $D$-th frame "
             "(picking) would cost the\nlock-in, states what a zoom spectrum needs, derives the decimation that the "
             "lock-in uses instead, $K$ means over the\n$D$ frames before each output, with its delay, does the same for "
             "the value that the feedback controller reads, and\nlists the choices.")
    t = once(t,
             "then one value in $D$ kept (software, fixed) | $X$, $Y$, $R$, $\\theta$, the strip chart and the statistics "
             "| The rate rule: at least 40 dB down at half the output rate (interface note, Section 16.1) |",
             "then $K = 1$ or 2 means over the $D$ frames before each output (software; the user sets $K$, 2 by default) "
             "| $X$, $Y$, $R$, $\\theta$, the strip chart and the statistics | The rate rule, at least 40 dB down at half "
             "the output rate (interface note, Section 16.1), and the means' zeros of order $K$ at every multiple of the "
             "output rate (Eq. 55) |")
    t = once(t,
             "| The feedback controller's read | The fast demodulator's one or two first-order sections (software; the "
             "user sets them),",
             "| The feedback controller's read | The fast demodulator's one first-order section, or a mean over one "
             "period of $f_d$ and one section (software; the user sets them),")
    t = once(t, "| None beyond the sections: 32.1 dB at $2 f_r$ in the example of Section 24.1 |",
             "| With the one-period mean, its zeros at $2 f_d$ and at every harmonic of $f_d$; with one section, none "
             "beyond it |")
    t = once(t,
             "**For the lock-in, only lines that land on or near 0 Hz matter.** The lock-in reports the mean of its "
             "outputs over the\n",
             "**For the lock-in, only lines that land on or near 0 Hz matter.** Up to the zoom spectrum, this section "
             "takes picking,\nthe simplest decimation, which keeps the filter's value at every $D$-th frame; the means "
             "that the lock-in takes\ninstead are derived after it. The lock-in reports the mean of its outputs over the\n")
    t = once(t, "measures an error of 11.3 % of the line's rms amplitude (check 7). For the mean, the rule's 40 dB at half "
                "the rate\nholds only at that one frequency.\n",
             "measures an error of 11.3 % of the line's rms amplitude (check 7). For the mean, the rule's 40 dB at half "
             "the rate\nholds only at that one frequency. The means over the $D$ frames before each output put a zero at "
             "exactly that\noffset (Eq. 55).\n")
    t = once(t,
             "read keeps one value in $N_b$, a decimation by picking, and the fast demodulator's one or two sections are "
             "chosen for\na short delay, not for rejection.",
             "read keeps one value in $N_b$, a decimation by picking, and the fast demodulator's filter is chosen for a "
             "short\ndelay, not for rejection.")
    t = once(t, "of the one section that remains.\n",
             "of the one section that remains. The fast demodulators' second setting (poles 2) is this mean followed by "
             "one\nsection (interface note, Section 16.7).\n")
    t = once(t,
             "interface note specifies both (Section 16.7). They are not built yet; the lock-in's code belongs to its "
             "own line of\nwork (interface note, Section 1). The other choices are open.\n",
             "interface note specifies both and the engine's checks of them (Section 16.7); both are built, and the "
             "lock-in's code\nbelongs to its own line of work (interface note, Section 1). The other choices are open.\n")
    t = once(t, "*Table 49. Choices about folding; the two decided cases are marked.*",
             "*Table 49. Choices about folding; the two decided and built cases are marked.*")
    t = once(t, "| Pick the filter's value at every $D$-th frame (as built) |", "| Pick the filter's value at every $D$-th frame |")
    t = once(t, "one running sum per demodulator and order. Decided, with $K$ a setting",
             "one running sum per demodulator and order. Decided and built, with $K$ a setting")
    t = once(t, "| A non-harmonic line one output rate away can pass at about $-18$ dB |",
             "| With picking, a non-harmonic line one output rate away can pass at about $-18$ dB; the means before each "
             "output null it |")
    t = once(t, "| What the feedback controller reads | The fast demodulator's newest value at each render block (as built) |",
             "| What the feedback controller reads | The fast demodulator's newest value at each render block, after "
             "sections only |")
    t = once(t, "with two sections of 0.5 ms at 1 kHz and blocks of 10 ms (check 10) |",
             "with two sections of 0.5 ms at 1 kHz and blocks of 10 ms (check 10); the one-section setting leaves more |")
    t = once(t, "with one section after it. Decided, in place of the second section |",
             "with one section after it. Decided and built, in place of the second section (poles 2) |")
    return t


raw = P.read_bytes()
h = hashlib.sha256(raw).hexdigest()[:16]
assert h == EXPECT, f"framework_plan.md changed since it was read: {h}"
crlf = b"\r\n" in raw
out = edit(raw.decode("utf-8").replace("\r\n", "\n"))
out = out.replace("\n", "\r\n") if crlf else out
assert P.read_bytes() == raw, "framework_plan.md changed while it was edited"
P.write_bytes(out.encode("utf-8"))
print("framework_plan.md edited")
