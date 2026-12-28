// The automatic source level of the stepped sine (framework_plan.md, Sections 143 and 143.7; interfaces.md, Section
// 13.11): the rule that sets each point's drive from what the point measured, after the auto gain of HP's 3562A and
// 3563A (the 3563A Operating Manual, Volume I, 03563-90000, p. 5-11, Figure 5-4), as the user chose it. One input (or,
// with two, the difference of the reference and the response, which on the Impedance page is the current times R) is
// held at a target within a band; the drive never passes its ceiling, nor drives the other input past its own; a window
// in which an input overflows is never accepted, and the drive is lowered at once by the level the overflow implies
// (Eq. 525).
//
// The HP source (plan reference [H14]; scanned copy at
// https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/03563-90000%203563A%20Operating%20V1%20Feb90.pdf): chapter
// 5, "Using The Swept Sine Mode", section "Selecting Auto Gain", p. 5-10 (PDF page 191) and the flowchart "Figure 5-4.
// Auto Gain" on p. 5-11 (PDF page 192); the text on p. 5-10 calls the flowchart "Figure 5-2", a slip of the manual.
// The flowchart measures the point at the present source level, calculates the "optimum source level based on
// user-defined reference level and response of device under test", sets the source to that level or to the source
// limit, whichever is lower, and accepts the point when the source is at its maximum, when the reference channel lies
// within SOURCE CHANGE of the reference level, or when the source adjustment has switched direction at this frequency
// point; otherwise it measures again. That loop is auto_level_rule below. The manual gives no formula for the optimum
// level; Eq. 523 (plan Section 143.1) is the plan's own reading of it, exact for a linear device. The count of tries,
// the ceiling on the other input and the rule of no overflow are the plan's additions (Section 143.7), not HP's.
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>

#include "sample.h"

// What is held (code 22's iargs[1]): the response input, the reference input, or the reference less the response.
enum AutoLevelHold : uint32_t { AL_HOLD_RESPONSE = 0, AL_HOLD_REFERENCE = 1, AL_HOLD_DIFFERENCE = 2 };

// How a point ended (row 12 of the stepped table): in the band; at a ceiling (the drive's or the other input's), where
// no change could bring it closer; at a turn of direction (HP's rule against hunting); at the count of tries; or still
// overflowing at its last try, the point left out with no value (Section 143.7).
enum AutoLevelMark : uint32_t { AL_IN_BAND = 0, AL_AT_CEILING = 1, AL_TURNED = 2, AL_TRIES = 3, AL_CLIPPED = 4 };

// Code 22's setting for the next stepped run (Section 143.7's defaults).
// Every default below is a value the user set in plan Section 143.7, each the popup's default and editable there: the
// target -1 dBFS at the input held, the band +-2 dB about it, the drive's ceiling and the other input's ceiling
// -0.5 dBFS, the start "at the drive's ceiling less 15 dB" (-0.5 - 15 = -15.5 dBFS), and at most 4 measurements of a
// point. The band's top, -1 + 2 = +1 dBFS, lies past full scale; Section 143.7 keeps it and adds the rule of no
// overflow instead, because a clipped window reads too low and could otherwise fall inside the band.
struct AutoLevelSettings {
    bool on = false;
    uint32_t hold = AL_HOLD_RESPONSE;
    double target_dbfs = -1.0;          // the level held, dBFS (peak of the fundamental)
    double band_db = 2.0;               // the band about the target, ± dB
    double ceiling_dbfs = -0.5;         // the drive never above it, dBFS
    double other_ceiling_dbfs = -0.5;   // the other input(s) never above it, dBFS
    double start_dbfs = -15.5;          // the first point's drive, dBFS
    uint32_t tries = 4;                 // measurements of a point at most; 0: no count
};

