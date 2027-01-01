"""Historical: one-off edit of notes/lockin_performance.md: the INST mode's spectra in Sections 2 and 3, a new
Section 4 on the highest gain, and the later sections, figures and table renumbered (4-7 -> 5-8, Figures 5-8 -> 6-9, Table 5 -> 6)."""
from pathlib import Path

P = Path(__file__).resolve().parents[2] / "lockin_performance.md"  # notes/lockin_performance.md
s = P.read_text(encoding="utf-8")

E = []  # (old, new), each old must occur exactly once, applied in order

# --- renumbering of the later parts first (so that new text added below is not renumbered) -----------------------
E += [
    ("*Table 5. Level (ppm) against phase", "*Table 6. Level (ppm) against phase"),
    ("## 7. What these measurements do not cover", "## 8. What these measurements do not cover"),
    ("## 6. How the gain and the phase compare", "## 7. How the gain and the phase compare"),
    ("## 5. The phase: picoseconds over seconds", "## 6. The phase: picoseconds over seconds"),
    ("## 4. The level: repeatable to about 1 ppm", "## 5. The level: repeatable to about 1 ppm"),
    ("![Figure 8](framework/figures/framework_lockin_temp_xy_e2x2_temp.png)\n\n*Figure 8. Each quantity",
     "![Figure 9](framework/figures/framework_lockin_temp_xy_e2x2_temp.png)\n\n*Figure 9. Each quantity"),
    ("![Figure 7](framework/figures/framework_lockin_stab_phase_e2x2_192k.png)\n\n*Figure 7. The phase of two",
     "![Figure 8](framework/figures/framework_lockin_stab_phase_e2x2_192k.png)\n\n*Figure 8. The phase of two"),
    ("![Figure 6](framework/figures/framework_lockin_stab_adev_e2x2_balanced.png)\n\n*Figure 6. The Allan deviation",
     "![Figure 7](framework/figures/framework_lockin_stab_adev_e2x2_balanced.png)\n\n*Figure 7. The Allan deviation"),
    ("![Figure 5](framework/figures/framework_lockin_stab_record_e2x2_balanced.png)\n\n*Figure 5. The 11.6 h record",
     "![Figure 6](framework/figures/framework_lockin_stab_record_e2x2_balanced.png)\n\n*Figure 6. The 11.6 h record"),
    ("= 3.1 \\times 10^{-5}$ frames, 0.16 ns (Figure 7);", "= 3.1 \\times 10^{-5}$ frames, 0.16 ns (Figure 8);"),
    ("11.8$ ps and 4.9 ps (Figure 6, right).", "11.8$ ps and 4.9 ps (Figure 7, right)."),
    ("at 1.3 s, and stays near that to 10 s (Figure 6).", "at 1.3 s, and stays near that to 10 s (Figure 7)."),
    ("gave the temperature coefficients (Figure 8). Its findings", "gave the temperature coefficients (Figure 9). Its findings"),
    ("sections of $\\tau = 0.1$ s at 10 readings a second (Figure 5).", "sections of $\\tau = 0.1$ s at 10 readings a second (Figure 6)."),
    ("Sections 4 and 5 show that the level's own fluctuation", "Sections 5 and 6 show that the level's own fluctuation"),
    ("The lock-in records of Sections 4 and 5 give an independent reading", "The lock-in records of Sections 5 and 6 give an independent reading"),
    ("of Section 4, 1.1 ppm over seconds, the bounds", "of Section 5, 1.1 ppm over seconds, the bounds"),
    ("| 1.09 and 1.26 ppm | 4 |", "| 1.09 and 1.26 ppm | 5 |"),
    ("| about 1000 ppm; $+265$ and $+180$ ppm/K | 4 |", "| about 1000 ppm; $+265$ and $+180$ ppm/K | 5 |"),
    ("| 74 nrad, 12 ps of delay | 5 |", "| 74 nrad, 12 ps of delay | 6 |"),
    ("| 26 and 16 µrad; $-10.7$ and $-6.2$ µrad/K | 5 |", "| 26 and 16 µrad; $-10.7$ and $-6.2$ µrad/K | 6 |"),
    ("| held to 0.16 and 0.11 ns, no slip | 5 |", "| held to 0.16 and 0.11 ns, no slip | 6 |"),
]

