"""The dwell worked out for each point on the Impedance page (the user: "this should also apply for impedance
measurement, verify"):
- impedance_plan.md: Section 9.7 (Eqs. 33 to 35, Figure 15) before Section 10;
- interfaces.md Section 13.1: the impedance sweeps' dwell per point; and the paragraph of Section 26.3 that the Sweeps
  edits left with lines over 120 columns, rewrapped;
- framework_plan.md: 90.1's Impedance bullet points to the check, and 90.6's engine bullet gains the run with a
  reference input.
The numbers are those fig_impedance_dwell.py prints and those the engine's checks print.
Usage: python notes_impedance_dwell.py <repository root> <largest THD, dBc> <dsp_checks count>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
THD = sys.argv[2]
DSP_COUNT = sys.argv[3]


def load(rel):
    raw = (root / rel).read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    return raw.decode("utf-8").replace("\r\n", "\n"), crlf


def save(rel, s, crlf):
    (root / rel).write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, "written;", "CRLF" if crlf else "LF")


def once(s, old, new):
    if s.count(old) != 1:
        raise SystemExit(f"{s.count(old)} occurrences of {old[:70]!r}")
    return s.replace(old, new)


def words(text):
    """The words of a paragraph, an inline math span or a code span kept whole however many spaces it holds."""
    out, cur = [], None
    for w in text.split():
        cur = w if cur is None else cur + " " + w
        if cur.count("$") % 2 == 0 and cur.count("`") % 2 == 0:
            out.append(cur)
            cur = None
    if cur is not None:
        out.append(cur)
    return out


def wrap(text, first, rest, width=120):
    lines, line = [], first
    for w in words(text):
        candidate = (line + " " + w) if line.strip() else line + w
        if len(candidate) > width and line.strip():
            lines.append(line)
            line = rest + w
        else:
            line = candidate
    lines.append(line)
    return "\n".join(lines)


def rewrap_from(s, line_anchor, indent):
    """Rewrap from the start of the line that holds `line_anchor` to the end of its paragraph or list item, each line
    beginning with `indent`; the lines before it stay as they were."""
    i = s.index(line_anchor)
    start = s.rfind("\n", 0, i) + 1
    ends = [e for e in (s.find("\n\n", i), s.find("\n- ", i)) if e != -1]
    end = min(ends)
    return s[:start] + wrap(s[start:end], indent, indent) + s[end:]


# ---- impedance_plan.md, Section 9.7 ----
SECTION = r"""### 9.7 Each point dwells by its own frequency, as on the FRA page

The FRA's stepped sine now works out each point's dwell from that point's own frequency (framework_plan.md, Section
90). The user asked that this apply to the impedance measurement too, and that it be verified. It does, with no change
to this page or its gateway service, because the engine applies the rule to every stepped-sine run, whichever page
starts it. This section gives the path, what the rule changes for the page's default sweep, and the checks.

**The sweeps take the rule through the shared command.** Every sweep this page runs, the device's and those of the
thru, the open, the short and the load, is started by `measure` in `gateway/src/impedance.cpp` with command 70, the
FRA's stepped sine. It passes the Sweep panel's Start, Stop, Log-spaced points, Settle and Minimum dwell, $U_2$ as the
response, $U_1$ as the reference input, and normalization off. The engine works out the steps from those arguments
alone (`prepare_steps`, `engine/src/fra_run.cpp`), so point $k$ of an impedance sweep dwells

$$
T_k = \max\!\left(T_\mathrm{min},\ \frac{16}{f_k}\right), \tag{33}
$$

with $T_\mathrm{min}$ the Minimum dwell and $f_k$ the point's frequency (framework_plan.md, Eq. 335). With a reference
input the engine reads each step's window on both inputs over that step's own dwell, for $H_1$, $H_2$, the coherence's
four segments and the SNR. The spot reading is not a sweep: it reads one frequency with the lock-in's demodulators and
its own time constant, so the rule does not concern it. The settings recorded with a calibration step and a set, and
the comparison that marks a step measured with settings other than the present ones (`differs`), leave the dwell out,
so nothing there assumed one dwell per run. The page shows no dwell: its result bar gives the run, the points and the
time, and the Sweep panel's message the steps ("Measuring the device: 31 steps."). The FRA page's result line, by
contrast, gives "240 ms/point", or the range where the dwells differ.