// The level of a sine of peak A > 1 FS whose window has the share p of its samples at full scale (Eq. 525):
// p = 1 - (2/pi) asin(1/A), so A = 1 / sin(pi (1 - p) / 2), in dBFS. A share of 1 (every sample) gives +60 dBFS.
//
// Derivation (plan Section 143.7, Eq. 525): the sine A sin(theta) reaches full scale where |sin(theta)| >= 1/A. In the
// quarter period theta in [0, pi/2] that is theta in [asin(1/A), pi/2], a share (pi/2 - asin(1/A)) / (pi/2) =
// 1 - (2/pi) asin(1/A) of the quarter; by symmetry the same share holds for the whole period, and for a window of many
// periods sampled at frequencies unrelated to the rate it is also the expected share of the samples. Solving for A:
// asin(1/A) = (pi/2)(1 - p), so A = 1 / sin(pi (1 - p) / 2), and the level is 20 log10 A = -20 log10 sin(...). The plan
// checks it: +1 dBFS gives p = 30.0 %, +3 dBFS 49.9 %. It holds for a sine clipped by the input; on a waveform already
// distorted it is an estimate, which the band's rule corrects at the next try.
// The cut at sin(...) <= 1e-3 avoids the logarithm of 0 when every sample is at full scale (p = 1): it caps the
// level at -20 log10(1e-3) = +60 dBFS, an amplitude of 1000 FS, reached for p >= 1 - (2/pi) asin(1e-3) = 0.99936.
// The cap is a design choice: a drive lowered by 60 dB is far below the level that clipped, so the next try reads a
// level the rule can work with.
inline double auto_level_from_share(double p) {
    const double kPi = 3.14159265358979323846;
    const double s = std::sin(kPi * (1.0 - std::clamp(p, 0.0, 1.0)) / 2.0);
    return s > 1e-3 ? -20.0 * std::log10(s) : 60.0;
}

// The share of the samples of one channel at full scale, by the engine's test of a clipped window, which takes the
// input's sample format (sample_at_full_scale, sample.h; fra_run.cpp's `clipped`): for a 16-bit input its two rail
// codes, +32767 / 32768 and -1; for the other formats |x| >= 0.99999, 1 - 1e-5 or -0.000087 dBFS, where the positive
// rail of a 24-bit stream, (2^23 - 1) / 2^23 = 0.99999988, and of a 32-bit stream lie above the threshold, so that both
// rails count. Until the share took the format it used 0.99999 for every format, which lies above a 16-bit stream's
// positive rail, 32767 / 32768 = 0.999969: a symmetric clip of a 16-bit input was then counted at half its share and
// Eq. 525 below set its level too low. `format` is a SampleFormat; FMT_UNKNOWN takes the other formats' threshold.
inline double auto_level_share(const float* data, uint32_t stride, uint64_t frames, uint32_t format) {
    if (frames == 0) return 0.0;
    uint64_t n = 0;
    for (uint64_t i = 0; i < frames; ++i)
        if (sample_at_full_scale(data[i * stride], format)) ++n;
    return static_cast<double>(n) / static_cast<double>(frames);
}

// One try of a point. Levels in dBFS, the peak of the fundamental (20 log10 of its amplitude in FS); a level of an
// input that overflowed comes from its share at full scale (auto_level_from_share) and `overflow` is set.
struct AutoLevelReading {
    // -400 dBFS stands for "no level measured" (fra_run.cpp's level_db_of returns it for an amplitude that is 0 or
    // not finite): 1e-20 FS, far below any converter's floor (one LSB of 24 bits is 2^-23 FS, -138 dBFS), so a
    // missing level asks the rule for the largest raise, which the ceilings then bound, while all arithmetic stays
    // finite.
    double held_dbfs = -400.0;
    double other_dbfs = std::numeric_limits<double>::quiet_NaN();  // the largest of the other inputs; NaN: none
    bool overflow = false;  // an input reached full scale in the window: the try is never accepted
};

// The point being measured: its drive, its tries so far and the direction of its last change (+1 up, -1 down, 0 none
// yet; an overflow's lowering is not a direction, the user's choice).
struct AutoLevelPoint {
    double drive_dbfs = 0.0;
    uint32_t tries = 0;
    int direction = 0;
};

// The rule's answer to one try.
struct AutoLevelDecision {
    bool done = false;      // the point ends here (accepted, or left out with AL_CLIPPED)
    uint32_t mark = AL_IN_BAND;
    double next_dbfs = 0.0; // the drive for the next try of this point, or, when done, the next point's first drive
};

// The level the drive needs for the target (Eq. 523, L_out' = L_out + L_t - L_in), under the drive's ceiling and under
// the level that puts the other input at its ceiling.
// Derivation (plan Section 143.1): with G the path's gain in dB from the drive to the input held, L_in = L_out + G.
// The drive that puts that input at the target L_t is L_out' = L_t - G = L_out + L_t - L_in; for a linear device one
// correction suffices. The same algebra with the other input's reading and its ceiling gives the second bound
// drive + other_ceiling - other.
inline double auto_level_wanted(const AutoLevelSettings& s, double drive, const AutoLevelReading& r) {
    const double held = std::max(r.held_dbfs, -400.0);
    double next = std::min(drive + s.target_dbfs - held, s.ceiling_dbfs);
    if (std::isfinite(r.other_dbfs)) next = std::min(next, drive + s.other_ceiling_dbfs - r.other_dbfs);
    return next;
}

