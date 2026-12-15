"""framework_plan.md, Section 25: what order tracking is for, from the SR785's manual (pp. 2-55 to 2-57), the 35670A's
technical overview (pp. 9-10) and data sheet (pp. 7-8), and which of its pieces the program has; the reference [H12]
widened to the order analysis pages and [H13] (the technical overview) added. Every passage must match exactly once,
or nothing is written. Run from this folder."""
import sys
from pathlib import Path

PLAN = Path(__file__).resolve().parent.parent / "framework_plan.md"

ANCHOR = "analysers offer and none of the 16 programs does, is built here (Section 28).\n"
PARAGRAPHS = """
**What order tracking is for.** It serves the vibration analysis and preventive maintenance of rotating machines. A
component of the vibration is named by its order, its multiple of the shaft's speed, rather than by its frequency, so
that a vibration at the third order found in a test at 120 RPM, at 6 Hz, can be compared with the third order of a
later test without running the machine at 120 RPM again [H12, p. 2-55]. A tachometer gives the shaft's position with
pulses at fixed angles of the shaft; the 35670A takes 0.5 to 2048 pulses per revolution from 5 to 491 519 RPM, to
±100 ppm [H1, p. 7]. The measurements are of two kinds [H12, p. 2-55]: the order spectrum, an FFT whose axis is in
orders, finds the orders that matter, and the order track records the amplitude and phase of chosen orders against
RPM while the machine runs up from rest to its working speed or runs down. Around them the analysers draw order maps,
spectra against RPM or time; the RPM profile against time; the composite power against RPM; run-up and run-down plots
of an order as Bode or polar plots, with an external trigger or the tachometer as the phase reference; and orbits, one
input's time record against another's over one turn as the speed varies, which serve the balancing of shafts
[H13, pp. 9–10; H12, pp. 2-56 to 2-57]. The order records are computed: the inputs are sampled at a fixed rate and
resampled at fixed angles of the shaft from the tachometer's pulses, a record of $1/\\Delta o$ revolutions giving the
order resolution $\\Delta o$ [H12, p. 2-56]. That replaced the ratio synthesisers and tracking filters of analog order
tracking [H13, p. 9]. The orders and the speed share the analyser's band: on the 35670A the highest order times the
highest speed in revolutions per second, $o_\\mathrm{max} n_\\mathrm{max}/60$ with $n$ in RPM, must not exceed
25.6 kHz on one channel and 12.8 kHz on two, with up to 200 orders, order steps of 1/128 to 1 and a speed that ramps
by at most 1000 RPM a second in real time, typically [H1, p. 8].

Here a tachometer would take one input channel. The program has some of the pieces, none of them tried on a
tachometer's pulses: the frequency counter finds a signal's crossings by interpolation (interface note, Section 18),
as the pulses' times would be found; the lock-in's PLL locks to a tone on an input and its demodulators take
harmonics of the PLL's phase (Section 22), which on the pulses would be a tracking filter for whole orders, the
technique the computed order records replaced; the X–Y window draws one input against another (Section 76), an orbit
without the turn's synchronisation; and the frequency-response page draws Nyquist plots (Section 51.6), the polar
form of a run-up. Missing are the record resampled at fixed angles of the shaft, the order spectrum and the order map
on it, the track against RPM with arming by RPM steps, and a check of them on a known signal.
"""
H12_OLD = ("- [H12] Stanford Research Systems, SR785 Dynamic Signal Analyzer, Operating Manual and Programming Reference, "
           "Revision\n  1.6 (September 2023): the orbit display, channel 2's time record against channel 1's, p. 2-57.\n"
           "  https://www.thinksrs.com/downloads/pdfs/manuals/SR785m.pdf\n")
H12_NEW = ("- [H12] Stanford Research Systems, SR785 Dynamic Signal Analyzer, Operating Manual and Programming Reference, "
           "Revision\n  1.6 (September 2023): order analysis, pp. 2-55 to 2-57, with the orbit display, channel 2's time "
           "record against\n  channel 1's, p. 2-57. https://www.thinksrs.com/downloads/pdfs/manuals/SR785m.pdf\n"
           "- [H13] Keysight Technologies, 35670A Dynamic Signal Analyzer, Technical Overview 5966-3063E, 2 December "
           "2017,\n  Computed Order Tracking (Option 1D0), pp. 9–10 (a distributor's copy).\n"
           "  https://assets.testequity.com/te1/Documents/pdf/keysight/Keysight_5966-3063_Technical_Overview_1025.pdf\n")


def main():
    raw = PLAN.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n")
    if crlf and raw.count("\n") != crlf:
        sys.exit("plan: mixed line endings; nothing written")
    text = raw.replace("\r\n", "\n")
    for old in (ANCHOR, H12_OLD):
        if text.count(old) != 1:
            sys.exit(f"plan: a passage found {text.count(old)} times, expected 1:\n{old[:100]}\nnothing written")
    if "**What order tracking is for.**" in text or "- [H13]" in text:
        sys.exit("plan: the paragraph or [H13] is there already; nothing written")
    long = [l for l in PARAGRAPHS.split("\n") + H12_NEW.split("\n") if len(l) > 120]
    if long:
        sys.exit(f"plan: {len(long)} new lines over 120 characters; nothing written")
    text = text.replace(ANCHOR, ANCHOR + PARAGRAPHS).replace(H12_OLD, H12_NEW)
    PLAN.write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
    print("plan: Section 25's paragraphs on order tracking, [H12] widened, [H13] added")


if __name__ == "__main__":
    main()