**The default sweep takes less than half the time.** The page's default sweep runs from 20 Hz to 20 kHz in 31 points,
with Settle 70 ms and Minimum dwell 240 ms. Before, every point dwelt 16 periods of the lowest frequency,
$16/20\ \mathrm{Hz} = 0.8$ s. Now Eq. (33) gives 0.8 s at 20 Hz, 0.635 s at 25.2 Hz, 0.505 s at 31.7 Hz, 0.401 s at
39.9 Hz, 0.318 s at 50.2 Hz and 0.253 s at 63.2 Hz, and 240 ms at the 25 points from 79.6 Hz up, those at or above
$16/0.24\ \mathrm{s} = 66.7$ Hz; the dwells add up to 8.913 s. A run lasts its prelude, the 0.35 s pilot and 0.10 s of
silence, plus per point the Settle, the 5 ms ramp, the 20 ms gap and the dwell (framework_plan.md, Eqs. 336 and 337),
so

$$
T_\mathrm{run,\,before} = 0.45\ \mathrm{s} + 31 \times (0.095\ \mathrm{s} + 0.8\ \mathrm{s}) = 28.20\ \mathrm{s},
$$

$$
T_\mathrm{run} = 0.45\ \mathrm{s} + 31 \times 0.095\ \mathrm{s} + 8.913\ \mathrm{s} = 12.31\ \mathrm{s}.
$$

A full calibration with the device's sweep is five such runs, the thru, the open, the short, the load and the device:
$5 \times 28.20 = 141.0$ s before and $5 \times 12.31 = 61.6$ s now.

**The noise budget of Section 6 now holds as written.** Eq. (19) gives a point's noise bandwidth from its dwell, the
stepped sine's four Hann windows of a quarter of it each. With each point's own dwell,

$$
B_k = \frac{1.5}{T_k}, \tag{34}
$$

and Eq. (21)'s noise ratio becomes, with $e_n = 208\ \mathrm{nV/\sqrt{Hz}}$ (Eq. 20) and $|U_1| = 1$ V rms,

$$
\rho_k = \frac{e_n \sqrt{B_k}}{|U_1|}. \tag{35}
$$

Section 6 worked out Eq. (21) for the default dwell of 240 ms: $B = 6.25$ Hz and $\rho = 5.2 \times 10^{-7}$. Under the
rule before, the default sweep dwelt 0.8 s at every point, so its noise lay below that budget at every point:
$B = 1.5/0.8\ \mathrm{s} = 1.875$ Hz and
$\rho = 208\ \mathrm{nV/\sqrt{Hz}} \times \sqrt{1.875\ \mathrm{Hz}}\,/\,1\ \mathrm{V} = 2.85 \times 10^{-7}$. Now the 25
points at 240 ms have exactly Eq. (21)'s 6.25 Hz and $5.2 \times 10^{-7}$, and the six below 66.7 Hz lie between, from
$2.85 \times 10^{-7}$ at 20 Hz to $5.06 \times 10^{-7}$ at 63.2 Hz (Figure 15). A point's SNR changes by
$10 \log_{10}(T_k / 0.8\ \mathrm{s})$ dB, which is $10 \log_{10}(0.24/0.8) = -5.23$ dB at the 25 points at 240 ms.
Section 6's conclusion stands, since it was drawn at $\rho = 5.2 \times 10^{-7}$: noise stays far below the other terms
over four decades of $|Z|/R$. Setting the Minimum dwell to 800 ms gives every point the lower noise of before, in the
time of before.

![Figure 15](figures/impedance_dwell.png)