# --- the introduction and Table 1 ---------------------------------------------------------------------------
E += [
    ("""smallest signal it resolves lies below the largest it takes (Sections 1 and 2), how far apart the two stay when a strong
signal shares the input (Section 3), and how steady the level and the phase it reads stay over seconds and hours
(Sections 4 to 6). The first part rests on four spectra taken for this note; the second on the lock-in records of
`framework/gain_stability.md` and of the Linux frame-drop study, `framework/e2x2_frame_drops.md`, whose figures it
reuses.""",
     """smallest signal it resolves lies below the largest it takes (Sections 1 and 2), how far apart the two stay when a strong
signal shares the input (Section 3), what the inputs give in volts at their highest gain (Section 4), and how steady the
level and the phase it reads stay over seconds and hours (Sections 5 to 7). The first part rests on spectra the user
took for this note; the second on the lock-in records of `framework/gain_stability.md` and of the Linux frame-drop
study, `framework/e2x2_frame_drops.md`, whose figures it reuses."""),
    ("""| The same through the interface's own loop, line output to input 1 | 100.1 dB | 2 |
""",
     """| The same through the interface's own loop, line output to input 1 | 100.1 dB | 2 |
| The INST mode of input 2 at a low gain: noise alone near 1 kHz; range from 20 Hz to 20 kHz below a $-4$ dBFS tone, alone and through the loop | $-156.7$ dBFS/√Hz; 110.3 and 94.1 dB (the loop's with mains hum) | 2 |
"""),
    ("""| The same through the loop | 140, 150 and 160 dB | 3 |
""",
     """| The same through the loop | 140, 150 and 160 dB | 3 |
| At the highest gain, the input-referred noise near 1 kHz, inputs shorted: line, microphone and INST | 32.8, 1.79 and 12.3 nV/√Hz | 4 |
| At the highest gain, the response 3 dB below its level at 1 kHz: line, microphone and INST | at 19.2, 23.2 and 21.2 kHz | 4 |
"""),
    ("""| Crosstalk from the playing output into a shorted input, an upper bound: at the tone's frequency on inputs 1 and 2, at its second harmonic on input 1 | at most 0.10, 0.09 and 0.19 ppm of the test level (140.0, 140.7 and 134.5 dB below it) | 2 |""",
     """| Crosstalk from the playing output into a shorted input, an upper bound: at the tone's frequency on input 1, input 2 and its INST mode; at the second harmonic on input 1 | at most 0.10, 0.09 and 0.09 ppm of the test level (140.0, 140.7 and 140.6 dB below it); 0.19 ppm (134.5 dB) | 2 |"""),
]

# --- Section 2: the measurements --------------------------------------------------------------------------------
E += [
    ("""**The measurements.** On 31 December 2026 the user took four spectra on the main page, all at 192 kHz with 65 536
points, Heinzel's HFT144D flat-top window (a noise bandwidth of 4.5386 bins, 13.30 Hz), 50 % overlap and linear
averaging over 115 to 662 segments (Figures 1 to 4):""",
     """**The measurements.** On 31 December 2026 the user took four spectra on the main page, and on 1 January 2027 two more
of input 2 in its INST mode, all at 192 kHz with 65 536 points, Heinzel's HFT144D flat-top window (a noise bandwidth of
4.5386 bins, 13.30 Hz), 50 % overlap and linear averaging over 115 to 662 segments (Figures 1 to 4 for the first
four):"""),
    ("""4. **Input 2 shorted,** at the same gain, with the interface's output still playing its tone: the input's own noise,
   with whatever reaches it from the output.
""",
     """4. **Input 2 shorted,** at the same gain, with the interface's output still playing its tone: the input's own noise,
   with whatever reaches it from the output.
5. **Input 2 in its INST mode, looped from the interface's line output** as input 1 was, at a low gain, the 1 kHz tone
   at $-3.99$ dBFS: the same loop into the instrument input, unbalanced and of high impedance.
6. **Input 2 in its INST mode, shorted,** at the same gain, with the output playing: the spectrum shows the tone's
   frequency as a faint line in the shape of the window's main lobe, 0.9 dB above the floor beside it.
"""),
    ("""7 bins), and replaced in the sum by the mean of the band's other bins. For the shorted input near 1 kHz, for instance,""",
     """7 bins), and replaced in the sum by the mean of the band's other bins. In the INST mode's loop the lines of the mains,
at odd multiples of 60 Hz, are left out of the densities the same way, though not of the bands' noise, which they are
part of. For the shorted input near 1 kHz, for instance,"""),
    ("""`scripts_archive/lockin_dynamic_range.py` does this for every band and prints Tables 2 to 4; the spectra themselves
are kept outside the repository.""",
     """`scripts_archive/lockin_dynamic_range.py` does this for every band and prints Tables 2 to 4 for the first four spectra,
and `scripts_archive/lockin_inst_and_maxgain.py` for the INST mode's two; the spectra themselves are kept outside the
repository."""),
]

