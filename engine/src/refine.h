// Automatic refinement of a stepped measurement (framework_plan.md, Section 108): the HP 3563A's auto resolution (its
// operating manual, 03563-90000, p. 5-29, Figure 5-12; plan reference [H14]) with the plan's additions, shared by the
// FRA's stepped sine (fra_run.cpp, passes inside one run) and the Sweeps page's loop (gateway/src/sweeper.cpp).
//
// The source: Hewlett-Packard, "HP 3563A Control Systems Analyzer Operating Manual", Volume I, part number
// 03563-90000, February 1990, chapter 5 ("Using The Swept Sine Mode"), section "Auto Resolution", p. 5-29 with its
// Figure 5-12, "Auto Resolution" (scanned copy at
// https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/03563-90000%203563A%20Operating%20V1%20Feb90.pdf,
// page 210 of the PDF). The flowchart measures a point, compares it with the previous one, and asks "Does Change From
// Past to Present Exceed Max Allowable Change? (2 dB)"; if so it increases the resolution "By Factor Based on Transfer
// Function Variance", never beyond "100X Specified Resolution"; if not it adjusts the spacing to anticipate the change
// at the next point. What the code takes from it is the 2 dB test between neighbours (T below) and the limit of the
// finest spacing to a fixed fraction of the set spacing (R below, 100 on the 3563A). The manual gives no formula for
// its "factor based on transfer function variance"; the number of points inserted, the noise margin, the extreme, phase
// and trend tests and the cap are the plan's own (Sections 108.3 to 108.10), not HP's.
//
// The measured points lie on a position u, ln f for a frequency or the level in dB for a level, with a quantity L in dB
// each (the FRA's H1 magnitude, a sweep's gain or THD+N). One call judges every interval between neighbouring points
// and returns the positions to measure next, evenly spaced on u inside the intervals it splits:
//
//   the 3563A's test   |L_b - L_a| > max(T, k s_d)                                              (plan Eq. 440)
//   the phase test     |wrap(phi_b - phi_a)| > max(P, k s_phi), when turned on                   (Eq. 441)
//   the trend test     |L_b - (L_a + s (u_b - u_a))| > max(T, k s_d), s the previous interval's
//                      slope, in place of the 3563A's test on every interval but the first, when on (Eq. 442)
//   the extreme test   (L_a - L_p)(L_q - L_b) < 0 with each side's change > max(T/4, k s), p and q the points
//                      outside a and b: an extreme lies inside, and the interval is bisected   (Eq. 443)
//
// with s_d = sqrt(s_a^2 + s_b^2) the scatter of the difference of the two points' levels (Eq. 444; a point's s from its
// SNR, refine_sigma_db) and s_phi the same for the phase. An interval split by a change gets ceil(change / T) - 1 points
// (at least one; the phase test's change counted as T times its turn over P), and no part of a split interval is finer
// than the finest spacing, a fraction 1/R of the grid's spacing in u: an interval narrower than two finest spacings is
// never split. (The design's model, scripts_archive/auto_refinement/refinement_numbers.py, bisected an interval just
// wider than one finest spacing, leaving parts down to half of it; plan Section 108.10.) At most `room` positions are
// returned: the intervals with the largest changes first.
//
// The decided defaults (plan Sections 108.9 and 108.10, the user's settings): T = 2 dB, R = 200, k = 3, a cap of 200
// points added, the phase test off with P = 30 degrees, the trend test off. R = 200, finer than the 3563A's 100, gives
// the accuracy the design's model had at 100 (plan Section 108.10, Table 265), which the user chose.
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <vector>

struct RefineSettings {
    bool on = false;
    double threshold_db = 2.0;  // T, the 3563A's
    double finest = 200.0;      // R: no part of a split interval finer than 1/R of the grid's spacing (the 3563A's 100)
    double k = 3.0;             // the noise margin, standard deviations of the difference's scatter
    int64_t cap = 200;          // points added at most; 0: no cap
    bool phase = false;         // the phase test
    double phase_deg = 30.0;    // its P
    bool trend = false;         // the trend test in place of the 3563A's
};

struct RefinePoint {
    double u;          // ln f, or a level in dB
    double level_db;   // the quantity compared, dB; NaN where none was measured
    double phase_deg;  // NaN where none
    double sigma_db;   // the scatter of level_db; 0 or NaN where unknown
};

