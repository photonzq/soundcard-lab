r"""Notes of the J-test reading as built (branch jtest-reading): interfaces.md gains Section 18.1, the reading's settings,
its readout, the page and the checks; framework_plan.md gains Section 87.6, the user's choices among Table 208's
(Table 209), the noise term the checks showed Eq. (325) needs (Eq. 326, with its numbers) and what is not built; the
scripts' index gains the rows of the reading's scripts. Each anchor must be found once; line ends are kept as each file
has them; refuses to run twice. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
NOTES = root / "notes" / "framework"


def edit(path, pairs, guard):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    if guard in s:
        sys.exit(f"{path.name} already holds this text")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: anchor found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    path.write_bytes(s.encode("utf-8"))
    print(f"{path.name}: {len(pairs)} edits")


INTERFACES = r"""### 18.1 The J-test reading

The Measurements panel reads Dunn's J-test (framework_plan.md, Sections 48.3 and 87) in each channel's averaged
spectrum while the user has it on. It is off by default, and it does not check that the J-test plays: the pattern may
come from the Generator page or from another source, so the page asks for it and warns, and the gateway reads what the
spectrum holds.

**Settings.** The main page's `measure` settings carry two more fields, sent with the others in
`{type: "measure", ...}` and kept in the state:

| Field | Values | Default | Meaning |
|---|---|---|---|
| `jtest` | 0, 16, 24 | 0 | Off, or the word length of the pattern, which sets the lines' expected levels; any other value leaves the setting as it was |
| `jtest_margin_db` | any finite number | 10 | How far, in dB, a line must stand above the floor beside it to count |

**The readout.** While `jtest` is 16 or 24, each channel's spectrum measurements carry `jtest` (`null` when the
spectrum holds no tone):

| Field | Meaning |
|---|---|
| `bits`, `margin_db` | The settings it was read with |
| `tone_hz`, `tone_dbfs` | The tone $f_t$: the largest line above DC's lobe, the power-weighted centre of its main lobe, and its level |
| `rate_hz` | $4 f_t$, the rate the pattern was played at, which the lines follow whatever the input's rate |
| `lines` | 16 objects for $k = 1, 3, 35, 37, \ldots, 61$: `k`; `freq_hz`, $k f_t/48$; `dbc`, the main lobe's power over the tone's, `null` where the lobe leaves the spectrum or lies within $2h$ bins of the tone's or another odd line's centre; `expected_dbc`, Eq. (187) less the tone's level; `floor_dbc`; `above`; `jitter_lo_s` and `jitter_hi_s`, the bounds of Eq. (326) of the plan in seconds peak to peak, `jitter_lo_s` `null` for a line within the floor |
| `jitter_s` | The largest `jitter_lo_s` over the lines above the floor, `null` when none is: the least jitter the lines prove |
| `bound_s` | The largest `jitter_hi_s` over the lines read: the most jitter the lines allow |

A line's power $M$ is read as the products of the intermodulation are (Section 18): the sum of $P_k$ over its main
lobe of $2h + 1$ bins divided by the window's noise bandwidth $B$ in bins. Its floor $F$ is the median $P_k$ of the
bins from the odd line $k - 2$ to $k + 2$ outside every odd line's and the tone's lobe and a guard of $h$ bins
($2h$ bins from each centre), times $(2h + 1)/B$: the power the floor puts in a line's lobe. The median reads up to
1.6 dB below the mean bin for a single FFT frame ($\ln 2$ for an exponential distribution) and approaches it as frames
are averaged. A line counts (`above`) when $M > 10^{\mathrm{margin}/10} F$. The band from `f_lo` to `f_hi` does not
limit the reading: the lines lie where the pattern puts them, up to the input's $f_s/2$.