# --- Table 2 restructured, Table 3 extended -----------------------------------------------------------------------
E += [
    ("""*Table 2. The noise in each band (dBFS) and the range it leaves below the test level, $-4.05$ dBFS for input 1 and
$-3.78$ dBFS for input 2 (dB).*

| Band | Input 1 looped: noise | Range | Input 1 shorted: noise | Range | Input 2 shorted: noise | Range |
|---|---|---|---|---|---|---|
| 20 Hz to 200 Hz | $-111.7$ | 107.6 | $-128.1$ | 124.1 | $-129.0$ | 125.2 |
| 200 Hz to 2 kHz | $-110.8$ | 106.8 | $-124.1$ | 120.0 | $-123.5$ | 119.8 |
| 2 kHz to 20 kHz | $-106.3$ | 102.3 | $-115.3$ | 111.2 | $-113.7$ | 109.9 |
| 20 Hz to 20 kHz | $-104.1$ | 100.1 | $-114.5$ | 110.5 | $-113.2$ | 109.4 |
| 20 kHz to 40 kHz | $-107.3$ | 103.3 | $-113.1$ | 109.1 | $-111.8$ | 108.1 |
| 40 kHz to 90 kHz | $-91.1$ | 87.0 | $-90.8$ | 86.8 | $-91.1$ | 87.4 |
| 20 Hz to 90 kHz | $-90.8$ | 86.7 | $-90.8$ | 86.7 | $-91.1$ | 87.3 |""",
     """*Table 2. The noise in each band (dBFS) and, after the slash, the range it leaves below the test level (dB): $-4.05$ dBFS
for input 1, $-3.78$ dBFS for input 2 and $-3.99$ dBFS for its INST mode. The INST mode's loop includes the mains hum.*

| Band | Input 1 looped | Input 1 shorted | Input 2 shorted | INST looped | INST shorted |
|---|---|---|---|---|---|
| 20 Hz to 200 Hz | $-111.7$ / 107.6 | $-128.1$ / 124.1 | $-129.0$ / 125.2 | $-110.3$ / 106.3 | $-128.8$ / 124.9 |
| 200 Hz to 2 kHz | $-110.8$ / 106.8 | $-124.1$ / 120.0 | $-123.5$ / 119.8 | $-99.8$ / 95.8 | $-124.0$ / 120.0 |
| 2 kHz to 20 kHz | $-106.3$ / 102.3 | $-115.3$ / 111.2 | $-113.7$ / 109.9 | $-104.0$ / 100.0 | $-114.9$ / 110.9 |
| 20 Hz to 20 kHz | $-104.1$ / 100.1 | $-114.5$ / 110.5 | $-113.2$ / 109.4 | $-98.1$ / 94.1 | $-114.2$ / 110.3 |
| 20 kHz to 40 kHz | $-107.3$ / 103.3 | $-113.1$ / 109.1 | $-111.8$ / 108.1 | $-106.1$ / 102.1 | $-112.8$ / 108.8 |
| 40 kHz to 90 kHz | $-91.1$ / 87.0 | $-90.8$ / 86.8 | $-91.1$ / 87.4 | $-91.0$ / 87.0 | $-91.1$ / 87.1 |
| 20 Hz to 90 kHz | $-90.8$ / 86.7 | $-90.8$ / 86.7 | $-91.1$ / 87.3 | $-90.1$ / 86.1 | $-91.1$ / 87.1 |"""),
    ("""*Table 3. The noise density near three frequencies (dBFS/√Hz, Eq. 2).*

| Near | Input 1 looped | Input 1 shorted | Input 2 shorted |
|---|---|---|---|
| 100 Hz | $-136.0$ | $-151.9$ | $-152.4$ |
| 1 kHz | $-143.0$ | $-156.8$ | $-156.3$ |
| 10 kHz | $-149.2$ | $-157.9$ | $-156.3$ |""",
     """*Table 3. The noise density near three frequencies (dBFS/√Hz, Eq. 2); the INST mode's loop between the mains lines,
and near 1 kHz also with them, in parentheses.*

| Near | Input 1 looped | Input 1 shorted | Input 2 shorted | INST looped | INST shorted |
|---|---|---|---|---|---|
| 100 Hz | $-136.0$ | $-151.9$ | $-152.4$ | $-137.9$ | $-152.4$ |
| 1 kHz | $-143.0$ | $-156.8$ | $-156.3$ | $-140.6$ ($-129.9$) | $-156.7$ |
| 10 kHz | $-149.2$ | $-157.9$ | $-156.3$ | $-148.6$ | $-157.6$ |"""),
]

