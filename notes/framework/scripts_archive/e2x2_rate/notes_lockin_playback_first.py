"""Adds plan Section 67.4 (the lock-in record of 14 December at 192 kHz on the E2x2 with Linux's playback-first flag:
no break in 1745 s, how much that says about the flag, and its stability against the other records, Figures 186 to
189), a third column for it in Table 133, and the archive rows of this script and of
lockin_gain_stability_one_input.py.

    python notes_lockin_playback_first.py REPO_ROOT

Each anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive
index keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

OLD_TABLE = """*Table 133. The two lock-in records through the E2x2 at 1 kHz with four filter sections of $\\tau = 0.1$ s.*

| Quantity | First record (Section 53) | This record |
|---|---|---|
| Setup | Headphone output to the instrument inputs; sample rate not recorded | 192 kHz, exclusive (Section 65) |
| Levels | $-1.57$, $-1.53$ dBFS | $-20.72$, $-20.97$ dBFS |
| Length | 600 s | 7735 s |
| Drift of the level, straight line over the record | $-700$ ppm/h, common to both | $-290$ and $-160$ ppm/h, falling as the interface warms |
| Allan deviation of the level near 1 s | 0.97 and 1.32 ppm at 1.1 s | 1.05 and 1.08 ppm at 0.9 s, 1.14 and 1.15 ppm at 1.3 s |
| Allan deviation of the phase near 1 s and 10 s | 24 and 15 nrad, 29 and 23 nrad | 131 and 73 nrad, 169 and 96 nrad |
| Short excursions of the level beyond six robust standard deviations | 2 and 14 in 600 s | 13 and 3 in 7735 s |
| Lasting steps | Input 2's level, $-14.3$ ppm; the phase not searched | None, in the levels or the phases |
"""
NEW_TABLE = """*Table 133. The lock-in records through the E2x2 at 1 kHz with four filter sections of $\\tau = 0.1$ s; the third
column is the record of Section 67.4.*

| Quantity | First record (Section 53) | Two-hour record (Sections 67.1 to 67.3) | Playback started first (Section 67.4) |
|---|---|---|---|
| Setup | Headphone output to the instrument inputs; sample rate not recorded | 192 kHz, exclusive (Section 65) | 192 kHz, Linux's playback-first flag (Section 75.7); one demodulator |
| Levels | $-1.57$, $-1.53$ dBFS | $-20.72$, $-20.97$ dBFS | $-6.95$ dBFS |
| Length | 600 s | 7735 s | 1745 s |
| Drift of the level, straight line over the record | $-700$ ppm/h, common to both | $-290$ and $-160$ ppm/h, falling as the interface warms | $+170$ ppm/h; $-207$ ppm/h over the first 100 s, $+1330$ ppm/h over the last |
| Allan deviation of the level near 1 s | 0.97 and 1.32 ppm at 1.1 s | 1.05 and 1.08 ppm at 0.9 s, 1.14 and 1.15 ppm at 1.3 s | 1.41 ppm at 0.9 s, 1.51 ppm at 1.2 s |
| Allan deviation of the phase near 1 s and 10 s | 24 and 15 nrad, 29 and 23 nrad | 131 and 73 nrad, 169 and 96 nrad | 128 nrad at 0.9 s, 51 nrad at 10.5 s |
| Short excursions of the level beyond six robust standard deviations | 2 and 14 in 600 s | 13 and 3 in 7735 s | 4 in 1745 s |
| Lasting steps | Input 2's level, $-14.3$ ppm; the phase not searched | None, in the levels or the phases | None, in the level or the phase |
"""

END_673 = """shapes. Error bars: 68 % intervals with the degrees of freedom of flicker noise [N1, Table 5, p. 40]. Script:
`scripts_archive/lockin_gain_stability.py`.*
"""

SECTION = r"""
### 67.4 A record of 29 minutes with the playback started first: no break, and the same floor

Section 75.11 found that Linux's playback-first flag removed the slips from the slip test. The user also took a lock-in
record with the flag set, on the same evening and from the pages; it is analysed here with the protocol of Section 53 as
another trace of the interface's stability (Table 133, third column).

