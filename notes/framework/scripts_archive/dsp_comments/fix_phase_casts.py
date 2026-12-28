"""Fixes the out-of-range conversions to 64-bit phases that the comment pass found (each was described in a comment
and left undefined):
- phase_of_rad (lockin.cpp, feedback.cpp) and phase_of (generator.cpp): a negative angle smaller in size than about
  2^-54 cycle reduced to a fraction of exactly 1.0, and 1.0 x 2^64 does not fit a uint64_t; a NaN or infinite angle
  reached the cast as NaN. The fraction is now 0 unless it lies in [0, 1).
- pll.cpp, the start of tracking after acquisition: the same edge in its fraction of a cycle.
- pll.cpp, the phase advance: the correction was converted to int64_t without a bound, undefined once
  |corr| >= 1/2 cycle per frame (a loop running long on a signal it cannot follow) or NaN (a NaN reaching the detector);
  it is now clamped into (-1/2, 1/2) and a NaN gives no correction.
- lockin.cpp, lockin_pll_problem: a start frequency at or above fs / 2 is refused, which keeps delta0 * 2^64 below
  2^63 (it did not check it, and a start at or above fs overflowed the conversion).
Keeps each file's line ends; refuses unless each passage occurs once. Run from the repository root.
"""
import sys

EDITS = {
    "engine/src/lockin.cpp": [
        ("""// An angle in radians as a 64-bit phase: its fraction of a cycle in [0, 1) times 2^64 (kTwoTo64, nco.h).
// For a negative angle smaller in size than about 1e-16 cycle, cycles - floor(cycles) rounds to exactly 1.0, and
// 1.0 x 2^64 does not fit a uint64_t, so the cast is then undefined ([conv.fpint] paragraph 1 of the C++20 draft
// N4861); such an angle should come out as phase 0.
static uint64_t phase_of_rad(double rad) {
    double cycles = rad / (2.0 * kPi);
    cycles -= std::floor(cycles);
    return static_cast<uint64_t>(cycles * kTwoTo64);
}""",
         """// An angle in radians as a 64-bit phase: its fraction of a cycle in [0, 1) times 2^64 (kTwoTo64, nco.h).
// For a negative angle smaller in size than about 1e-16 cycle, cycles - floor(cycles) rounds to exactly 1.0, and
// 1.0 x 2^64 does not fit a uint64_t, which would make the cast undefined ([conv.fpint] paragraph 1 of the C++20 draft
// N4861); a NaN or infinite angle would reach the cast as NaN. Such an angle comes out as phase 0: the fraction is
// taken as 0 unless it lies in [0, 1), the test written so that a NaN fails it.
static uint64_t phase_of_rad(double rad) {
    double cycles = rad / (2.0 * kPi);
    cycles -= std::floor(cycles);
    if (!(cycles >= 0.0 && cycles < 1.0)) cycles = 0.0;
    return static_cast<uint64_t>(cycles * kTwoTo64);
}"""),
        ("""    if (!(c->bandwidth > 0.0)) return "loop bandwidth must be above 0";
    return nullptr;""",
         """    if (!(c->bandwidth > 0.0)) return "loop bandwidth must be above 0";
    // A start frequency (0: from the zero crossings) must lie below fs / 2: the oscillator's step delta0 * 2^64
    // (pll.cpp) is then below 2^63 and fits its conversion, and a tone at or above fs / 2 is not one the input holds.
    if (!(c->f_start >= 0.0 && c->f_start < 0.5 * k->fs)) return "start frequency must be below half the sample rate";
    return nullptr;"""),
    ],
    "engine/src/feedback.cpp": [
        ("""// The same edge applies: a negative angle smaller in magnitude than about 2^-54 cycles reduces to turns = 1.0, and
// 2^64 does not fit uint64_t.
uint64_t phase_of_rad(double rad) {
    double turns = rad / (2.0 * kPi);
    turns -= std::floor(turns);
    return static_cast<uint64_t>(turns * 18446744073709551616.0);
}""",
         """// The same edge applies: a negative angle smaller in magnitude than about 2^-54 cycles reduces to turns = 1.0, and
// 2^64 does not fit uint64_t; such an angle, and a NaN or infinite one, comes out as phase 0 (the fraction is taken as
// 0 unless it lies in [0, 1), a test that a NaN fails).
uint64_t phase_of_rad(double rad) {
    double turns = rad / (2.0 * kPi);
    turns -= std::floor(turns);
    if (!(turns >= 0.0 && turns < 1.0)) turns = 0.0;
    return static_cast<uint64_t>(turns * 18446744073709551616.0);
}"""),
    ],
    "engine/src/generator.cpp": [
        ("""// cycles - floor(cycles) = 1 - tiny, which rounds to exactly 1.0, and 1.0 * 2^64 does not fit uint64_t (an
// out-of-range conversion, undefined behaviour); gen_mod_phase64 in gen_mod.h avoids this by rounding to a signed
// value instead.
static uint64_t phase_of(double rad) {
    double cycles = rad / (2.0 * kPi);
    cycles -= std::floor(cycles);
    return static_cast<uint64_t>(cycles * kTwoTo64);
}""",
         """// cycles - floor(cycles) = 1 - tiny, which rounds to exactly 1.0, and 1.0 * 2^64 does not fit uint64_t (an
// out-of-range conversion, undefined behaviour); gen_mod_phase64 in gen_mod.h avoids this by rounding to a signed
// value instead. Here the fraction is taken as 0 unless it lies in [0, 1), so that such an angle, and a NaN or
// infinite one, gives phase 0 (the test is written so that a NaN fails it).
static uint64_t phase_of(double rad) {
    double cycles = rad / (2.0 * kPi);
    cycles -= std::floor(cycles);
    if (!(cycles >= 0.0 && cycles < 1.0)) cycles = 0.0;
    return static_cast<uint64_t>(cycles * kTwoTo64);
}"""),
    ],
    "engine/src/pll.cpp": [
        ('#include "pll.h"\n\n#include <cmath>\n', '#include "pll.h"\n\n#include <algorithm>\n#include <cmath>\n'),
        ("""            // 2^64 is the oscillator's 64-bit phase (kTwoTo64 = 2^64, nco.h). If cycles is negative and smaller in size
            // than about 1e-16, frac rounds to exactly 1.0 and 2^64 does not fit a uint64_t: the cast is then
            // undefined ([conv.fpint] paragraph 1 of the C++20 draft N4861); that phase should be 0.
            const double cycles = -0.25 + (static_cast<double>(index + 1) - p->zc_last) / period;
            const double frac = cycles - std::floor(cycles);
            start_tracking(p, f, static_cast<uint64_t>(frac * kTwoTo64), index);""",
         """            // 2^64 is the oscillator's 64-bit phase (kTwoTo64 = 2^64, nco.h). If cycles is negative and smaller in size
            // than about 1e-16, frac rounds to exactly 1.0 and 2^64 does not fit a uint64_t, which would make the cast
            // undefined ([conv.fpint] paragraph 1 of the C++20 draft N4861): that phase is 0, as is the phase of a
            // fraction outside [0, 1) for any other reason (a NaN fails the test).
            const double cycles = -0.25 + (static_cast<double>(index + 1) - p->zc_last) / period;
            double frac = cycles - std::floor(cycles);
            if (!(frac >= 0.0 && frac < 1.0)) frac = 0.0;
            start_tracking(p, f, static_cast<uint64_t>(frac * kTwoTo64), index);"""),
        ("""    const double corr = p->kp * e + p->ki * p->acc;  // cycles per frame""",
         """    double corr = p->kp * e + p->ki * p->acc;  // cycles per frame"""),
        ("""    // frequency correction (f - f_start) / fs, far below one half for a reference below fs / 2. Nothing here bounds
    // acc, though, if the loop runs for long on a signal it cannot follow.
    p->phase +=""",
         """    // frequency correction (f - f_start) / fs, far below one half for a reference below fs / 2. Nothing bounds acc,
    // though, if the loop runs for long on a signal it cannot follow, and a NaN reaching the detector makes corr NaN:
    // so corr is clamped into (-1/2, 1/2) cycle per frame, just inside the range whose conversion is defined, and a
    // NaN gives no correction. The clamp never acts while the loop tracks; when it acts the loop has lost the tone,
    // which the lock test below reports.
    if (!(corr == corr)) corr = 0.0;
    corr = std::clamp(corr, -0.4999999, 0.4999999);
    p->phase +="""),
    ],
}

for path, edits in EDITS.items():
    raw = open(path, "rb").read().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    for old, new in edits:
        if text.count(old) != 1:
            sys.exit(f"refused: {path}: a passage found {text.count(old)} times: {old[:70]!r}")
        text = text.replace(old, new)
    open(path, "wb").write((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("edited", path)
