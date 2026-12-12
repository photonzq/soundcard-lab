r"""interfaces.md: Section 13.3, the harmonics from the synchronised sweep (the response kept ahead of the origin, the
gateway's fra_harmonics message, the page), inserted before Section 14; Section 13's sentence on the 100 ms kept ahead
of the origin brought to the new rule. Refuses when Section 13.3 is there already. Argument: the repository root.

    python sweepharm_contract.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if "### 13.3 " in s:
    raise SystemExit("Section 13.3 is there already")

OLD = ("the strongest sample in the retained interval. One hundred milliseconds before the reference origin are "
       "retained.")
NEW = ("the strongest sample in the retained interval. One hundred milliseconds before the reference origin are "
       "retained, and for the synchronized sweep enough to hold its harmonics' responses (Section 13.3).")
if s.count(OLD) != 1:
    raise SystemExit("the sentence on the 100 ms is not there once")
s = s.replace(OLD, NEW)

SECTION = r"""### 13.3 Harmonics from the synchronised sweep

The levels of the 2nd to the 5th harmonic against frequency from one synchronized sweep (excitation 0), as
framework_plan.md, Section 43, derives them (Eqs. 143 to 150). The deconvolution places the response of the $k$-th
harmonic $L \ln k$ ahead of the linear response, with $L$ the sweep's rate constant (Section 13).

**What the engine keeps.** For the synchronized sweep the impulse result starts
$b = \max(0.1\ \mathrm{s},\, L \ln(K + 1))$ ahead of the reference origin, with $K = \min(5, \lfloor f_2/f_1 \rfloor)$
the highest harmonic read for the band $f_1$ to $f_2$; where $b$ with the search and the tail would pass the impulse
result's 524 288 frames, $b$ is shortened to fit, down to 0.1 s. The other excitations keep 0.1 s. `first_frame` in
`ImpulseResultInfo` gives the start as before; the capture, the record and the commands are unchanged.

**What the gateway computes.** When the impulse result of a complete synchronized sweep arrives, the gateway computes
the levels from it and keeps them with the impulse, which they follow: a new impulse replaces them, and the impulse of
another excitation or a partial one has none. With $t_1$ the impulse's peak frame, it cuts out each response $k = 1$
to $K$ from $t_k - p$ to $t_k + w$ around $t_k = t_1 - L \ln k$, with $w = 0.8\,L \ln(K/(K - 1))$, $p = w/5$ and
half-Hann tapers of $p$ at both ends; transforms each with zero padding to the power of two of at least twice its
length and half the sample rate; and reads, at the frequencies $f_j = f_1\,2^{j/24}$ for $j = 0, 1, \dots$ up to $f_2$,
$\mathrm{HD}_k(f) = \sqrt{P_k(kf)/P_1(f)}$, with $P_k(\nu)$ the mean of $\lvert H_k \rvert^2$ over the band from
$\nu\,2^{-1/48}$ to $\nu\,2^{1/48}$, or its value interpolated at $\nu$ where that band holds fewer than two bins. A
level is read only where $f \ge \max(f_1 e^{\tau/L},\, f_1 + 5/(w + p))$ and $f \le f_2 e^{-\tau/L}/k$, with
$\tau = 0.02$ s the sweep's fades. The THD at $f$ is $\sqrt{\sum_k \mathrm{HD}_k^2}$ over the harmonics read there.
With the input filter on during the run, each level is multiplied by $\lvert F(f)\rvert / \lvert F(kf)\rvert$, with $F$
the filter's response ratio of the response input to the reference (Section 20.4). $L$ is
$\mathrm{round}(f_1 T / \ln(f_2/f_1))/f_1$ from the length played $T$ (`sweep_s`), as the engine chose it. A harmonic
whose window starts before the impulse's first frame is cut.

**The message.** `fra_harmonics` goes to the sockets subscribed to the `fra` view after the run's `fra_impulse`, and to
a new subscriber after the impulse's replay:

| Field | Meaning |
|---|---|
| `run` | The run of the impulse |
| `low_hz`, `high_hz`, `sample_rate` | The sweep's band and the rate |
| `rate_constant_s` | $L$ (s) |
| `highest` | $K$, the highest harmonic read for the band (1 when the band holds less than an octave: no levels) |
| `window_ms`, `pre_ms` | $w$ and $p$ (ms) |
| `resolution_hz` | $1/(w + p)$ (Hz) |
| `freq_hz` | The frequencies $f_j$ (Hz) |
| `thd_dbc` | The THD at each frequency (dB relative to the fundamental), `null` where no harmonic is read |
| `harmonics` | For each $k$ from 2 to $K$: `k`, `low_hz` and `high_hz` (its range), `dbc` (its level at each frequency, `null` outside its range) and `offset_ms` ($-1000\,L\ln k$, its place relative to the linear response) |
| `cut` | The harmonics whose window starts before the impulse's first frame, read nowhere |
| `filter_corrected` | Whether the levels were corrected for the input filter |
| `message` | Empty, or why some harmonics or all are missing, with the remedy |

The messages: "No harmonics: the band is less than an octave." when $K < 2$; "Harmonics {list} cut: the response kept
is too short. Shorten the tail or the sweep." when some are cut; "No harmonics: the sweep is too short for this band."
when no frequency meets the limits.

**The page.** With the impulse method and a synchronized sweep, the FRA page's Distortion plot shows the THD and the
2nd to the 5th harmonic against frequency from `fra_harmonics`, in dBc, with a cursor readout as for the stepped
sine; its own Save CSV writes `frequency_hz`, `thd_dbc` and `hd2_dbc` to `hd5_dbc` (empty where not read). The impulse
plot marks each harmonic's place, $t_1$ plus `offset_ms`, with a dashed line labelled by its order where it lies in the
view. The levels are ratios and do not change with the units. The snapshots and the Files page do not hold them yet.

**Checks.** `gateway/checks/sweep_harmonics_check.cpp`: the synchronized sweep through a polynomial with band-limited
harmonics, deconvolved by the engine's regularized division, read within the plan's tolerance of the exact levels;
the limits of the range, the THD, the harmonics cut when the response kept is short, the input filter's correction,
the message's fields and the poll's order (`fra_impulse`, then `fra_harmonics`). `frontend/checks/fra_page_check.js`:
the plot, the readout, the marks and the CSV. `frontend/checks/sweep_harmonics_live_check.py`: a sweep through the
built-in speaker and microphone against the stepped sine's harmonics at the same level.

"""
anchor = "## 14. Requests from the front end to the engine: averaging and the cross-spectrum"
if s.count(anchor) != 1:
    raise SystemExit("Section 14's heading not found once")
s = s.replace(anchor, SECTION + anchor)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("inserted Section 13.3")