**The page.** The settings box has the list J-test (Off, 16-bit pattern, 24-bit pattern) and, while it is on, Floor
margin (dB) and the button Set for the J-test, which sets the spectrum to 65 536 points or more, the 7-term
Blackman-Harris window and a linear average until stopped, as the spectrum's own lists would. The box's summary adds
", J-test 24 bit". A line under the source line, in a room of four lines whatever it says (index.css), asks in the
caution colour for the pattern until a source plays the preset ("Load the J-test pattern to use this reading:
Generator page, arbitrary waveform, preset J-test, 24 bit; or play it from another source."); then it names the source
and, in the caution colour, what keeps the words from the converter unchanged: a reading set for the other word
length, a shared output, an output with shorter words. The spectrum table adds the rows J-test tone (Hz), J-test
jitter, at least (ps) (`jitter_s`, or "<" and `bound_s` when no line counts), J-test lines above the floor, and one row
per line, J-test line k = 1 (dBc) to k = 61, each with its frequency, expected level and floor in its tooltip. The
Measurements CSV (Save CSV) has the same rows, the jitter in seconds, and the two settings in its `band` line.

**Checks.** `gateway/checks/main_check.cpp` (`check_jtest`) runs the presets `jtest16` and `jtest24` at 48 kHz through
the gateway's own spectrum (65 536 points, the 7-term Blackman-Harris window): every line within $10^{-6}$ dB of
Eq. (187) and the lower bounds 0 without noise; white noise at 120 dB below a full-scale sine puts line 47's floor
within 0.05 dB of $(2h + 1)\,\sigma^2/(N/2)$ and leaves lines 35 to 61 within it, with no jitter claimed; a timing
jitter of 168 ps peak to peak at 750 Hz is held between the bounds of lines 45 and 51, and the summary reads 167.9 ps.
`frontend/checks/page_logic_check.js` checks the messages sent, the four messages and the rows.

"""

PLAN = r"""
### 87.6 What was built: the reading among the main page's measurements, turned on by the user

The user chose design A, the reading among the main page's measurements (Table 207), with the choices of Table 209,
and asked that it be turned on by the user, since it is useful only with the pattern loaded, and that the page say
clearly that the pattern must be loaded without enforcing it. The contract is `interfaces.md`, Section 18.1.

*Table 209. The choices of Table 208 as the user made them.*

| Decision | Choice | As built |
|---|---|---|
| 1. Where | Among the main page's measurements | The gateway's `meas_jtest` beside `meas_intermod`; the rows in the Measurements panel's spectrum table |
| 2. Which lines | Stereophile's band and $k = 1, 3$ | 16 lines, $k = 1, 3, 35, 37, \ldots, 61$ |
| 3. When it runs | When the user chooses it | The list J-test: Off, 16-bit pattern, 24-bit pattern (the word length sets $E_j$) |
| 4. The jitter shown | A single figure, the largest lower end | J-test jitter, at least; "<" and the largest upper end when no line counts |
| 5. The spectrum's setup | A "set for the J-test" action | The button Set for the J-test |
| 6. Sidebands unrelated to the J-test | The J-test's lines only | Nothing else is read |
| 7. A stimulus that is not exact | Read and warn | A message asks for the pattern until a source plays it, then warns of a shared output or short words |
| The floor's margin (not in Table 208) | A field the user sets | Floor margin (dB), 10 dB at first |

**The noise in a line's lobe widens Eq. (325).** Eq. (325) treats $M_j$ as the J-test's line and the sideband alone,
but the floor's noise falls into the same lobe. The noise adds to the line as one more vector of unknown phase, and a
line that counts may still hold noise up to the floor and the margin, as an amplitude relative to the tone,
$f_{a,j} = \sqrt{10^{\mathrm{margin}/10} F_j}$ with $F_j$ the floor's power in a lobe over the tone's. The bounds taken
are therefore

$$
\max\!\left(0,\ \lvert M_j - E_j \rvert - f_{a,j}\right) \le S_j \le M_j + E_j + f_{a,j},
\qquad J = \frac{4 S_j}{\omega_i}.
\tag{326}
$$

The check that called for it is the 24-bit J-test at 48 kHz under white noise 120 dB below a full-scale sine
(`check_jtest` in `gateway/checks/main_check.cpp`, 65 536 points, the 7-term window, 32 frames), which holds no
jitter. Its line $k = 1$ read $M_1 = -138.992$ dBc against $E_1 = -139.386$ dBc and a floor $F_1 = -150.341$ dBc, so
it stands $-138.992 + 150.341 = 11.35$ dB above the floor and counts at the margin of 10 dB. As amplitudes,
$M_1 = 10^{-138.992/20} = 1.1231 \times 10^{-7}$ and $E_1 = 10^{-139.386/20} = 1.0732 \times 10^{-7}$, so
$\lvert M_1 - E_1 \rvert = 4.98 \times 10^{-9}$. Eq. (325) alone gives the lower bound
$J = 4 \times 4.98 \times 10^{-9} / (2\pi \times 12\,000) = 0.264$ ps, a jitter the signal does not hold. With the
noise term, $f_{a,1} = \sqrt{10^{10/10} \times 10^{-150.341/10}} = 9.615 \times 10^{-8}$, and
$\max(0,\ 4.98 \times 10^{-9} - 9.615 \times 10^{-8}) = 0$: no jitter is claimed, and the upper bound is
$J = 4 \times (1.1231 + 1.0732 + 0.9615) \times 10^{-7} / (2\pi \times 12\,000) = 16.75$ ps. The line $k = 3$
($M_3 = -145.938$ dBc, 4.46 dB above its floor of $-150.397$ dBc) does not count, and lines 35 to 61 lie within the
floor, as Section 87.2 predicts for a 24-bit J-test on a converter of 120 dB.

**What the checks found.** Without noise, every line of both presets read within $1.0 \times 10^{-10}$ dB (16 bit)
and $2.3 \times 10^{-8}$ dB (24 bit) of Eq. (187), the tone at $-3.0103$ dBFS and the rate at 48 000 Hz within
$1.5 \times 10^{-11}$ Hz, and the summary 0 ps. Under the noise, line 47's floor read $-150.43$ dBc against
$10\log_{10}\!\left((2h + 1)\,\sigma^2/(N/2)/0.25\right) = -150.38$ dBc for $h = 7$, $\sigma = 10^{-120/20}/\sqrt{2}$
and $N = 65\,536$. A timing jitter of $J = 4 \times 10^{-110/20}/(2\pi \times 12\,000) = 167.8$ ps peak to peak at
750 Hz ($3 f_s/192$), whose sidebands stand at $-110$ dBc on the 16-bit lines 45 and 51 ($-123.49$ and $-124.34$ dBc),
lay between the bounds of both lines within 0.2 %, and the summary read 167.9 ps: the sidebands are in phase with the
lines here, so $\lvert M_j - E_j \rvert$ equals $S_j$, and the lobe sum's accuracy of about 0.01 dB (0.12 % in
amplitude) sets the difference.