*Figure 15. The noise ratio $\rho_k$ of Eq. (35) at each point of the page's default sweep (20 Hz to 20 kHz, 31 points,
Minimum dwell 240 ms; $e_n = 208\ \mathrm{nV/\sqrt{Hz}}$, $|U_1| = 1$ V): before, every point dwelt 0.8 s, 16 periods
of 20 Hz; now each dwells by Eq. (33). From `scripts_archive/fig_impedance_dwell.py`.*

**What was checked.**

- **The engine.** "FRA dwell per point" in `engine/diagnostics/dsp_checks.cpp` plays, after the run with one input of
  framework_plan.md Section 90.6, the same run with a reference input, as this page runs its sweeps. It goes through
  the loop of a device of gain 0.5 and a delay of 137 frames, from 20 Hz to 2 kHz in 5 points with Minimum dwell
  240 ms, so that 20 Hz dwells 0.8 s, 63.2 Hz 0.253 s and the three others 240 ms.
  - $H_1$ is 0.5 within $7.1 \times 10^{-8}$ dB and 0° at every point, and the coherence is 1.
  - Both inputs carry the same signal, so $H_1$ and the coherence would come out right on any window. The THD, which
    reads the response against the step's generated tone, was read at all 5 points and is at most @THD@ dBc, so each
    window held its own tone at full level.
  - The result gives 0.24 s and 0.8 s as the shortest and longest dwell, and the output ends where the dwells put it.
  - All @DSP@ checks pass.
- **The gateway.** `gateway/checks/impedance_check.cpp` compares each command the impedance service sends with its
  reference. Every sweep sends command 70 with the Minimum dwell, 0.24 s, as its fifth argument, $U_2$ (input 2) as the
  response and $U_1$ (input 1) as the reference. The per-point rule leaves that unchanged, and all 2136 checks pass.
- **The tip.** The "At the cursor" tip now says that the window lasts the Minimum dwell or 16 periods of the step's
  own frequency, no longer of Start (Hz). `impedance_page_check.js` passes.
- **Not tried live:** a sweep of the fixture on the device.

"""
SECTION = SECTION.replace("@THD@", THD).replace("@DSP@", DSP_COUNT)

s, crlf = load("notes/framework/impedance_plan.md")
if "### 9.7" in s:
    raise SystemExit("impedance_plan.md has a Section 9.7 already")
s = once(s, "## 10. Decisions\n", SECTION + "## 10. Decisions\n")
save("notes/framework/impedance_plan.md", s, crlf)

# ---- interfaces.md ----
s, crlf = load("notes/framework/interfaces.md")
s = once(s, "normalization off, so that $H_1 = U_2/U_1$. The gateway polls",
         "normalization off, so that $H_1 = U_2/U_1$. Each point dwells the Minimum dwell or 16 periods of its own "
         "frequency, whichever is longer (Section 13; framework_plan.md, Section 90; impedance_plan.md, Section 9.7). "
         "The gateway polls")
s = rewrap_from(s, "with $U_1$ as the reference, $U_2$ as the response and normalization off", "  ")
s = rewrap_from(s, "measurement band or a twin tone outside $f_\\mathrm{lo}$", "")
save("notes/framework/interfaces.md", s, crlf)

# ---- framework_plan.md ----
s, crlf = load("notes/framework/framework_plan.md")
s = once(s, "- The Impedance page sends the same command (code 70) as the FRA page, so its runs take the per-point rule too.",
         "- The Impedance page sends the same command (code 70) as the FRA page, so its runs take the per-point rule too\n"
         "  (checked in impedance_plan.md, Section 9.7).")
s = once(s, """  point, the run would last until frame 236400. All 750 checks pass.""",
         """  point, the run would last until frame 236400. The same run with a reference input, as the Impedance page runs
  its sweeps, gives $H_1 = 0.5$ within $7.1 \\times 10^{-8}$ dB and 0° and a coherence of 1 at every point, the THD
  read at all 5 points (at most """ + THD + """ dBc, each window on its own tone), the same dwells and the same end
  (impedance_plan.md, Section 9.7). All """ + DSP_COUNT + """ checks pass.""")
save("notes/framework/framework_plan.md", s, crlf)