# --- Section 2: what the tables say -------------------------------------------------------------------------------
E += [
    ("""- **The two inputs alone are alike.** At minimum gain on the microphone input and at a low gain on the line input, both
  lie near $-156$ to $-158$ dBFS/√Hz above 1 kHz and rise by 4 to 5 dB toward 100 Hz. With a tone at $-4$ dBFS they
  leave 110.5 and 109.4 dB from 20 Hz to 20 kHz, and 120 to 125 dB in the two lower decades.""",
     """- **The inputs alone are alike.** At minimum gain on the microphone input and at a low gain on the line input and on
  the INST mode, all lie near $-156$ to $-158$ dBFS/√Hz above 1 kHz and rise by 4 to 5 dB toward 100 Hz. With a tone at
  $-4$ dBFS they leave 110.5, 109.4 and 110.3 dB from 20 Hz to 20 kHz, and 120 to 125 dB in the two lower decades."""),
    ("""- **The loop's distortion** at $-4.05$ dBFS is $-74.5$ dBc at the second harmonic, $-99.0$ dBc at the third, $-115.4$
  at the fourth and $-100.5$ at the fifth (the script's output). Section 3 uses it.
""",
     """- **The loop's distortion** at $-4.05$ dBFS is $-74.5$ dBc at the second harmonic, $-99.0$ dBc at the third, $-115.4$
  at the fourth and $-100.5$ at the fifth (the script's output). Section 3 uses it.
- **Through the loop, the INST mode picks up the mains.** Its looped spectrum carries lines at the odd multiples of
  60 Hz, the mains frequency here, from 180 Hz to beyond 3 kHz, at $-108.7$ to $-124.4$ dBFS and 10 to 23 dB above the
  floor between them; neither the shorted INST input nor the microphone input's loop shows them, so they come with the
  cable from the output to the unbalanced instrument input. They set the INST loop's noise in the bands, 94.1 dB below
  the tone from 20 Hz to 20 kHz against 100.1 dB through the microphone input's loop, but leave the floor between them
  at $-140.6$ dBFS/√Hz near 1 kHz, 2.4 dB above the microphone loop's. Within 25 to 50 Hz of the tone that floor rises
  to $-138.6$ dBFS/√Hz. A lock-in rejects the lines unless its reference falls on one; 999 Hz lies 21 Hz from the
  nearest, 1020 Hz.
- **The INST loop's distortion is lower:** $-94.5$ dBc at the second harmonic, $-118.5$ at the third, $-121.3$ at the
  fourth and $-108.3$ at the fifth, at $-3.99$ dBFS. The two loops differ both in the input and in the output level
  each needed for its $-4$ dBFS, so these spectra do not tell which stage makes the microphone loop's second harmonic.
"""),
]

# --- Section 2: the crosstalk bound -------------------------------------------------------------------------------
E += [
    ("""window's flat top rise up to 1.6 dB above the floor beside them, and at the second harmonic up to 7.7 dB. Input 2 rises
0.6 dB at the tone's frequency and 0.1 dB, nothing distinct, at the second harmonic. The note does not subtract the""",
     """window's flat top rise up to 1.6 dB above the floor beside them, and at the second harmonic up to 7.7 dB. Input 2 rises
0.6 dB at the tone's frequency and 0.1 dB, nothing distinct, at the second harmonic; its INST mode 0.9 dB at the tone's
frequency and 0.1 dB at the second harmonic. The note does not subtract the"""),
    ("""- on input 2, at most $-144.5$ dBFS at the tone's frequency, 140.7 dB below the test level, 0.09 ppm of it.
""",
     """- on input 2, at most $-144.5$ dBFS at the tone's frequency, 140.7 dB below the test level, 0.09 ppm of it;
- on input 2's INST mode, at most $-144.6$ dBFS at the tone's frequency, 140.6 dB below its test level, 0.09 ppm of it.
"""),
]