// A point's scatter in dB from its SNR in dB as the FRA estimates it (plan Section 45.2, Eq. 157: |H|^2 over the
// variance of the mean): the magnitude's in-phase part has half the variance, so s = (20 / ln 10) / sqrt(2 SNR) =
// 6.142 / sqrt(SNR) (plan Eq. 444). NaN in, 0 out (no margin).
//
// Derivation (plan Eqs. 154, 155 and 444): let the estimate be H + dH with dH a circular complex error,
// E|dH|^2 = |H|^2 / SNR. Circular means the components along H and across H each carry half of that variance. To first
// order |H + dH| = |H| (1 + Re(dH / H)), so the relative magnitude error Re(dH / H) has the standard deviation
// sqrt((1/2) / SNR) = 1 / sqrt(2 SNR). In dB, L = 20 log10 |H| = (20 / ln 10) ln |H|, so dL = (20 / ln 10) d|H| / |H|
// and s = (20 / ln 10) / sqrt(2 SNR). Substituting 20 / ln 10 = 8.68589 and 1 / sqrt(2) = 0.707107 gives
// s = 6.14185 / sqrt(SNR) dB; at an SNR of 20 dB (100) that is 0.614 dB, as plan Table 258 lists.
inline double refine_sigma_db(double snr_db) {
    if (!std::isfinite(snr_db)) return 0.0;
    const double snr = std::pow(10.0, snr_db / 10.0);
    return 20.0 / std::log(10.0) / std::sqrt(2.0 * snr);
}

// The phase's scatter in degrees for a level scatter s in dB from the same SNR: 1 / sqrt(2 SNR) rad against
// (20 / ln 10) / sqrt(2 SNR) dB, so s_phi = s (180 / pi) / (20 / ln 10).
// The across-H component Im(dH / H) is the phase error in radians, with the same standard deviation 1 / sqrt(2 SNR) as
// the in-phase part above (plan Eq. 155); dividing the two expressions removes the SNR. Numerically s_phi = 6.5964 s:
// 1 dB of level scatter goes with 6.6 degrees of phase scatter.
inline double refine_phase_sigma_deg(double sigma_db) {
    const double pi = 3.14159265358979323846;
    return sigma_db * (180.0 / pi) / (20.0 / std::log(10.0));
}

