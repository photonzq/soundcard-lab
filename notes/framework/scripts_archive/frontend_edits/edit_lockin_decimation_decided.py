"""The two decisions about the lock-in's decimation: interfaces.md gains Section 16.7 (K means over the D frames before
each output of the bank, K = 1 or 2 with 2 by default; the fast demodulator's two sections become a mean over one
period and one section) with pointers in Sections 16.1, 16.4, 16.6 and the gateway's lockin message; framework_plan.md
Section 26 marks the two decided cases in Table 49 and its paragraph. Hash-guarded; keeps CRLF. Run from the
repository root.
"""
import hashlib
import pathlib

PLAN = pathlib.Path("notes/framework/framework_plan.md")
IFACE = pathlib.Path("notes/framework/interfaces.md")
EXPECT = {PLAN: "0d3824ce2fa7c7e3", IFACE: "825b2e20731be07b"}


def once(t, old, new):
    n = t.count(old)
    assert n == 1, f"expected one occurrence, found {n}: {old[:80]!r}"
    return t.replace(old, new)


SEC167 = r"""### 16.7 Means before each output, and a one-period mean in the fast demodulators (decided, not built)

framework_plan.md, Section 26, shows two places where a value is kept and the ones between are dropped without a
filter that protects the kept one. The bank keeps each demodulator's filtered value at every $D$-th frame, so whatever
the filter left at an offset $k f_\mathrm{out}$ from the reference lands on 0 Hz and stays in $X$ and $Y$ as a
constant error; and the controller reads the newest fast output once per render block, which does the same at the
block rate. The user decided the two changes below; the lock-in's line of work builds them, with checks against the
plan's numbers.

**The bank: $K$ means over the $D$ frames before each output.** After each demodulator's low-pass filter (the sections
or the synchronous mean), each output is the mean of the filtered values over the $D$ frames that end at it ($K = 1$),
or the mean over $D$ frames of that mean taken at every frame, which weights the last $2D - 1$ frames as a triangle
($K = 2$). $K$ is one setting for the whole bank, like the output rate: 1 or 2, and 2 by default. The response is the
plan's Eq. (55): zeros of order $K$ at every multiple of the output rate and a gain of exactly 1 at 0 Hz, so a steady
reading is unchanged. The delay is $K(D - 1)/(2 f_s)$, the plan's Eq. (56); a client computes it from $D$ (command
50's `results[3]`), so it needs no field of its own. Each output keeps the index of its last frame, as now.

- The sums are fresh for each output and held in 64-bit floats (integrate and dump), not free-running integrators
  with combs, so that rounding cannot accumulate. For $K = 2$, with $S$ the plain sum of a block of $D$ frames and $P$
  the sum weighted by each frame's position $p = 0, \ldots, D - 1$ in the block, the output is
  $(D\,S_\mathrm{this} - P_\mathrm{this} + P_\mathrm{last})/D^2$, from this block and the one before (the plan's check 13).
- Command 50 gains `args[5]`, the bank's $K$ (1 or 2; 0 keeps the present value). A change of $K$, like a change of
  the rate, starts every demodulator's filter again. `results[0]` and `results[1]` include the means: the noise
  bandwidth is that of the filter's response times the square of Eq. (55), computed numerically (the plan's check 11
  finds it 1.0 to 3.4 % below the filter's own at the limit of the rate rule), and the settling time is that of the
  whole chain, at most the filter's own plus $K(D - 1)/f_s$. Snapshot column 12 and the settled flag follow them.
- The gateway's `lockin` message gains `means` (1 or 2, for the whole bank, used at the next `set`, like `rate`), kept
  in `state.lockin.means`; the page offers it beside the output rate.
- The rate rule of Section 16.1 stays as it is.

**The fast demodulators: a mean over one period, then one section.** The fast demodulator's setting of two sections
(command 56, poles 2) becomes a mean over one period of its demodulation frequency $f_d$ (the reference frequency
times the harmonic), $L = \mathrm{round}(f_s/f_d)$ frames, followed by one section of $\tau$; the setting of one
section stays. The mean's zeros fall on $2 f_d$ and on every harmonic of $f_d$, so the $2f$ term never reaches the
controller's read, wherever the reads fall. In the plan's example (1 kHz, blocks of 10 ms at 48 kHz) two sections of
0.5 ms leave an error of 2.5 % of the signal; the mean and one section leave none, at a delay of
$0.49 + 0.5 = 0.99$ ms against 1.0 ms. The mean is exact when $f_s/f_d$ is a whole number; otherwise it leaves at most
about $1/(2L)$ of the $2f$ term, $-39.6$ dB at 1 kHz and 48 kHz.

- When a tone that is the reference is retuned, by the controller or by a command, $L$ follows it. How the sum is
  formed again over the new $L$ without the capture thread waiting or allocating is for the build to settle; one way
  is a history of the mixed values sized for the lowest frequency that the controller's limits allow.
- `results[0]` and `results[1]` of command 56, snapshot rows 10 and 11 and the gateway's `fast` records keep their
  fields: the code stays 1 or 2 (column 11, `poles`), and the noise bandwidth and settling time are those of the new
  filter. The page names the two settings "one section" and "one-period mean and one section".

Checks to add, each printing value, reference, error and tolerance: a line at $f_r + f_\mathrm{out}$ leaves no
constant error with $K = 1$ and $K = 2$ (picking leaves $\lvert H(f_\mathrm{out}) \rvert$); a line whose residue folds
to 1 Hz at $f_\mathrm{out} = 100$ Hz is $-86.2$ and $-126.3$ dB down with one section at the rule's limit (the plan's
check 9); the noise bandwidths of check 11; a fast demodulator at 1 kHz read every 480 frames leaves no $2f$ error;
and at 1003 Hz, $L = 48$, the mean leaves $3.0 \times 10^{-3}$ of the $2f$ term (check 12).

"""