# --- Section 3 -----------------------------------------------------------------------------------------------------
E += [
    ("""*Table 4. At 1 kHz, the range below the test level of Section 2 to the noise in the lock-in's noise bandwidth $B$
(dB).*

| Four sections, $\\tau$ | $B$ | Input 1 looped | Input 1 shorted | Input 2 shorted |
|---|---|---|---|---|
| 0.1 s | 0.757 Hz | 140.2 | 154.0 | 153.8 |
| 1 s | 0.0781 Hz | 150.1 | 163.9 | 163.6 |
| 10 s | 0.00781 Hz | 160.1 | 173.9 | 173.6 |""",
     """*Table 4. At 1 kHz, the range below the test level of Section 2 to the noise in the lock-in's noise bandwidth $B$
(dB). The INST mode's loop from its floor between the mains lines, which rises by 2 dB within 50 Hz of the tone.*

| Four sections, $\\tau$ | $B$ | Input 1 looped | Input 1 shorted | Input 2 shorted | INST looped | INST shorted |
|---|---|---|---|---|---|---|
| 0.1 s | 0.757 Hz | 140.2 | 154.0 | 153.8 | 137.9 | 153.9 |
| 1 s | 0.0781 Hz | 150.1 | 163.9 | 163.6 | 147.7 | 163.8 |
| 10 s | 0.00781 Hz | 160.1 | 173.9 | 173.6 | 157.7 | 173.8 |"""),
    ("""coherent with the reference: at most 0.10 ppm of the test level on input 1 and 0.09 ppm on input 2, 140.0 and 140.7 dB
below it.""",
     """coherent with the reference: at most 0.10 ppm of the test level on input 1 and 0.09 ppm on input 2 and on its INST
mode, 140.0, 140.7 and 140.6 dB below it."""),
    ("""intermodulation with other lines can land there. Through the loop, a tone at $-4$ dBFS has its second harmonic
$74.5$ dB below it: an interferer at half the reference frequency would put that much onto the reference, far above the
noise of Table 4. The reserve against such related frequencies is therefore about 75 dB through this loop, and against
all others the 140 to 174 dB of Table 4.""",
     """intermodulation with other lines can land there. Through the microphone input's loop, a tone at $-4$ dBFS has its
second harmonic $74.5$ dB below it: an interferer at half the reference frequency would put that much onto the
reference, far above the noise of Table 4. The reserve against such related frequencies is therefore about 75 dB through
that loop and about 95 dB through the INST mode's, whose second harmonic lies 94.5 dB down, and against all others the
138 to 174 dB of Table 4."""),
]

# --- Section 8 (was 7) and the references -------------------------------------------------------------------------
E += [
    ("""- **One interface, and gain settings not all recorded.** The spectra name the gain settings of Section 2; the stability
  records do not keep the knobs' positions or the output's level. Another interface, or another gain, gives another
  floor and other drifts.""",
     """- **One interface, and gain settings not all recorded.** The spectra name the gain settings of Sections 2 and 4; the
  stability records do not keep the knobs' positions or the output's level. Another interface, or another gain, gives
  another floor and other drifts. Volts were measured only at the highest gain, and only as accurately as the
  generator's 5 mVpp setting (Section 4)."""),
    ("""- **The crosstalk from the output** is bounded at one output level, one frequency and one layout of the cables
  (Section 2). Whether it stays steady over time, and how large it is at other levels and frequencies, was not
  measured.""",
     """- **The crosstalk from the output** is bounded at one output level, one frequency and one layout of the cables
  (Section 2). Whether it stays steady over time, and how large it is at other levels and frequencies, was not
  measured.
- **The response's phase at the highest gain, and the response at lower gains,** were not measured; the peak-hold
  sweep of Section 4 gives the magnitude alone."""),
    ("""- `scripts_archive/lockin_dynamic_range.py`: Tables 2 to 4 from the four spectra of Section 2.""",
     """- `framework/framework_plan.md`, Section 29.2 and Eq. 75 (volts per full-scale unit), Section 183 (the benchmarks against
  commercial lock-ins, their Table 418).
- `scripts_archive/lockin_dynamic_range.py`: Tables 2 to 4 from the first four spectra of Section 2.
- `scripts_archive/lockin_inst_and_maxgain.py`: the INST mode's columns of Tables 2 to 4, and Section 4's Table 5.
- `scripts_archive/fig_lockin_maxgain.py`: Figure 5."""),
]