// The positions to measure next among `pts` (sorted by u, strictly increasing), for a grid whose own spacing in u is
// grid_step; at most `room` of them (room < 0: no limit), sorted by u.
inline std::vector<double> refine_positions(const std::vector<RefinePoint>& pts, double grid_step,
                                            const RefineSettings& s, int64_t room) {
    std::vector<double> out;
    const size_t n = pts.size();
    if (n < 2 || !(grid_step > 0.0) || !(s.threshold_db > 0.0) || !(s.finest >= 1.0) || room == 0) return out;
    const double T = s.threshold_db;
    const double min_u = grid_step / s.finest;
    const auto sig = [](const RefinePoint& p) { return std::isfinite(p.sigma_db) ? p.sigma_db : 0.0; };
    const auto margin = [&](const RefinePoint& a, const RefinePoint& b) {
        return s.k * std::sqrt(sig(a) * sig(a) + sig(b) * sig(b));
    };
    struct Split {
        size_t i;
        double weight;
        int64_t m;
    };
    std::vector<Split> splits;
    for (size_t i = 0; i + 1 < n; ++i) {
        const RefinePoint& a = pts[i];
        const RefinePoint& b = pts[i + 1];
        const double span = b.u - a.u;
        // whole finest spacings in the interval: below two, any split would leave a part finer than the finest spacing
        // The 1e-9 is a rounding guard, not a tolerance of the rule: an interval of exactly m finest spacings (for
        // instance a grid spacing split into R equal parts) can come out as m - 1e-15 relative after the logarithms and
        // the division, and floor would then count only m - 1. Any quantity of 1e-9 of a finest spacing lies far below
        // what a frequency or level could be set to.
        const double fit = std::floor(span / min_u + 1e-9);
        if (!(fit >= 2.0)) continue;
        // a quantity without levels (the Sweeps page comparing the phase) leaves the level tests out
        const bool levels = std::isfinite(a.level_db) && std::isfinite(b.level_db);
        const bool phases = s.phase && s.phase_deg > 0.0 && std::isfinite(a.phase_deg) && std::isfinite(b.phase_deg);
        if (!levels && !phases) continue;
        bool split = false;
        double weight = 0.0;
        bool bisect = false;
        // the 3563A's test, or the trend test in its place on every interval but the first
        if (levels) {
            const double noise = margin(a, b);
            if (s.trend && i > 0 && std::isfinite(pts[i - 1].level_db) && a.u > pts[i - 1].u) {
                const RefinePoint& p = pts[i - 1];
                const double slope = (a.level_db - p.level_db) / (a.u - p.u);
                const double miss = std::fabs(b.level_db - (a.level_db + slope * span));
                if (miss > std::max(T, noise)) {
                    split = true;
                    weight = miss;
                }
            } else {
                const double change = std::fabs(b.level_db - a.level_db);
                if (change > std::max(T, noise)) {
                    split = true;
                    weight = change;
                }
            }
        }
        // the phase test, the turn wrapped to the nearest whole turn
        // wrap(x) = ((x + 180) mod 360) - 180 maps any difference into [-180, 180): fmod keeps the sign of its first
        // argument, so a negative remainder is moved up by one turn before the 180 is taken off again; the test then
        // uses the magnitude |wrap(phi_b - phi_a)| (plan Eq. 441).
        if (phases) {
            double d = std::fmod(b.phase_deg - a.phase_deg + 180.0, 360.0);
            if (d < 0.0) d += 360.0;
            const double turn = std::fabs(d - 180.0);
            const double phase_noise = s.k * std::sqrt(std::pow(refine_phase_sigma_deg(sig(a)), 2) +
                                                       std::pow(refine_phase_sigma_deg(sig(b)), 2));
            if (turn > std::max(s.phase_deg, phase_noise)) {
                split = true;
                weight = std::max(weight, T * turn / s.phase_deg);
            }
        }
        // the extreme test: the outer neighbours slope towards the interval from both sides
        // (plan Section 108.3, Eq. 443). The margin T / 4, 0.5 dB at the default T = 2 dB, is the plan's choice: it
        // "keeps a flat response's small wiggles from splitting it", and with it the 64 test positions of plan
        // Table 257 kept the resonances' worst errors to 0.082 and 0.074 dB and the notch's to 3.10 dB.
        if (!split && levels && i > 0 && i + 2 < n) {
            const RefinePoint& p = pts[i - 1];
            const RefinePoint& q = pts[i + 2];
            if (std::isfinite(p.level_db) && std::isfinite(q.level_db)) {
                const double into = a.level_db - p.level_db;
                const double outof = q.level_db - b.level_db;
                if (into * outof < 0.0 && std::fabs(into) > std::max(T / 4.0, margin(p, a)) &&
                    std::fabs(outof) > std::max(T / 4.0, margin(b, q))) {
                    split = true;
                    weight = T;
                    bisect = true;
                }
            }
        }
        if (!split) continue;
        // Points in proportion to the change (plan Eq. 440 and Section 108.9, item 3): m = ceil(change / T) - 1 points
        // cut the interval into m + 1 parts, so that each part's share of a change spread evenly over the interval is
        // change / (m + 1) <= T. A change between T and 2T thus gets one point (bisection), between 2T and 3T two.
        int64_t m = bisect ? 1 : std::max<int64_t>(1, static_cast<int64_t>(std::ceil(weight / T)) - 1);
        m = std::min(m, static_cast<int64_t>(fit) - 1);  // no sub-interval finer than the finest spacing
        splits.push_back({i, weight, m});
    }
    // within the room, the largest changes first
    if (room > 0) {
        int64_t total = 0;
        for (const Split& sp : splits) total += sp.m;
        if (total > room) {
            std::stable_sort(splits.begin(), splits.end(),
                             [](const Split& x, const Split& y) { return x.weight > y.weight; });
            int64_t left = room;
            std::vector<Split> kept;
            for (Split sp : splits) {
                if (left <= 0) break;
                sp.m = std::min(sp.m, left);
                left -= sp.m;
                kept.push_back(sp);
            }
            splits.swap(kept);
        }
    }
    // The positions evenly spaced on u, u_a + (u_b - u_a) j / (m + 1) for j = 1 .. m: on u = ln f this is
    // f_j = f_a (f_b / f_a)^(j / (m + 1)), plan Eq. 440, a geometric spacing like the grid's own.
    for (const Split& sp : splits) {
        const double ua = pts[sp.i].u, span = pts[sp.i + 1].u - ua;
        for (int64_t j = 1; j <= sp.m; ++j) out.push_back(ua + span * static_cast<double>(j) / (sp.m + 1));
    }
    std::sort(out.begin(), out.end());
    return out;
}
