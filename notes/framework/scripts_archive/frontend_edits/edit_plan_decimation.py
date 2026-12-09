"""framework_plan.md, Section 26: a proper decimation for the lock-in (K means over the D frames before each output,
Eqs. 55 and 56), its delay against the sections' own, why a FIR is not needed there, the value that the feedback
controller reads at each render block, the synchronous mean rounded to whole frames, a fourth row in Table 47, new
rows in Table 49 and Figure 48's caption. Section 27's Eqs. (55) to (64) become (57) to (66), with their citations in
the plan and the one in interfaces.md. The README rows of the check runner, the figure and this script.

Run from the repository root. Without arguments it edits the files in the working tree. With --index it also writes
the same edits, applied to the files of HEAD (expected below), into the index, so that a commit takes only these
edits while other uncommitted work in the same files stays in the working tree. Keeps CRLF.
"""
import pathlib
import re
import subprocess
import sys

HEAD_EXPECT = "858b8a5"
PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"
README = "notes/framework/scripts_archive/README.md"


def once(t, old, new):
    n = t.count(old)
    assert n == 1, f"expected one occurrence, found {n}: {old[:80]!r}"
    return t.replace(old, new)


def renumber_27(t):
    """Section 27's equations (55) to (64) become (57) to (66): tags and citations, from its heading to References."""
    a = t.index("## 27. A digital filter ahead of the measurements")
    b = t.index("\n## References")
    before = t[:a]
    assert not re.search(r"(\\tag\{|Eq\. \(|Eq\. )(5[5-9]|6[0-4])(?=[)},;\s])", before), "a citation before Section 27"
    pat = re.compile(r"(\\tag\{|Eq\. \(|Eq\. )(5[5-9]|6[0-4])(?=[)},;\s])")
    body, n = pat.subn(lambda m: m.group(1) + str(int(m.group(2)) + 2), t[a:b])
    print(f"  Section 27: {n} tags and citations renumbered")
    return before + body + t[b:], n


ROUNDING = r"""The engine makes the mean a whole number of frames, $L = \mathrm{round}(m f_s/f_d)$ for $m$ periods of the
demodulation frequency $f_d = h f_r$ (`engine/src/lockin.cpp`, line 151), so its zero falls exactly on $2 f_d$ only
when $m f_s/f_d$ is a whole number. Otherwise $L f_d/f_s = m + \epsilon$ with $|\epsilon| \leq f_d/(2 f_s)$. The mean
of $L$ frames has the response $|\sin(\pi g L/f_s)|/(L\,|\sin(\pi g/f_s)|)$ at an offset $g$; at $g = 2 f_d$ its
numerator is $|\sin(2\pi(m + \epsilon))| = |\sin 2\pi\epsilon|$, so it leaves the fraction
$|\sin 2\pi\epsilon|/(L\,|\sin(2\pi f_d/f_s)|)$ of the $2f$ term. At the largest $\epsilon$ the numerator is
$\sin(\pi f_d/f_s)$ and the denominator $2L \sin(\pi f_d/f_s) \cos(\pi f_d/f_s)$, so the fraction is at most
$1/(2L\cos(\pi f_d/f_s)) \approx 1/(2L)$. A mean over 0.1 s at 48 kHz, $L \approx 4800$, leaves at most
$1/(2 \times 4800) = 1.04 \times 10^{-4}$, or $-79.6$ dB; the short means of the feedback path below are where the
rounding matters (check 12)."""