# --- the new Section 4, before the level's section ----------------------------------------------------------------
NEW4 = r"""## 4. At the highest gain the inputs roll off above 10 kHz, and the microphone input's noise is 1.8 nV/√Hz

A comparison with commercial lock-in amplifiers needs the noise in volts at the connector, at the most sensitive
setting (`framework/framework_plan.md`, Section 183). The spectra of Section 2 are in full-scale units at low gains.
For volts, on 1 January 2027 the user took two spectra of each input at its highest gain: a tone of 5 mVpp from an
external generator swept by hand from below 1 kHz to above 90 kHz while the spectrum held each bin's peak, and the input
shorted. The line and microphone inputs were read with 8192 points (bins of 23.4 Hz), the INST mode with 65 536.

**The response from a sweep by hand.** The sweep visited the frequencies in steps, so its peak-hold trace falls to the
noise between them. A moving maximum over $\pm 1.2$ kHz, wider than the largest step (about 1 kHz, and 2.1 kHz once
near 86 kHz on the INST trace), closes the gaps; everything is cropped to 1 to 90 kHz. The maximum reads the highest
level within the window, so where the response falls it reads the level of a frequency up to 1.2 kHz lower. The
envelope's own fall over 1.2 kHz bounds that error: at most 0.6 dB below 20 kHz and 0.9 dB anywhere in the crop, on
every input. Its value near 1 kHz, the highest between 1.0 and 2.2 kHz, is the reference of the response.

**Volts.** A tone of peak amplitude $A$ at the connector reads $E$ dBFS, a peak of $10^{E/20}$ full-scale units, so each
unit is $K = A/10^{E/20}$ volts (`framework/framework_plan.md`, Eq. 75). The shorted input's density $D$ in dBFS/√Hz
is $10\log_{10}(2S)$ (Section 1), so $\sqrt{S} = 10^{D/20}/\sqrt{2}$ full-scale units per root hertz, which $K$ turns into
volts:

$$
K(f) = \frac{A}{10^{E(f)/20}} , \qquad e_n(f) = \frac{K(f)}{\sqrt{2}}\,10^{D(f)/20} ,
\tag{3}
$$

with $A = 2.5$ mV, half the generator's 5 mVpp, $E(f)$ the envelope and $e_n$ the input-referred noise density. For the
microphone input near 1 kHz, $E = -3.64$ dBFS gives $K = 2.5\ \mathrm{mV}/10^{-3.64/20} = 2.5/0.658 = 3.80$ mV, a
full-scale sine of $3.80/\sqrt{2} = 2.69$ mV rms, and $D = -123.5$ dBFS/√Hz gives
$e_n = 2.69\ \mathrm{mV} \times 10^{-123.5/20} = 2.69 \times 10^{-3} \times 6.68 \times 10^{-7} = 1.79$ nV/√Hz.
Figure 5 applies Eq. (3) bin by bin, and Table 5 lists the values.

*Table 5. The three inputs at their highest gain (`scripts_archive/lockin_inst_and_maxgain.py`).*

| Quantity | Line input | Microphone input | INST mode |
|---|---|---|---|
| The 5 mVpp tone near 1 kHz | $-18.47$ dBFS | $-3.64$ dBFS | $-9.51$ dBFS |
| $K$, volts per full-scale unit; a full-scale sine | 20.97 mV; 14.83 mV rms | 3.80 mV; 2.69 mV rms | 7.48 mV; 5.29 mV rms |
| Response 1, 3 and 6 dB below its level at 1 kHz at | 11.1, 19.2 and 30.6 kHz | 13.0, 23.2 and 35.3 kHz | 13.2, 21.2 and 31.5 kHz |
| Response at 90 kHz | $-20.7$ dB | $-18.7$ dB | $-20.6$ dB |
| Noise density near 1 kHz, shorted | $-113.1$ dBFS/√Hz | $-123.5$ dBFS/√Hz | $-112.6$ dBFS/√Hz |
| Input-referred noise near 1, 10, 20 and 40 kHz (Eq. 3) | 32.8, 42.3, 44.9 and 46.3 nV/√Hz | 1.79, 1.72, 1.73 and 3.14 nV/√Hz | 12.3, 10.9, 10.9 and 11.6 nV/√Hz |
| Input-referred noise from 1 to 20 kHz | 5.75 µV rms | 0.236 µV rms | 1.51 µV rms |
| Range below the 5 mVpp tone in 1 Hz near 1 kHz | 94.6 dB | 119.9 dB | 103.1 dB |
| The files' stored calibration against the tone's $K$ | $-13.21$ dB | $+1.70$ dB | $-4.26$ dB |

![Figure 5](figures/lockin_maxgain_response_noise.png)

*Figure 5. The three inputs at their highest gain: (a) the response relative to its level at 1 kHz, from the moving
maximum over $\pm 1.2$ kHz of a 5 mVpp tone swept by hand under the spectrum's peak hold; (b) the shorted input's noise
referred to the connector through Eq. (3), bin by bin. Script: `scripts_archive/fig_lockin_maxgain.py`.*

What the measurements say:

- **All three inputs roll off well below the Nyquist frequency** at their highest gain: 3 dB down at 19 to 23 kHz and
  19 to 21 dB down at 90 kHz. A lock-in or a frequency response read at this gain above about 10 kHz therefore sees a
  level lowered by this response, which the calibration's response compensation (`framework/framework_plan.md`,
  Section 29) can take out; its phase, which such a roll-off turns as well, the peak hold does not give.
- **The microphone input's noise is 1.7 to 1.8 nV/√Hz from 1 to 20 kHz.** Above about 25 kHz it rises, to 3.1 nV/√Hz
  at 40 kHz: there the response has fallen, and the converter's own noise, which rises above 40 kHz at every gain
  (Section 2), is referred back through the smaller gain. The INST mode lies near 11 nV/√Hz, and the line input between
  33 and 46 nV/√Hz, rising with frequency. The INST mode's shorted spectrum also carries small lines at multiples of
  8 kHz from 32 to 72 kHz, 6 to 9 dB above its floor, whose cause was not examined.
- **Against the benchmarks** of `framework/framework_plan.md`, Table 418, which state 2.5 to 6 nV/√Hz at their most
  sensitive input ranges, the microphone input at its highest gain is of the same class, with a full-scale sine of
  2.69 mV rms, the size of their smallest ranges.

Three limits qualify the volts. **The 5 mVpp is the generator's setting:** its accuracy at so small an amplitude, and
whether the generator was set for a high-impedance load (a generator set for 50 Ω delivers twice its setting into a high
impedance), were not checked, and $K$ and $e_n$ scale with it directly. **The files' stored calibration disagrees:**
its factors lie 1.70 dB above the tone's on the microphone input, 4.26 dB below on the INST mode and 13.21 dB below
on the line input, so it was not made at these inputs' highest gains, at least not on the line input, and the files do
not record where it was. With its factor the microphone input's noise would read 1.70 dB higher,
$1.79 \times 10^{1.70/20} = 2.18$ nV/√Hz. **The inputs were shorted:** the noise holds no source resistance's. A source
of 50 Ω adds its thermal noise in quadrature, $\sqrt{4kTR}$ with $k$ Boltzmann's constant, the temperature $T$ and the
resistance $R$: $\sqrt{4 \times 1.381 \times 10^{-23} \times 300 \times 50} = 0.91$ nV/√Hz at 300 K. A source of higher
impedance also turns the input's current noise into voltage.

"""
E.append(("## 5. The level: repeatable to about 1 ppm", NEW4 + "## 5. The level: repeatable to about 1 ppm"))

for old, new in E:
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{n} occurrences of: {old[:90]!r}")
    s = s.replace(old, new)
P.write_text(s, encoding="utf-8", newline="\n")
print("edited;", len(E), "replacements")
