"""framework_plan.md Section 24.6: a closing paragraph on what happens when a stepped run's pilot is not found and when a
kept offset could stand in for it (the user's question), with the cases for the user; this folder's README row.
Refuses to run twice. Run from the repository root.
"""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

ANCHOR = ("streaming endpoints, 250 µs at any rate, and that the engine's counters did not see the step.\n")

ADD = r"""
**When the pilot is not found.** The stepped run's alignment is the engine's (`run_steps` in `engine/src/fra_run.cpp`).
It cross-correlates the 350 ms noise pilot, played at the run's level, with the reference input when one is set and
otherwise with the response input. It refuses the run ("No alignment signal found.") when the correlation coefficient
at the peak, $\lvert r_\mathrm{peak} \rvert / \sqrt{\sum x^2 \sum y^2}$ over the frames that line up, is below 0.02, or
when the peak lies outside the search. For white noise added to the captured pilot at a power ratio $s$, pilot over noise
per sample, the coefficient is $\sqrt{s/(1+s)}$. The limit 0.02 is then reached at
$s = 0.02^2/(1 - 0.02^2) = 4.0 \times 10^{-4}$, that is $10\log_{10}(4.0 \times 10^{-4}) = -34$ dB. A device that passes
only part of the pilot's band lowers the coefficient further: one passing a fraction $b$ of the pilot's power reaches at
most $\sqrt{b}$, 0.1 for $b = 1$ %. A stepped point, measured over its dwell in a narrow band, can then still have signal
enough where the broadband pilot is not found. There is no fallback today.

The offset found, `offset_frames`, is the capture index of the pilot less the output index at which it was played. It
is the streams' index offset, which falls at random each time the streams open, plus the path's delay. It stays the
same while both streams run on one clock without a break. That is why the lock-in's generator reference keeps a measured
offset together with the streams' generation and session (code 35) and drops it when either reopens. A kept offset could
therefore stand in for a pilot not found, but only under these conditions:

- **The same streams.** Neither stream reopened (generation and session unchanged), no break, missed frame or underrun
  since, the same output and alignment input, and input and output on one device clock.
- **The same path.** The device's own delay is part of the offset, so another device, or an acoustic path whose
  microphone moved, needs a new one.
- **No step the engine does not see.** The E2x2's steps of 48 frames at 192 kHz (above) leave the engine's counters
  unchanged. A kept offset 48 frames off turns the phase of a run without a reference input by
  $360^\circ \times f \times 48/f_s = 360^\circ \times 1000 \times 48/192000 = 90^\circ$ at 1 kHz, while its gain stays
  right.

With a reference input the alignment reads the reference, which carries the whole pilot, so it seldom fails. There a
kept offset matters only for where the steps' windows fall. The settling time, 70 ms by default, absorbs an error of a
few milliseconds, and the ratio of the two inputs cancels the delay in the phase.

The cases, for the user to choose from (nothing is built):

1. **Keep the last good offset.** Kept with its streams' generation and session, the output and the alignment input,
   and the engine's break and underrun counts. A run whose pilot is not found takes it when all of them still match, and
   its result says so ("aligned on run N's offset"). Otherwise the run is refused as now.
2. **A stronger alignment.** A longer pilot, or one more try with a pilot twice as long, before refusing. Since a pilot
   of $N$ frames gains $10\log_{10} N$ against white noise, doubling it gains 3 dB. A correlation weighted by the phase
   transform (Section 51.1) would find a device that passes only part of the band.
3. **A delay entered by hand.** In frames, for the cases where the user knows the path, used in place of the pilot.
"""

ROW = ("| `fra_relative_scale/notes_fra_alignment_fallback.py` | Plan Section 24.6's closing paragraph: where the stepped "
       "run's alignment is made, when it fails ($-34$ dB per sample, a band-limited device), what the offset holds, the "
       "conditions under which a kept offset could stand in, and the cases for the user. Run from the repository root. | "
       "Historical |\n")


def main():
    raw = PLAN.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if "**When the pilot is not found.**" in t:
        raise SystemExit("the paragraph is there already: nothing written")
    if t.count(ANCHOR) != 1:
        raise SystemExit("the end of Section 24.6 not found once; nothing written")
    t = t.replace(ANCHOR, ANCHOR + ADD, 1)
    PLAN.write_bytes(t.replace("\n", nl).encode("utf-8"))
    raw = README.read_bytes().decode("utf-8")
    rnl = "\r\n" if "\r\n" in raw else "\n"
    r = raw.replace("\r\n", "\n")
    anchor = "| `fra_relative_scale/rewrap_iface_30.py` |"
    i = r.index(anchor)
    j = r.index("\n", i) + 1
    README.write_bytes((r[:j] + ROW + r[j:]).replace("\n", rnl).encode("utf-8"))
    print("plan Section 24.6's paragraph and the README row written")


if __name__ == "__main__":
    main()