// One try's decision (Section 143.7), counting the try:
//   - an overflow: the drive lowered to Eq. 523's level from the overflowing input's true level, not a direction; at
//     the last try the point is left out (AL_CLIPPED);
//   - in the band, the other input at or under its ceiling: accepted (AL_IN_BAND);
//   - no change possible (the drive already at the level a ceiling allows): accepted there (AL_AT_CEILING);
//   - the change turning back from this point's last one: accepted (AL_TURNED);
//   - the last try: accepted (AL_TRIES);
//   - otherwise measured again at the new drive.
// When done, next_dbfs is Eq. 523's level from this try, the next point's first drive (HP's prediction from the point
// before).
inline AutoLevelDecision auto_level_rule(const AutoLevelSettings& s, AutoLevelPoint& pt, const AutoLevelReading& r) {
    // 0.05 dB is an amplitude ratio of 10^(0.05/20) = 1.0058, a change of 0.58 %. Plan Section 143.8 states the value
    // (a point is kept at a ceiling when Eq. 523's level differs from the drive by less than 0.05 dB) as a design
    // choice: small against the band (+-2 dB by default) and large against the rounding of the levels, so that a
    // drive already at its ceiling is recognised as one.
    constexpr double kSame = 0.05;  // dB: a change smaller than this is none
    AutoLevelDecision d;
    ++pt.tries;
    // the count set, or 200 tries where none is set, so that a point always ends
    // (plan Section 143.8: "The tries are at most the count set, or 200 where the count is 0, so that every point
    // ends"). The value 200 itself is a design choice.
    const bool last = (s.tries > 0 && pt.tries >= s.tries) || pt.tries >= 200;
    const double next = auto_level_wanted(s, pt.drive_dbfs, r);
    d.next_dbfs = next;
    if (r.overflow) {
        if (last) {
            d.done = true;
            d.mark = AL_CLIPPED;
            return d;
        }
        pt.drive_dbfs = std::min(next, pt.drive_dbfs);  // lowered, never raised, by an overflow
        d.next_dbfs = pt.drive_dbfs;
        return d;
    }
    const bool other_ok = !std::isfinite(r.other_dbfs) || r.other_dbfs <= s.other_ceiling_dbfs + kSame;
    // The 1e-9 dB is a rounding guard: a level that lies exactly on the band's edge, computed through logarithms,
    // can come out a few units in the last place outside it, and it is meant to count as in the band.
    if (std::abs(r.held_dbfs - s.target_dbfs) <= s.band_db + 1e-9 && other_ok) {
        d.done = true;
        d.mark = AL_IN_BAND;
        return d;
    }
    const double change = next - pt.drive_dbfs;
    if (std::abs(change) < kSame) {
        d.done = true;
        d.mark = AL_AT_CEILING;
        return d;
    }
    const int direction = change > 0.0 ? 1 : -1;
    if (pt.direction != 0 && direction != pt.direction) {
        d.done = true;
        d.mark = AL_TURNED;
        return d;
    }
    if (last) {
        d.done = true;
        d.mark = AL_TRIES;
        return d;
    }
    pt.direction = direction;
    pt.drive_dbfs = next;
    return d;
}

// A setting the rule can work with: finite levels from -200 to 0 dBFS, a band above 0 and at most 40 dB, the start at or
// under the drive's ceiling, at most 100 tries. The caller checks the drive's ceiling against the output's level limit.
// The limits -200 dBFS, 40 dB and 100 tries are design choices of the build, the command's valid range
// (interfaces.md, Section 13.11). 0 dBFS is the top because a level above full scale cannot be played or read.
inline bool auto_level_valid(const AutoLevelSettings& s) {
    return s.hold <= AL_HOLD_DIFFERENCE && std::isfinite(s.target_dbfs) && s.target_dbfs <= 0.0 &&
           std::isfinite(s.band_db) && s.band_db > 0.0 && s.band_db <= 40.0 && std::isfinite(s.ceiling_dbfs) &&
           s.ceiling_dbfs <= 0.0 && std::isfinite(s.other_ceiling_dbfs) && s.other_ceiling_dbfs <= 0.0 &&
           std::isfinite(s.start_dbfs) && s.start_dbfs <= s.ceiling_dbfs && s.start_dbfs >= -200.0 &&
           s.target_dbfs >= -200.0 && s.ceiling_dbfs >= -200.0 && s.tries <= 100;
}
