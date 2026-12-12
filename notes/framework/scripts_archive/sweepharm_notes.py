r"""The notes after the harmonics from a synchronised sweep were built and run live (framework_plan.md, Section 43):
Section 43's window cap (Eq. 146), the noise floor (Eqs. 151 and 152), Table 83's rows, the checks, the live results
and Figures 120 and 121; Section 20's counts (47 built, 2 in the engine, 18 to build), Figure 17's caption, the
frequency-response page's sentence, the next items and Table 29's row; Section 25's comparison (47 offered, 37 by the
analysers); the live checks' table; interfaces.md Section 13.3 (the cap, the noise floor, the message's fields, the
page, the checks); frontend/README.md (the FRA page, its page check, the live check). The state in parity_data.py is
set to built here as well. Each replacement must occur exactly once. Argument: the repository root.

    python sweepharm_notes.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: {s.count(old)} occurrences of {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


PLAN = [
    # ---- Section 43: the window's cap ----
    ("t_k = t_1 - L\\ln k, \\qquad w = 0.8\\,L\\ln\\frac{K}{K - 1}, \\qquad p = \\frac{w}{5}, \\tag{146}",
     "t_k = t_1 - L\\ln k, \\qquad w = \\min\\!\\left(0.8\\,L\\ln\\frac{K}{K - 1},\\; 0.1\\ \\mathrm{s}\\right), \\qquad "
     "p = \\frac{w}{5}, \\tag{146}"),
    ("""response's peak, $w$ the part after $t_k$, four fifths of the smallest gap between two harmonics' places (that between
$K$ and $K - 1$), and $p$ the part before it.""",
     """response's peak, $w$ the part after $t_k$, four fifths of the smallest gap between two harmonics' places (that between
$K$ and $K - 1$) but at most 0.1 s, for the noise's sake (Eq. 152), and $p$ the part before it."""),
    # ---- Section 43: the noise floor ----
    ("""harmonics whose windows no longer fit are reported as cut, with the remedy (a shorter tail or sweep).
""",
     """harmonics whose windows no longer fit are reported as cut, with the remedy (a shorter tail or sweep).

**The noise floor.** Each level comes with the floor that the measurement's noise sets on its reading: the same
reading, Eq. (147), of a window of the same length $w + p$ at the end of the decay tail, from $T_\\mathrm{tail} - (w + p)$
to $T_\\mathrm{tail}$ after the origin, with $T_\\mathrm{tail}$ the decay tail asked for, where neither the response nor
a harmonic lies,

$$
N_k(f) = \\sqrt{\\frac{P_n(kf)}{P_1(f)}}, \\tag{151}
$$

with $P_n$ the noise window's band power. Noise at the frequency $\\nu$ reaches the deconvolved response at the time
$\\tau$ from the capture at $\\tau + L\\ln(\\nu/f_1)$ after the origin, the moment the sweep passed $\\nu$ shifted by
$\\tau$. The capture covers the sweep's length $L\\ln(f_2/f_1)$ and the tail after the origin for certain, so that a
window ending at $T_\\mathrm{tail}$ holds the noise of every frequency of the band, while the impulse result's last
part, the slack of the alignment's search, may not: a first version that took the result's last frames read a floor
that fell away at the top of the range. A level within about 10 dB of its floor is as much the floor's reading as the
harmonic's, and an upper bound on the harmonic. The floor is the noise after the sweep; noise that comes only while
the sweep plays is not in it. How far it lies below the fundamental follows from the energy each holds in a band
around $f$. The windowed linear response holds $\\lvert G(f)\\rvert^2 = P_\\mathrm{rx}/(A^2/2)$, with $G$ the path's
gain and $P_\\mathrm{rx}$ the mean square of the fundamental as received. The sweep's spectrum has the energy density
$\\lvert X(\\nu)\\rvert^2 = (A^2/2)\\,L/\\nu$, the power $A^2/2$ for the time $L\\,d\\nu/\\nu$ that it spends in
$d\\nu$, so that the deconvolved noise of density $N_0$ holds $N_0\\,\\nu\\,T_w / ((A^2/2)\\,L)$ in a window of the
length $T_w = w + p$. At $\\nu = kf$ their ratio is

$$
\\frac{1}{N_k(f)^2} \\approx \\frac{P_\\mathrm{rx}\\,L}{k f\\,N_0(kf)\\,T_w}. \\tag{152}
$$

With $T_w$ growing as $L$, a longer sweep would buy resolution and no lower floor; the cap of Eq. (146) lets a sweep
longer than the one that reaches it lower the floor by $10\\log_{10}$ of the ratio of its $L$ to that sweep's, less
that of the windows' lengths.
"""),
    # ---- Table 83 ----
    ("""| Windows | One length for all, from the smallest gap (Eq. 146); a length per harmonic from its own gap | One length for all, the linear response's included |""",
     """| Windows | One length for all, from the smallest gap (Eq. 146); a length per harmonic from its own gap; at most 0.1 s, or as long as the gap allows | One length for all, the linear response's included, at most 0.1 s (after the live run) |
| Noise floor | A window of the same length at the end of the decay tail (Eq. 151); none | Each harmonic's floor and the THD's in the message, the 2nd's drawn dashed (after the live run) |"""),
    # ---- the message and the checks ----
    ("""The levels come to the pages in a message of their own, `fra_harmonics`, with the run, the frequencies, the levels in
dBc and the THD, the harmonics read and those cut, and the windows; the Distortion plot's own Save CSV writes them,
since their frequencies are not the gated response's. The contract is in the interface note, Section 13.3.""",
     """The levels come to the pages in a message of their own, `fra_harmonics`, with the run, the frequencies, the levels in
dBc and the THD with their noise floors, the harmonics read and those cut, and the windows; the Distortion plot's own
Save CSV writes them, since their frequencies are not the gated response's. The contract is in the interface note,
Section 13.3."""),
    ("""**Checks.** `gateway/checks/sweep_harmonics_check.cpp` plays the synchronised sweep through the same polynomial with
band-limited harmonics, deconvolves it by the engine's regularised division and checks the levels against the exact
ones, the range of Eq. (148), the THD of Eq. (149), the harmonics cut when the response kept is short, the input
filter's correction and the message. The FRA page's check draws the levels and the marks. A live check through the
built-in speaker and microphone runs a sweep through the gateway and compares its harmonics with the stepped sine's
at the same level.""",
     """**Checks.** `gateway/checks/sweep_harmonics_check.cpp` plays the synchronised sweep through the same polynomial with
band-limited harmonics, deconvolves it by the engine's regularised division and checks the levels against the exact
ones (within 0.16 dB, as the prototype read them), the range of Eq. (148), the THD of Eq. (149), the harmonics cut
when the response kept is short, the input filter's correction with a real high-pass on the response, the noise
floor (at $-94$ dBc without noise; with white noise over the whole record, the 2nd harmonic reading the power sum of
its level and its floor within 0.11 dB and the 5th, far under its floor, reading the floor), the window's cap for an
8 s sweep, the message and the poll's order (81 checks pass). `frontend/checks/fra_page_check.js`, in its section on
the sweep's harmonics, checks the plot, the readout with the noise floor, the message line, the marks in the impulse
plot and the CSV (14 checks pass). `frontend/checks/fra_live_check.py`, in its part 6, runs a sweep through the
gateway with the built-in speaker and microphone and checks the impulse kept, the message, the levels over each range
with their floors and the THD, and compares the 2nd and 3rd harmonics with the stepped sine's at the same level by
their floors (117 checks pass).

**Live results.** On the Windows test computer, through the built-in speaker and the built-in microphone, with the
page's default sweep (2 s from 100 Hz to 10 kHz at $-16$ dBFS, a tail of 1 s), the impulse result
starts $L\\ln 6 = 0.77$ s ahead of the origin, and `fra_harmonics` holds the four harmonics over their ranges of
Eq. (148), from 154 Hz up to 4.8 kHz for the 2nd and 1.9 kHz for the 5th, with no harmonic cut (Figure 120 and
Figure 121). Through this path every level read lies within 10 dB of its noise floor, and the stepped sine at the same
level reads the 2nd and 3rd harmonics 12 to 18 dB lower (the median over three runs): the sweep's levels here are its
floor, $-20$ to $-40$ dBc, and the device's harmonics, $-35$ to $-60$ dBc by the stepped sine, lie under it. Eq. (152)
with the room's noise as the live check measured it with nothing playing ($-72$ dBFS per bin of 5.9 Hz at 1 kHz,
falling to $-87$ dBFS at 5 kHz) and $P_\\mathrm{rx}$ at $-25.5$ dB relative to full scale, as the Meters page read the
1 kHz tone at this level, puts the 2nd harmonic's floor near $-39$ dBc at 1 kHz; the floor read there is near
$-25$ dBc. The noise in the response is thus some 14 dB above that of the quiet room, and the floor is flatter with
frequency than the room's noise; what adds it, whether the room's noise moving between the measurements, the device's
or the converter's processing in shared mode, or the streams' timing, was not settled. Windows' input processing
switched off ("raw") changed the floor by less than its scatter. The floor scales with the sweep's length as Eq. (152)
says: an 8 s sweep, its window at the cap ($w + p = 120$ ms), lowered it by 4 to 6 dB against the 2 s sweep (from
$-26.6$ to $-32.0$ dBc at 1.17 kHz and from $-34.6$ to $-40.3$ dBc at 2.9 kHz), where Eq. (152) gives
$10\\log_{10}(1.74/0.43) - 10\\log_{10}(120/92) = 4.9$ dB; before the cap, an 8 s sweep did not lower it. Below about
300 Hz some levels stand up to 15 dB above the floor while the stepped sine reads lower still, noise that the tail
does not hold. In this room, then, the stepped sine and the Sweeps page are the tools for harmonics below about
$-30$ dBc; the sweep's harmonics need a quieter path, such as an interface's output cabled to its input, a higher
level, or a longer sweep.

![Figure 120](figures/framework_sweepharm_page_distortion.png)

*Figure 120. The FRA page's Distortion plot for the page's default sweep through the built-in speaker and microphone:
the THD and the 2nd to the 4th harmonic, and the 2nd harmonic's noise floor (dashed, grey), with the readout at
259 Hz. The levels follow the floor: here they are the measurement's noise, not the speaker's distortion, which the
stepped sine reads 12 to 18 dB lower. Screenshot: `scripts_archive/sweepharm_shots.py`.*

![Figure 121](figures/framework_sweepharm_page_impulse.png)

*Figure 121. The impulse plot of the same run over the whole record kept, from $-0.77$ s to 2 s, with the places of
the 2nd to the 5th harmonic marked at $-L\\ln k$ ahead of the linear response's peak, the gate shaded around it.
Screenshot: `scripts_archive/sweepharm_shots.py`.*"""),
    # ---- Section 20 ----
    ("""engine's directory withdrawal (performance_review.md) and the histogram of the samples (Section 42): built and offered to the user""",
     """engine's directory withdrawal (performance_review.md), the histogram of the samples (Section 42) and the harmonics from a synchronised sweep (Section 43): built and offered to the user"""),
    ("Of the 67 features, 46 are built and offered to the user.", "Of the 67 features, 47 are built and offered to the user."),
    ("""responses with distortion against frequency, and impulse responses from sweeps, periodic noise and maximum-length
sequences, against a second channel with its coherence;""",
     """responses with distortion against frequency, and impulse responses from sweeps, periodic noise and maximum-length
sequences, against a second channel with its coherence, with the harmonics' levels against frequency from a
synchronised sweep (Section 43);"""),
    ("""input. Another 3 exist in the engine as code but are not yet offered, because no command or page reaches them: tables
in the generator, harmonics from a sweep, and the commands that scripts could use.""",
     """input. Another 2 exist in the engine as code but are not yet offered, because no command or page reaches them: tables
in the generator and the commands that scripts could use."""),
    ("""commands and pages. The harmonics from a sweep (3.5) need more: the FRA's swept sine deconvolves the whole sweep, the
harmonics' responses included, but keeps only a window around the linear response, so that cutting out each
harmonic's response and turning it into a level against frequency are to write as well as the result and the page.
Math on traces""",
     """commands and pages. Math on traces"""),
    ("""| In the engine, in part | `fra_sweep_deconvolve` computes the harmonics' responses with the linear one, and `fra_harmonic_delay` gives their places, but the FRA's swept sine keeps only the window around the linear response; cutting out each harmonic's response, its level against frequency, the result and the page are to build. The sweeper's harmonics are stepped (the rows on distortion against frequency and level) |""",
     """| Built | The FRA page's synchronised sweep: the engine keeps the harmonics' responses, the gateway reads their levels and noise floors against frequency, the Distortion plot draws them (Section 43). The sweeper's harmonics are stepped (the rows on distortion against frequency and level) |"""),
    # ---- Section 25 ----
    ("Of the 46 that the program offers, they offer 36 at least in part. The other",
     "Of the 47 that the program offers, they offer 37 at least in part. The other"),
    # ---- the live checks' table ----
    ("""| `fra_live_check` | Stepped and swept sine on the path, the response, `/fra/impulse` and its WAV, two gates, the three FRA CSV exports, the replay to a second page | Tone | 98 checks pass |""",
     """| `fra_live_check` | Stepped and swept sine on the path, the response, `/fra/impulse` and its WAV, two gates, the three FRA CSV exports, the replay to a second page, the sweep's harmonics and their noise floors against the stepped sine's (Section 43) | Tone | 117 checks pass |"""),
]

