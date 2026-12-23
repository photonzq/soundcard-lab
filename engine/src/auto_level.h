// The automatic source level of the stepped sine (framework_plan.md, Sections 143 and 143.7; interfaces.md, Section
// 13.11): the rule that sets each point's drive from what the point measured, after the auto gain of HP's 3562A and
// 3563A (the 3563A Operating Manual, Volume I, 03563-90000, p. 5-11, Figure 5-4), as the user chose it. One input (or,
// with two, the difference of the reference and the response, which on the Impedance page is the current times R) is
// held at a target within a band; the drive never passes its ceiling, nor drives the other input past its own; a window
// in which an input overflows is never accepted, and the drive is lowered at once by the level the overflow implies
// (Eq. 525).
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>

// What is held (code 22's iargs[1]): the response input, the reference input, or the reference less the response.
enum AutoLevelHold : uint32_t { AL_HOLD_RESPONSE = 0, AL_HOLD_REFERENCE = 1, AL_HOLD_DIFFERENCE = 2 };

// How a point ended (row 12 of the stepped table): in the band; at a ceiling (the drive's or the other input's), where
// no change could bring it closer; at a turn of direction (HP's rule against hunting); at the count of tries; or still
// overflowing at its last try, the point left out with no value (Section 143.7).
enum AutoLevelMark : uint32_t { AL_IN_BAND = 0, AL_AT_CEILING = 1, AL_TURNED = 2, AL_TRIES = 3, AL_CLIPPED = 4 };

// Code 22's setting for the next stepped run (Section 143.7's defaults).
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
inline double auto_level_from_share(double p) {
    const double kPi = 3.14159265358979323846;
    const double s = std::sin(kPi * (1.0 - std::clamp(p, 0.0, 1.0)) / 2.0);
    return s > 1e-3 ? -20.0 * std::log10(s) : 60.0;
}

// The share of the samples of one channel at or above full scale, the engine's test of a clipped window (|x| >= 0.99999
// in fra_run.cpp's `clipped`).
inline double auto_level_share(const float* data, uint32_t stride, uint64_t frames) {
    if (frames == 0) return 0.0;
    uint64_t n = 0;
    for (uint64_t i = 0; i < frames; ++i)
        if (!(std::abs(data[i * stride]) < 0.99999f)) ++n;
    return static_cast<double>(n) / static_cast<double>(frames);
}

// One try of a point. Levels in dBFS, the peak of the fundamental (20 log10 of its amplitude in FS); a level of an
// input that overflowed comes from its share at full scale (auto_level_from_share) and `overflow` is set.
struct AutoLevelReading {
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
    constexpr double kSame = 0.05;  // dB: a change smaller than this is none
    AutoLevelDecision d;
    ++pt.tries;
    // the count set, or 200 tries where none is set, so that a point always ends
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
inline bool auto_level_valid(const AutoLevelSettings& s) {
    return s.hold <= AL_HOLD_DIFFERENCE && std::isfinite(s.target_dbfs) && s.target_dbfs <= 0.0 &&
           std::isfinite(s.band_db) && s.band_db > 0.0 && s.band_db <= 40.0 && std::isfinite(s.ceiling_dbfs) &&
           s.ceiling_dbfs <= 0.0 && std::isfinite(s.other_ceiling_dbfs) && s.other_ceiling_dbfs <= 0.0 &&
           std::isfinite(s.start_dbfs) && s.start_dbfs <= s.ceiling_dbfs && s.start_dbfs >= -200.0 &&
           s.target_dbfs >= -200.0 && s.ceiling_dbfs >= -200.0 && s.tries <= 100;
}