BLOCK = r"""**A proper decimation costs little and removes what lands on 0 Hz.** Picking keeps, at full size, whatever the filter
left at the offsets $k f_\mathrm{out}$, and these are exactly the offsets that land on 0 Hz (Eq. 50). A decimating
filter puts zeros there instead. The simplest is the mean over the $D$ frames before each output: a running sum per
demodulator, read and cleared at each output, an integrate-and-dump stage. $K$ such means in cascade form a cascaded
integrator-comb (CIC) decimator of order $K$. Summing the geometric series of one mean and raising it to the power
$K$ gives the response at an offset $g$:

$$
H_K(g) = \left[\frac{1}{D} \sum_{j=0}^{D-1} e^{-i 2\pi g j/f_s}\right]^K
= e^{-i 2\pi g \tau_K} \left[\frac{\sin(\pi g/f_\mathrm{out})}{D \sin(\pi g/(D f_\mathrm{out}))}\right]^K, \tag{55}
$$

where $D/f_s = 1/f_\mathrm{out}$ was used and $\tau_K$ is the delay of Eq. (56). It has zeros of order $K$ at every
$g = k f_\mathrm{out}$, $k = \pm 1, \pm 2, \ldots$, and a gain of exactly 1 at $g = 0$. Near a zero, at
$g = k f_\mathrm{out} + \delta$ and for $D \gg 1$, the denominator is about $\pi (k + \delta/f_\mathrm{out})$, so
$|H_K| \approx |\sin(\pi \delta/f_\mathrm{out})/(\pi (k + \delta/f_\mathrm{out}))|^K \approx (|\delta|/(k f_\mathrm{out}))^K$.
A residue that picking would leave as a wobble at $\delta$ is reduced by that factor, on top of the filter's own
$|H(g)|$. The wobbles that matter are those slower than the statistics window, $|\delta| \lesssim 1/T_w$, and each
order of means multiplies them by at most about $1/(f_\mathrm{out} T_w)$: 40 dB per order at $f_\mathrm{out} = 100$
Hz and $T_w = 1$ s. Check 9 shows it with one section at the rule's limit for $f_\mathrm{out} = 100$ Hz and a line at
$f_r + 1.01 f_\mathrm{out}$, whose residue folds to 1 Hz: picking leaves $-46.1$ dB of the line, one mean $-86.2$ dB
and two means $-126.3$ dB, each as Eq. (55) times the section's response predicts, to within $2 \times 10^{-6}$ dB.
Figure 48 (a) draws both cascades.

**The delay of the means is small against the sections' own, and changes no reading.** Each mean weighs its frames
equally and symmetrically about its centre, so the phase of Eq. (55) is linear in $g$ and every frequency is delayed
alike, by

$$
\tau_K = \frac{K (D - 1)}{2 f_s} \approx \frac{K}{2 f_\mathrm{out}}. \tag{56}
$$

The $n$ sections delay a slow change by $n\tau$ (Section 24.1). At the rule's limit
$f_\mathrm{out} = (100^{2/n} - 1)^{1/2}/(\pi\tau)$, so one order of means adds the share
$\tau_1/(n\tau) \approx \pi/(2n\,(100^{2/n} - 1)^{1/2})$ of it: 1.5 % for one section, 7.8 % for two, 11 % for three
and 13 % for four (check 11, with $D = 48$; the factor $(D - 1)/D$ and the digital sections' delay, half a frame
shorter per section, make the small differences from the formula). Two orders add twice that, and an output rate
above the rule's limit adds less, since $\tau_K$ falls as $1/f_\mathrm{out}$. For the outputs that are measured ($X$,
$Y$, $R$, $\theta$, the strip chart, the statistics and the history) a delay changes no value, only how late each
value follows a change at the input. What the means change is the response to a change, and command 50 must report
it: the settling time grows by at most $K(D - 1)/f_s$, the length of the cascade, after which the means span only
settled values; and the noise bandwidth falls a little, since the means also cut the tail of the sections' response:
by 1.0 % with one mean and 1.4 % with two for one section at the rule's limit, and by 1.8 % and 3.4 % for four
sections (check 11). The droop of Eq. (55), $-0.40$ dB per order at $f_\mathrm{out}/6$, the corner of four sections
at the rule's limit, affects only those changes, never a steady reading, since the means pass 0 Hz with a gain of
exactly 1.

A finite-impulse-response filter like the one a zoom spectrum needs (Eq. 54) is not needed here and would cost more
delay. By the rate rule the lock-in's band, from 0 Hz to the sections' corner, lies well inside $f_\mathrm{out}/2$;
what folds elsewhere in that band is a ripple that the mean over $T_w$ removes, and only what lands on or near 0 Hz
biases a reading, which is where the means put their zeros. The 67-tap filter of check 8 alone delays by
$(67 - 1)/2 = 33$ samples at $2 f_\mathrm{out}$, that is $16.5/f_\mathrm{out}$, before its earlier halving stages are
counted, against $1/(2 f_\mathrm{out})$ per order of means.

**The value that the feedback controller reads is picked as well.** In the feedback design of Section 24.2 the
controller reads the fast demodulator's newest output each time the render thread fills a block of the output, every
$N_b$ frames: $N_b = 480$ for the 10 ms buffer of Section 24.1, a read rate $f_b = f_s/N_b = 100$ Hz at 48 kHz. The
read keeps one value in $N_b$, a decimation by picking, and the fast demodulator's one or two sections are chosen for
a short delay, not for rejection. In the example of Section 24.1, two sections of $\tau = 0.5$ ms at $f_r = 1$ kHz
attenuate the $2 f_r$ term by only 32.1 dB, and $2 f_r = 2\ \mathrm{kHz} = 20 f_b$ lands on 0 Hz. The controller then
reads $Z$ with a constant error of $|H(2 f_r)| = 0.0248$ of the signal (check 10, which reproduces the digital
response to $4 \times 10^{-14}$): up to 2.5 % in amplitude, or $\arcsin 0.0248$, 1.42°, in phase, at an angle set by
the signal's own phase. A loop that holds $Y$ at zero or $R$ at a set value then holds a shifted point, and no loop
gain removes the shift. When $2 f_r$ is not a multiple of $f_b$, the error becomes a wobble at the folded offset,
which the loop follows wherever it is slower than the loop's bandwidth: about 1 Hz for the loops measured on this
computer and about 10 Hz for the short loops of Section 24.1.

Two decimations remove it, at very different costs in delay. The mean over the block before each read, Eq. (55) with
$D = N_b$ and $K = 1$, nulls every multiple of $f_b$ (check 10: below $10^{-13}$), but by Eq. (56) it delays by
$(480 - 1)/(2 \times 48\,000\ \mathrm{Hz}) = 4.99$ ms: 3.7 % of the 134.5 ms loop measured in exclusive event-driven
mode, 38 % of the 13.0 ms loop of an interface whose $T_q + T_x$ is 10 ms (Section 24.1), and more than twice the
2.0 ms that running the demodulator in the capture thread saves. A mean over one period of the demodulation
frequency, $L = f_s/f_d$ frames, puts its zeros at every multiple of $f_d$ instead, so it removes the $2f$ term and
every harmonic of the reference before the read, wherever the reads fall; its delay is
$(48 - 1)/(2 \times 48\,000\ \mathrm{Hz}) = 0.49$ ms at 1 kHz. Followed by one section of 0.5 ms, it removes the $2f$
term entirely (check 10: below $10^{-13}$) with a delay of $0.49 + 0.5 = 0.99$ ms, where two sections delay by 1.0 ms
and leave the term 32.1 dB down. Like the synchronous mean above, the one-period mean is exact only when $f_s/f_d$ is
a whole number: at 1003 Hz, with $L = 48$ and $\epsilon = 0.003$, it leaves $-50.5$ dB, and at worst, near 1010.5 Hz,
where a period of 47.5 frames rounds to 48, $-39.6$ dB (check 12), still 7.5 dB below what two sections leave. After
the one-period mean, lines that are not harmonics of the reference still fold at the read rate, with the attenuation
of the one section that remains."""