INTERFACES = [
    ("""half-Hann tapers of $p$ at both ends; transforms each""",
     """half-Hann tapers of $p$ at both ends, $w$ at most 0.1 s; transforms each"""),
    ("""to $K$ from $t_k - p$ to $t_k + w$ around $t_k = t_1 - L \\ln k$, with $w = 0.8\\,L \\ln(K/(K - 1))$, $p = w/5$ and""",
     """to $K$ from $t_k - p$ to $t_k + w$ around $t_k = t_1 - L \\ln k$, with $w = \\min(0.8\\,L \\ln(K/(K - 1)), 0.1\\ \\mathrm{s})$, $p = w/5$ and"""),
    ("""whose window starts before the impulse's first frame is cut.
""",
     """whose window starts before the impulse's first frame is cut. The noise floor of each level is the same reading of a
window of the same length that ends where the decay tail ends, `tail_s` after the origin,
$N_k(f) = \\sqrt{P_n(kf)/P_1(f)}$, with the same filter correction (plan, Eq. 151); none when that window would reach
back into the linear response's.
"""),
    ("""| `thd_dbc` | The THD at each frequency (dB relative to the fundamental), `null` where no harmonic is read |""",
     """| `thd_dbc` | The THD at each frequency (dB relative to the fundamental), `null` where no harmonic is read |
| `thd_noise_dbc` | The THD's noise floor, from the floors of the harmonics read at each frequency |
| `noise_from_ms` | Where the noise window starts (ms from the origin), `null` without one |"""),
    ("""`dbc` (its level at each frequency, `null` outside its range) and `offset_ms`""",
     """`dbc` (its level at each frequency, `null` outside its range), `noise_dbc` (the floor of that level) and `offset_ms`"""),
    ("""a line under the plot's title gives the message. Its own Save CSV writes `frequency_hz`, `thd_dbc` and `hd2_dbc` to
`hd5_dbc` (empty where not read), since these frequencies are not the gated response's.""",
     """a line under the plot's title gives the message. The 2nd harmonic's noise floor is drawn dashed in the secondary
text's grey, keyed "noise", and the readout gives it last. Its own Save CSV writes `frequency_hz`, `thd_dbc`,
`hd2_dbc` to `hd5_dbc`, `thd_noise_dbc` and `hd2_noise_dbc` to `hd5_noise_dbc` (empty where not read), since these
frequencies are not the gated response's."""),
    ("""the limits of the range, the THD, the harmonics cut when the response kept is short, the input filter's correction,
the message's fields and the poll's order (`fra_impulse`, then `fra_harmonics`). `frontend/checks/fra_page_check.js`:
the plot, the readout, the marks and the CSV. `frontend/checks/sweep_harmonics_live_check.py`: a sweep through the
built-in speaker and microphone against the stepped sine's harmonics at the same level.""",
     """the limits of the range, the THD, the harmonics cut when the response kept is short, the input filter's correction,
the noise floor with and without white noise, the window's cap, the message's fields and the poll's order
(`fra_impulse`, then `fra_harmonics`). `frontend/checks/fra_page_check.js`: the plot, the readout with the floor, the
marks and the CSV. `frontend/checks/fra_live_check.py`, its part 6: a sweep through the built-in speaker and microphone,
its harmonics with their floors against the stepped sine's at the same level."""),
]

