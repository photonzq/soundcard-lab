"""Plan Section 57: the limits the user picked from limits_review.md, removed, with the bound each keeps (Table 117);
and limits_review.md's Removed table extended. Run once from notes/framework; refuses if an anchor is missing or
Table 117 is taken."""

from pathlib import Path

HERE = Path(__file__).resolve().parent.parent.parent
PLAN = HERE / "framework_plan.md"
REVIEW = HERE / "limits_review.md"

BLOCK = r"""**The limits the user picked.** From the overview the user chose to remove the FRA's and the Impedance page's step
timing, frequency and level ranges and sweep and sequence lengths; the main page's setting caps; the generator's; the
Sweeps page's; and, of the fixed buffers, to enlarge the scope's span ten times (to 10 s), its points sixteen times
(to 131072) and the spectrum's FFT two times (to 524288), the other buffers staying. Table 117 lists what changed and
the bound each keeps. Two of the old caps turned out to guard something real, and the guard was kept where the cost
arises rather than in the setting: the cycle-mode table now keeps any number of harmonics, and each frame still sums
at most 2047 of them (the 4096-sample table of before allowed as many; one complex multiply per harmonic and frame in
the render thread); the histogram's time may be any length, kept in at most 100 blocks of
$\max(0.1\ \mathrm{s}, T/100)$, so that an hour costs 100 blocks instead of 36000, with blocks over 512 MB refused. Where an old cap was the
only check against a frame count overflowing 64 bits, a bound of $10^9$ s stays.

*Table 117. The limits the user picked, removed: the old range, the bound kept and why. Scripts:
`scripts_archive/limits/`.*

| Where | Setting | Was | Now | Bound kept |
|---|---|---|---|---|
| FRA, Impedance | Stepped-sine settle | 10 to 2000 ms | 5 ms or more | the 5 ms ramp a step's settle holds |
| FRA, Impedance | Minimum dwell | 50 to 2000 ms | above 0 | the input ring (16 periods of the start frequency included) |
| FRA | Start frequency | 10 Hz or more | above 0 Hz | Nyquist for the stop |
| FRA | Stop above start | 10 Hz above (sweeps, external) | above | — |
| FRA, Impedance | Stimulus | −75 dBFS or more | any finite level | the level limit, full scale |
| FRA | Sweep length | 0.25 to 8 s | above 0 | the input ring |
| FRA | Decay tail | 0.05 to 5 s | above 0 | the impulse result (524288 frames), the ring |
| FRA | Sequence order | 10 to 17 | 4 to 20 | the noise table's 16 samples, the MLS taps; the period inside the impulse result |
| FRA | Trigger timeout | 0.25 to 60 s | above 0 | — |
| FRA | Swept record | $2^{20}$ frames | any | the input ring |
| Impedance | Frequencies | 1 Hz to 1 MHz | above 0 | Nyquist (the engine's) |
| Main page | Scope holdoff | 0 to 1 s | 0 or more | — |
| Main page | Measurement harmonics | 1 to 50 | 1 or more | the band's top and Nyquist |
| Main page | Spectrum overlap | 0 to 0.875 | 0 to below 1 | the hop at least one frame |
| Main page | Average count / time | 1 to $10^7$ / 1 ms to 86400 s | up to $2^{32} - 1$ / above 0 | the engine's 32-bit count |
| Main page | Scope average count | 0 to $10^6$ | up to $2^{32} - 1$ | the engine's 32-bit count |
| Main page | Spectrogram FFT | 256 to 16384 | 16 to $2^{24}$ | a row's bytes times the rows a second stay the same at any length |
| Meters page | Histogram bins / time | 64 to 4096, powers of two / 0, 1 or 10 s | any / any | blocks within 512 MB |
| All pages | Display rate | 0 to 120 frames a second | 0 or more | — |
| Main page | Scope span | 1 s | 10 s | the input ring less 0.1 s (`live_max_trace_frames`) |
| Main page | Scope points | 8192 a channel | 131072 | the scope slot |
| Main page | Spectrum FFT | 262144 | 524288 | the spectrum slot (`kMaxNfft`) |
| Generator | File playback gain | +20 dB | any finite gain | the output's level limit |
| Generator | Pass-through gain | −60 dB floor | none | its gain limit |
| Generator | Pass-through gain limit / margin | −60 to 40 dB / 0 to 50 ms | any finite / up to half the ring | the input ring, as the latency |
| Generator | Native table | 262144 samples | 32-bit length | memory |
| Generator | Cycle table | 3 to 4096 samples | 3 or more | at most 2047 harmonics a frame |
| Generator | Noise and multitone period offered | 4096 to 262144 | 16 to 4194304 | a power of two from 16 (the engine) |
| Generator | Duty | 1 to 99 % | 0 to 100 % (the engine takes the open interval) | — |
| Sweeps page | Steps | 2000 | $10^7$ | a memory guard |
| Sweeps page | Settle / dwell | 10 ms to 10 s / 20 ms to 5 s | 0 s or more / above 0 | the input ring for the dwell, refused when the run opens it |
| Sweeps page | Levels | −140 to 0 dBFS | at or below 0 dBFS | full scale |
| Sweeps page | Field ranges | level step, points per decade, THD+N target and stops | open | — |

The checks that tested the old refusals now test values the new rules still refuse (a case the rules accept would start
a run inside `dsp_checks`), and the reference data of the Impedance service, the main page and the Sweeps page keeps
the values that used to be cut (a settle of 1 ms becomes 5 ms, a dwell of $10^9$ ms stays, an overlap of 0.9, a time of
$10^9$ s, 70 harmonics, 27000000 averages, 524288 points, 10000 scope points for 5000 pixels). The checks added cover
the histogram's blocks (50 of 0.1 s for 5 s; 100 of 36 s for an hour), a cycle table of 5000 samples (2499 harmonics
kept) and the memory guards. All 29 gateway check programs, the engine's diagnostic checks and all 23 page checks pass.
Kept as they were: the periods averaged (1 to 65535, 16 bits of the start command), the names, files and histories,
the other fixed buffers (tones, sources, filters, harmonics, lock-in, meters above 16 channels, the command record's
fields) and the page-only histories but the Impedance strip.

"""