ROW47 = ("| The feedback controller's read | The fast demodulator's one or two first-order sections (software; the user "
         "sets them), then the newest value taken each time the render thread fills a block (software, fixed by the "
         "block length) | The actuator value that the controller computes (Section 24.2) | None beyond the sections: "
         "32.1 dB at $2 f_r$ in the example of Section 24.1 |\n")

ROW49_MEANS = ("| | Means over the $D$ frames before each output, $K = 1$ or 2 in cascade (Eq. 55): one running sum per "
               "demodulator and order | Every residue at a whole multiple of $f_\\mathrm{out}$ is nulled (check 1: below "
               "$10^{-12}$), and one at $\\delta$ from it is reduced by about $(\\lvert \\delta \\rvert/f_\\mathrm{out})^K$ "
               "more: 40 dB per order for a 1 Hz wobble at 100 Hz (check 9). The delay grows by Eq. (56), per order 1.5 % "
               "of the sections' own for one section and 13 % for four at the rule's limit; the noise bandwidth falls by "
               "1.0 to 3.4 % and the settling time grows by at most $K(D - 1)/f_s$, which command 50 must include; a "
               "steady reading has no droop |")

ROWS49_FEEDBACK = (
    "| What the feedback controller reads | The fast demodulator's newest value at each render block (as built) | The "
    "$2f$ term lands on 0 Hz whenever $2 f_d$ is a multiple of the read rate: an error of 2.5 % of the signal, up to "
    "1.42° in phase, with two sections of 0.5 ms at 1 kHz and blocks of 10 ms (check 10) |\n"
    "| | The mean over the block before each read | Every multiple of the read rate is nulled; 4.99 ms more delay with "
    "blocks of 10 ms at 48 kHz, 3.7 % of a 134.5 ms loop and 38 % of a 13.0 ms loop |\n"
    "| | A mean over one period of $f_d$ in the fast demodulator, with one section after it | The $2f$ term and the "
    "reference's harmonics are removed wherever the reads fall, at 0.99 ms in all, as with two sections of 0.5 ms; "
    "exact when $f_s/f_d$ is a whole number, otherwise at least 39.6 dB down (check 12); other lines still fold at the "
    "read rate |\n")