README = [
    ("""A cancelled or failed run leaves the last completed result available. The [FRA archive]""",
     """With the synchronized logarithmic sweep, the **Distortion** plot shows the THD and the 2nd to the 4th harmonic
against frequency, read from the harmonics' responses, which the deconvolution places $L \\ln k$ ahead of the linear
response; each level comes with the noise floor of its reading, the 2nd's drawn as the dashed grey line "noise". A
level near its floor is the measurement's noise, not distortion. The impulse plot marks each harmonic's place, and the
plot's own **Save CSV** writes the levels and floors. The harmonics need a quiet path: through a laptop's own speaker
and microphone they read their floor, and the stepped sine reads the harmonics 12 to 18 dB lower
(`notes/framework/framework_plan.md`, Section 43; `notes/framework/interfaces.md`, Section 13.3).

A cancelled or failed run leaves the last completed result available. The [FRA archive]"""),
    ("""the FRA (a stepped and a
swept sine through the speaker and the microphone, the impulse route, the gates and the CSV exports)""",
     """the FRA (a stepped and a
swept sine through the speaker and the microphone, the impulse route, the gates, the CSV exports, and the sweep's
harmonics and their noise floors against the stepped sine's)"""),
]

PARITY = [
    ('''        ("Harmonics from a sweep",               "N Y N Y  N N N N N  N N P  N N N Y  P", "E"),''',
     '''        ("Harmonics from a sweep",               "N Y N Y  N N N N N  N N P  N N N Y  P", "B"),'''),
    ("""samples on the Meters page (Section 42). A feature built in part""",
     """samples on the Meters page (Section 42), the harmonics from a synchronised sweep on the FRA page (Section 43). A
feature built in part"""),
]

if __name__ == "__main__":
    edit("notes/framework/framework_plan.md", PLAN)
    edit("notes/framework/interfaces.md", INTERFACES)
    edit("notes/framework/scripts_archive/parity_data.py", PARITY)
    edit("frontend/README.md", README)