def main():
    raw = PLAN.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    if "*Table 117." in s:
        raise SystemExit("Table 117 is taken; renumber first")
    start = s.index("## 57. The stepped sine with any number of points")
    end = s.index("## 58.", start)  # the end of Section 57 (Sections 58 to 60 followed it on main)
    s = s[:end] + BLOCK + s[end:]
    PLAN.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", PLAN.name)

    raw = REVIEW.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    a = "| Steps of a stepped-sine source | 1024 | `engine/src/generator.h` (`kMaxSteps`) | allocated to the run's length |\n"
    if s.count(a) != 1:
        raise SystemExit("review: the Removed table's last row not found")
    rows = ("| The user's picks: the FRA's and the Impedance page's timing, frequency, level, sweep and sequence ranges; the "
            "main page's setting caps; the generator's; the Sweeps page's | see group A | as listed there | removed, each "
            "keeping only its genuine bound (plan Section 57, Table 117) |\n"
            "| Scope span, scope points, spectrum FFT | 1 s, 8192, 262144 | `engine_main.cpp`, `main_page.cpp` | 10 s, "
            "131072, 524288 (the user's sizes; plan Section 57) |\n")
    s = s.replace(a, a + rows)
    b = "The 127-point limit of the stepped sine and the 1024-step limit of the generator's step schedule under it are removed\n(framework_plan.md, Section 57). The others are open: the user decides which to remove."
    if s.count(b) != 1:
        raise SystemExit("review: the status sentence not found")
    s = s.replace(b, "The 127-point limit of the stepped sine and the 1024-step limit of the generator's step schedule under it are removed\n"
                     "(framework_plan.md, Section 57), and so are the limits the user picked from groups A and B (Table 117 there).\n"
                     "The tables below are the survey as it was taken; the rows removed since are those of the Removed table.")
    REVIEW.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", REVIEW.name)


if __name__ == "__main__":
    main()