def edit_plan(t):
    t, n = renumber_27(t)
    t = once(t,
             "does and what it cannot do, bounds its effect on the lock-in as built, states what a zoom spectrum needs, "
             "and lists\nthe choices. `scripts_archive/lockin_alias_checks.py` checks every number: it copies the "
             "lock-in's filter and\ndecimation from `engine/src/lockin.cpp` and runs 24 checks, whose output is in\n",
             "does and what it cannot do, bounds its effect on the lock-in as built, states what a zoom spectrum needs, "
             "derives a\nproper decimation for the lock-in and its delay, also for the value that the feedback "
             "controller reads, and lists the\nchoices. `scripts_archive/lockin_alias_checks.py` checks every number: "
             "it copies the lock-in's filter and decimation\nfrom `engine/src/lockin.cpp` and runs 55 checks, whose "
             "output is in\n")
    t = once(t, "**Three stages filter before fewer values are kept.**", "**Four stages filter before fewer values are kept.**")
    t = once(t, "| A zoom spectrum, proposed |", ROW47 + "| A zoom spectrum, proposed |")
    t = once(t, "a zero at every multiple of $1/T$; since $T$ holds whole periods of $h f_r$",
             "a zero at every multiple of $1/T$; when $T$ holds whole periods of $h f_r$")
    t = once(t, "holds only at that one frequency.\n\n", "holds only at that one frequency.\n\n" + ROUNDING + "\n\n")
    t = once(t,
             "$T = 2.5/f_\\mathrm{out}$, and one section with the $D$ values before each output averaged. Dotted: the "
             "offsets that\nland on 0 Hz after decimation; the dot marks the rule, 40 dB down at half the output rate. "
             "(b) What a zoom spectrum\n",
             "$T = 2.5/f_\\mathrm{out}$, and one section followed by one and by two means over the $D$ frames before "
             "each output\n($K = 1$ and 2 in Eq. 55). Dotted: the offsets that land on 0 Hz after decimation; the dot "
             "marks the rule, 40 dB down\nat half the output rate. (b) What a zoom spectrum\n")
    t = once(t, "\n\n**What can be chosen.** Table 49", "\n\n" + BLOCK + "\n\n**What can be chosen.** Table 49")
    start = t.index("| | Average the $D$ values before each output: a running sum per demodulator")
    end = t.index("\n", start)
    assert t.count("| | Average the $D$ values before each output") == 1
    t = t[:start] + ROW49_MEANS + t[end:]
    t = once(t, "| A zoom spectrum | An FFT of the lock-in's output stream |",
             ROWS49_FEEDBACK + "| A zoom spectrum | An FFT of the lock-in's output stream |")
    return t, n