The program ran on the Linux computer with the E2x2 at 192 kHz and the flag set as Section 75.7 describes. The lock-in
stream started at about 21:33 on 14 December: the file's name carries 22:04:24, when the stream stood at 1885.6 s, and
the kernel's log shows a stream started at 21:33:03 with the playback's 12 transfers submitted at once, the flag at
work. One demodulator read the tone at 1 kHz through four filter sections of $\tau = 0.1$ s at 10 Sa/s, with the noise
bandwidth of 0.757 Hz of Section 53.1; the file does not say which input it read, and the figures call it input 1. The
Lock-in page's history covers 141.1 to 1885.6 s of the lock-in stream, 17 446 frames over 1745 s with no frame missing.
The level was 0.317746 FS rms, $-6.95$ dBFS; the phase stood at $+122.34^\circ$, the page's auto-phase not having been
used, so the figures show it about its mean. The record is
`research_records/lockin_stability/lockin_stream-20261214-220424.csv` and the protocol's output
`research_records/lockin_gain_stability_output_e2x2_192k_pf.txt`. Both the output and the figures come from
`scripts_archive/lockin_gain_stability_one_input.py`, which runs every step of `lockin_gain_stability.py` that one input
allows, with that script's functions and parameters unchanged; the ratio, the phase difference and their correlation
need two inputs.

**No break.** The step search of Section 67.2 found no lasting step in the phase. Its threshold was 0.70 µrad and its
largest value 0.61 µrad, $3.9 \times 10^{-7}$ of the $-90^\circ$, 1.5708 rad, that a slip of two USB packets would make;
by Eq. (261) the threshold is $0.70 \times 10^{-6} \times 192\,000 / (2\pi \times 1000) = 2.1 \times 10^{-5}$ frames,
0.11 ns. The largest change of the phase from one frame to the next was 0.36 µrad. The level did not step either
(threshold 15.0 ppm, largest 11.9 ppm). Over the record the phase rose smoothly, by $+38$ nrad/min, within 2.2 µrad
peak to peak (Figure 186).

The record agrees with Section 75.11 but cannot show the flag's effect by itself. The slips of the slip test without
the flag came at a rate that falls as Eq. (274) with $\lambda_0 = 3.397 \times 10^{-3}$ per s and $\tau = 415$ s
(Section 74.7), so Eq. (275) puts in this record's span, $t_a = 141.1$ s to $t_b = 1885.6$ s,
$\mu = 3.397 \times 10^{-3} \times 415 \times (e^{-141.1/415} - e^{-1885.6/415}) = 0.99$ slips, and none with the
chance $e^{-0.99} = 0.37$. The record was also opened from the pages, which start the capture first (Section 74.5).

**The stability** (Table 133, Figures 187 to 189):