**The page.** The settings box holds the list, Floor margin and Set for the J-test; the request for the pattern, and
once a source plays it the source and the warnings, stand under the source line in a room of four lines, which the
panel's width at 1600 pixels holds without cutting (looked at in a headless Edge,
`scripts_archive/jtest_reading/render_jtest_panel.py`).

**Not built.** The markers on the spectrum at the J-test's lines (Figure 227's design) and a run with a converter
under test. The reading does not check the pattern's level, a filter on the source or another source on the same
outputs (Section 87.1); it warns only of the word length and the output's mode and format.
"""

edit(NOTES / "interfaces.md", [("## 19. The meters\n", INTERFACES + "## 19. The meters\n")], "### 18.1 The J-test reading")

plan_path = NOTES / "framework_plan.md"
raw = plan_path.read_bytes().decode("utf-8")
if "### 87.6" in raw:
    sys.exit("framework_plan.md already holds Section 87.6")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n").rstrip("\n") + "\n" + PLAN
plan_path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("framework_plan.md: Section 87.6 appended")

ROWS = [
    ("jtest_reading/ref_measure_jtest.py", "Gateway reference data: every `measure` object of `gateway/checks/data/main_gateway.json` gains `jtest` 0 and `jtest_margin_db` 10, the J-test reading's default settings (interfaces.md, Section 18.1). Argument: the repository root.", "Historical"),
    ("jtest_reading/ref_files_jtest.py", "Gateway reference data: the Measurements CSV's `band` line in `files_snapshots.json` and `files_traces.json` gains the two settings, and the snapshots' listing each `measurements.csv` 37 bytes more; either line end. Argument: the repository root.", "Historical"),
    ("jtest_reading/page_jtest.py", "The main page's J-test reading in `frontend/web/app.js` (the list's message, Set for the J-test, the message under the source line, the rows) and the message's room in `index.css`. Argument: the repository root.", "Historical"),
    ("jtest_reading/page_check_jtest.py", "The J-test cases of `frontend/checks/page_logic_check.js`: the measure message, the four messages, the rows, Set for the J-test, Off. Argument: the repository root.", "Historical"),
    ("jtest_reading/render_jtest_panel.py", "The Measurements panel with the J-test on, in a headless Edge with a fresh profile against `zoom_render_check`'s stand-in pages (no engine, no gateway): `jtest_panel.png` with the request for the pattern, `jtest_panel_source.png` with a source playing it on a shared output. Arguments: the repository root, the output folder.", "Plan Section 87.6"),
    ("jtest_reading/notes_jtest_built.py", "interfaces.md Section 18.1, plan Section 87.6 (Table 209, Eq. 326) and these rows. Argument: the repository root.", "Historical"),
]
readme = NOTES / "scripts_archive" / "README.md"
raw = readme.read_bytes().decode("utf-8")
if "jtest_reading/notes_jtest_built.py" in raw:
    sys.exit("README.md already holds the rows")
eol = "\r\n" if "\r\n" in raw else "\n"
anchor = "| `fig_jtest_reading.py` |"
i = raw.index(anchor)
j = raw.index(eol, i) + len(eol)
rows = "".join(f"| `{a}` | {b} | {c} |{eol}" for a, b, c in ROWS)
readme.write_bytes((raw[:j] + rows + raw[j:]).encode("utf-8"))
print(f"README.md: {len(ROWS)} rows")