def edit_iface(t):
    return once(t, "(plan, Eq. 64)", "(plan, Eq. 66)")


def edit_readme(t):
    t = once(t,
             "| `fig_alias.py` | The lock-in's filters at the limit of its rate rule with the offsets that land on 0 Hz "
             "after decimation,",
             "| `fig_alias.py` | The lock-in's filters at the limit of its rate rule (one and four first-order sections, a "
             "synchronous mean, and one section followed by one and two means over the D frames before each output) "
             "with the offsets that land on 0 Hz after decimation,")
    t = once(t, "the synchronous mean's sidelobe, and a FIR for a zoom. |",
             "the synchronous mean's sidelobe, a FIR for a zoom, K means over the D frames (a CIC decimator) with their "
             "delay and noise bandwidth, the value that the feedback controller reads at each render block with a block "
             "mean and a one-period mean, and the synchronous mean rounded to whole frames. |")
    row = t.index("| `reflow_sec26.py` |")
    end = t.index("\n", row) + 1
    new = ("| `edit_plan_decimation.py` | `../framework_plan.md`: Section 26, a proper decimation for the lock-in (Eqs. "
           "55 and 56) and its delay, the value that the feedback controller reads, the synchronous mean rounded to "
           "whole frames, Tables 47 and 49 and Figure 48's caption; Section 27's Eqs. 55 to 64 renumbered 57 to 66, "
           "with the one citation in `../interfaces.md`; this README's rows. Argument `--index`: the same edits on "
           "HEAD's files, written to the index. | Historical |\n")
    return t[:end] + new + t[end:]


EDITS = {PLAN: edit_plan, IFACE: edit_iface, README: edit_readme}


def apply(raw):
    crlf = b"\r\n" in raw
    return raw.decode("utf-8").replace("\r\n", "\n"), crlf


def back(t, crlf):
    return (t.replace("\n", "\r\n") if crlf else t).encode("utf-8")


def run(cmd, data=None):
    return subprocess.run(cmd, input=data, capture_output=True, check=True).stdout


def main():
    index = "--index" in sys.argv[1:]
    if index:
        head = run(["git", "rev-parse", "--short=7", "HEAD"]).decode().strip()
        assert head == HEAD_EXPECT, f"HEAD is {head}, not {HEAD_EXPECT}"
        assert run(["git", "diff", "--cached", "--name-only"]).strip() == b"", "the index holds staged changes"
    for path, fn in EDITS.items():
        p = pathlib.Path(path)
        raw = p.read_bytes()
        t, crlf = apply(raw)
        out = fn(t)
        out = out[0] if isinstance(out, tuple) else out
        assert p.read_bytes() == raw, f"{path} changed while it was edited"
        p.write_bytes(back(out, crlf))
        print(f"working tree: {path} edited")
        if index:
            hraw = run(["git", "show", f"HEAD:{path}"])
            ht, hcrlf = apply(hraw)
            hout = fn(ht)
            hout = hout[0] if isinstance(hout, tuple) else hout
            sha = run(["git", "hash-object", "-w", "--stdin"], back(hout, hcrlf)).decode().strip()
            mode = run(["git", "ls-files", "-s", path]).decode().split()[0]
            run(["git", "update-index", "--cacheinfo", f"{mode},{sha},{path}"])
            print(f"index: {path} from HEAD with the edits, {sha[:12]}")


if __name__ == "__main__":
    main()