def edit_iface(t):
    t = once(t, "\n## 17. Windows' processing on a shared-mode input", "\n" + SEC167.rstrip("\n") +
             "\n\n## 17. Windows' processing on a shared-mode input")
    t = once(t,
             "| Low-pass filter | 1 to 4 cascaded first-order sections of time constant $\\tau$, or a mean over whole "
             "periods of the reference (the synchronous filter) |\n",
             "| Low-pass filter | 1 to 4 cascaded first-order sections of time constant $\\tau$, or a mean over whole "
             "periods of the reference (the synchronous filter) |\n"
             "| Means before each output | $K = 1$ or 2 means over the $D$ frames before each output, one setting for "
             "the bank, 2 by default (Section 16.7; decided, not built: the bank keeps every $D$-th value until then) |\n")
    t = once(t, "`args[3]` the bank's output rate asked for (Hz), `args[4]` statistics window (s) |",
             "`args[3]` the bank's output rate asked for (Hz), `args[4]` statistics window (s), `args[5]` the bank's "
             "number of means $K$ before each output (1 or 2; 0 keeps it; Section 16.7, not built) |")
    t = once(t, "`iargs[1]` = harmonic + 256 × poles (1 or 2);",
             "`iargs[1]` = harmonic + 256 × poles (1 or 2; 2 is to become a mean over one period and one section, "
             "Section 16.7, not built);")
    t = once(t, "`rate` (the bank's output rate asked for, Sa/s, used at the next `set`);",
             "`rate` (the bank's output rate asked for, Sa/s, used at the next `set`); `means` (the bank's $K$, 1 or 2, "
             "used at the next `set`; Section 16.7, not built);")
    return t


def edit_plan(t):
    t = once(t,
             "**What can be chosen.** Table 49 lists the choices with their consequences; none is made here. The "
             "lock-in's code\nbelongs to its own line of work (interface note, Section 1).\n",
             "**What can be chosen.** Table 49 lists the choices with their consequences. The user decided two of them: "
             "the lock-in's\noutputs take $K$ means over the $D$ frames before each output, with $K = 1$ or 2 as a "
             "setting of the bank and 2 by\ndefault, and the fast demodulator's two sections become a mean over one "
             "period of $f_d$ followed by one section. The\ninterface note specifies both (Section 16.7). They are not "
             "built yet; the lock-in's code belongs to its own line of\nwork (interface note, Section 1). The other "
             "choices are open.\n")
    t = once(t, "runs 55 checks", "runs 56 checks")
    t = once(t, "*Table 49. Choices about folding.*", "*Table 49. Choices about folding; the two decided cases are marked.*")
    t = once(t, "one running sum per demodulator and order |",
             "one running sum per demodulator and order. Decided, with $K$ a setting of the bank and 2 by default |")
    t = once(t, "| | A mean over one period of $f_d$ in the fast demodulator, with one section after it |",
             "| | A mean over one period of $f_d$ in the fast demodulator, with one section after it. Decided, in place "
             "of the second section |")
    return t


for p, fn in ((IFACE, edit_iface), (PLAN, edit_plan)):
    raw = p.read_bytes()
    h = hashlib.sha256(raw).hexdigest()[:16]
    assert h == EXPECT[p], f"{p} changed since it was read: {h}"
    crlf = b"\r\n" in raw
    t = raw.decode("utf-8").replace("\r\n", "\n")
    out = fn(t)
    out = out.replace("\n", "\r\n") if crlf else out
    assert p.read_bytes() == raw, f"{p} changed while it was edited"
    p.write_bytes(out.encode("utf-8"))
    print(f"{p} edited")