- The level's floor near 1 s, 1.41 ppm at 0.9 s and 1.51 ppm at 1.2 s, is of the other records' order (0.97 to
  1.32 ppm in Section 53's first record, 1.05 to 1.15 ppm in the two-hour record) at a level 13.8 dB above the
  two-hour record's and 5.4 dB below the first one's: a fluctuation of the gain, as Section 67.3 found.
- From 1 to 10 s the deviation stays between 1.5 and 2.2 ppm. The flicker level read from it at 2 s is
  $h_{-1} = 2.0 \times 10^{-12}$, and the level's spectrum between 0.02 and 0.3 Hz, sloping as $-1.28$, gives the same
  $2.0 \times 10^{-12}$; the AM noise in one sideband at 0.1 Hz from the carrier is $-110.0$ dBc/Hz, that of Section
  53.7's record at a similar level ($-110.1$ and $-108.8$ dBc/Hz at $-6.48$ and $-6.50$ dBFS).
- Beyond 10 s the deviation rises to 14 ppm at 234 s with the level's slow change: $-207$ ppm/h over the first 100 s,
  $+1330$ ppm/h over the last, 152 ppm peak to peak, $+170$ ppm/h as a straight line over the record (Figure 187).
  What drove the late rise is not recorded.
- Four excursions passed six robust standard deviations in 1745 s, of $-4.61$ to $+4.70$ ppm, 0.5 to 0.6 s wide at half
  height, with a phase residual of 3 to 5 % of the level's: changes of the gain, as in Section 53.3. One minute with its
  straight line removed has a level rms of 3.1 ppm and a phase rms of 197 nrad (Figure 188).
- The phase's deviation is 128 nrad at 0.9 s and 51 nrad at 10.5 s (20.4 and 8.2 ps at 1 kHz), the two-hour record's
  order on input 1 (131 and 73 nrad); it falls to about 40 nrad from 36 to 68 s and rises beyond, without the bump near
  35 s that the line of 114 s gave the two-hour record (Figure 189).

Starting the playback first therefore changed nothing that the lock-in sees of the interface's stability: the level's
floor, its flicker and the phase's noise stand where the records without the flag had them, and in 1745 s the phase did
not step.

![Figure 186](figures/framework_lockin_stab_phase_e2x2_192k_pf.png)

*Figure 186. The phase of the demodulator about its mean over the 1745 s of the record with the playback started first,
the E2x2 at 192 kHz, 1 kHz, four filter sections of $\tau = 0.1$ s, 10 Sa/s. No lasting step; a slip of two USB packets
would step the phase by $-90^\circ$. Script: `scripts_archive/lockin_gain_stability_one_input.py`.*

![Figure 187](figures/framework_lockin_stab_record_e2x2_192k_pf.png)

*Figure 187. The level relative to its mean over the record of Figure 186. The shaded minute is drawn in Figure 188.
Script: `scripts_archive/lockin_gain_stability_one_input.py`.*

![Figure 188](figures/framework_lockin_stab_minute_e2x2_192k_pf.png)

*Figure 188. One minute of the record, from 1134 s of the record, the level (ppm) and the phase (µrad) on one scale,
each with its own straight-line fit over the minute removed. Script:
`scripts_archive/lockin_gain_stability_one_input.py`.*

![Figure 189](figures/framework_lockin_stab_adev_e2x2_192k_pf.png)

*Figure 189. Overlapping Allan deviation (Eq. 222) of the level (left) and of the phase (right) of the record with the
playback started first; dashed, the level with its straight-line drift removed; dotted, the drift's
$|D|\,\tau/\sqrt{2}$ (Eq. 223); shaded, the averaging times the lock-in's filter shapes. Error bars: 68 % intervals
with the degrees of freedom of flicker noise [N1, Table 5, p. 40]. Script:
`scripts_archive/lockin_gain_stability_one_input.py`.*
"""

ROW_ONE = ("| `lockin_gain_stability_one_input.py` | The protocol of `lockin_gain_stability.py` for a record with one "
           "demodulator (plan Section 67.4): it imports that script's functions unchanged and runs every step one input "
           "allows (frames and gaps, level and phase, quantisation, drift, lasting steps in the level and the phase sized "
           "against a slip of two USB packets, short excursions, Allan and Hadamard deviations with flicker error bars, "
           "the drift as a deviation, the flicker level and the spectrum's slope, the phase's deviation), and draws the "
           "four figures with one input. Arguments: the CSV, a suffix for the figures' names and a setup note (lines "
           "separated by `|`). | Figures 186 to 189 of `../framework_plan.md` (`framework_lockin_stab_phase`, "
           "`_record`, `_minute` and `_adev`, each with the suffix `e2x2_192k_pf`); "
           "`../research_records/lockin_gain_stability_output_e2x2_192k_pf.txt` |\n")
ROW_NOTES = ("| `e2x2_rate/notes_lockin_playback_first.py` | Adds plan Section 67.4 (the lock-in record of 14 December "
             "with Linux's playback-first flag: no break in 1745 s, what that says about the flag, its stability against "
             "the other records, Figures 186 to 189), the third column of Table 133, and these rows. Argument: the "
             "repository's root. | Historical |\n")


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if "### 67.4 " in p:
        sys.exit("Section 67.4 is already there")
    for what, old in (("Table 133", OLD_TABLE), ("Section 67.3's end", END_673)):
        if p.count(old) != 1:
            sys.exit(f"{what}: anchor found {p.count(old)} times")
    rest = p[p.index(END_673) + len(END_673):]
    if not rest.lstrip("\n").startswith("## 68."):
        sys.exit("Section 67.3 is followed by something other than Section 68")
    for tag in ("*Figure 186.", "*Figure 187.", "*Figure 188.", "*Figure 189."):
        if tag in p:
            sys.exit(f"{tag} is already in the plan")
    anchor_one = "| `lockin_gain_stability.py` |"
    anchor_notes = "| `e2x2_rate/notes_control_setup.py` |"
    for anchor in (anchor_one, anchor_notes):
        if a.count(anchor) != 1:
            sys.exit(f"archive anchor {anchor} not found once")
    p = p.replace(OLD_TABLE, NEW_TABLE).replace(END_673, END_673 + SECTION)
    j = a.index("\n", a.index(anchor_notes)) + 1
    a = a[:j] + ROW_NOTES + a[j:]
    j = a.index("\n", a.index(anchor_one)) + 1
    a = a[:j] + ROW_ONE + a[j:]
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a, encoding="utf-8", newline=a_eol)
    print("Section 67.4 added; Table 133 has a third column; archive rows added")


if __name__ == "__main__":
    main()
