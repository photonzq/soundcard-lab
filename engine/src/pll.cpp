#include "pll.h"

#include <algorithm>
#include <cmath>
#include <cstring>

#include "nco.h"

// pi to 21 significant digits; the literal rounds to the double nearest pi.
static const double kPi = 3.14159265358979323846;

static void set_gains(Pll* p, double f_ref) {
    // For the continuous PI loop with a unity-gain phase detector, the denominator is
    // s^2 + 2 zeta wn s + wn^2. Its one-sided noise bandwidth is wn (zeta + 1/(4 zeta)) / 2.
    // Convert the phase advance from radians/second to cycles/frame. The integral is a running sum of
    // errors sampled once per frame, so ki includes a second factor of 1/fs.
    // In detail (pll.h; plan, Section 22, Eq. 31): K_p = 2 zeta wn rad/s per rad becomes, per frame and in cycles,
    // k_p = K_p / (2 pi fs). The integral term K_i int e dt with int e dt ~= acc / fs (acc the sum of the per-frame
    // errors) adds K_i acc / fs rad/s, which is K_i acc / (2 pi fs^2) cycles per frame, so k_i = wn^2 / (2 pi fs^2).
    // The same formula for wn, as 8 zeta B_L / (4 zeta^2 + 1), is GNSS-SDR's (pll.h gives the file and line).
    const double zeta = 1.0 / std::sqrt(2.0);
    const double wn = 2.0 * p->cfg.bandwidth / (zeta + 1.0 / (4.0 * zeta));
    p->kp = 2.0 * zeta * wn / (2.0 * kPi * p->fs);
    p->ki = wn * wn / (2.0 * kPi * p->fs * p->fs);
    // The phase detector's low-pass: two first-order sections with corner f_pd. The mixer's product holds the wanted
    // term at phi - theta near 0 Hz and an image at the sum frequency, about 2 f_ref (see pll_feed), which must be
    // removed before the angle is taken. The two limits are design choices made when the loop was written (commit
    // 45790646), and this is what each one gives:
    //  - f_pd = 10 B_L keeps the detector's own lag small inside the loop: two sections at 10 B_L add
    //    2 atan(f / (10 B_L)) of phase lag, 11.4 deg at f = B_L and 1.8 deg at the loop's natural frequency
    //    wn / (2 pi) = 0.159 B_L (for zeta = 1/sqrt(2));
    //  - f_pd <= f_ref / 5 keeps the image down: at 2 f_ref the two sections give |H|^2 = [1 + (2 f_ref / f_pd)^2]^-2,
    //    so |H| = 1 / (1 + 10^2) = -40.1 dB when f_pd = f_ref / 5, the same 40 dB as the lock-in's output-rate rule
    //    (plan, Eq. 30). For a low reference this limit wins and adds more lag to the loop.
    double f_pd = 10.0 * p->cfg.bandwidth;
    if (f_ref > 0.0 && f_pd > f_ref / 5.0) f_pd = f_ref / 5.0;
    // y += alpha (u - y) with alpha = 1 - exp(-2 pi f_pd / fs): the pole exp(-1 / (fs tau)) of an RC section of time
    // constant tau = 1 / (2 pi f_pd) sampled at fs (impulse invariance), so that the corner is f_pd at any rate.
    p->alpha_pd = 1.0 - std::exp(-2.0 * kPi * f_pd / p->fs);
    // The lock detector's and the amplitude's averages: the same form with tau = 1 / B_L, so that they follow at the
    // loop's own speed (a design choice of commit 45790646, described in pll.h).
    p->alpha_lock = 1.0 - std::exp(-p->cfg.bandwidth / p->fs);  // time constant 1 / B_L
}

static void start_tracking(Pll* p, double f, uint64_t phase, uint64_t index) {
    p->delta0 = f / p->fs;
    p->phase = phase;
    p->acc = 0.0;
    p->z1r = p->z1i = p->z2r = p->z2i = 0.0;
    p->e = 0.0;
    // not locked until the error has been small for a while: 1 rad^2 decays at best as exp(-B_L t), so its root takes
    // 2 ln(1 / L) / B_L to fall below a lock limit L (plan, Section 78.5; pll.h)
    p->e2 = 1.0;  // not locked until the error has been small for a while
    p->locked = false;
    p->track_since = index;
    set_gains(p, f);
    p->state = PLL_TRACK;
}

void pll_init(Pll* p, const PllConfig* cfg, double fs) {
    std::memset(p, 0, sizeof(*p));
    p->cfg = *cfg;
    p->fs = fs;
    if (cfg->f_start > 0.0) start_tracking(p, cfg->f_start, 0, 0);
    else p->state = PLL_ACQUIRE;
}

void pll_break(Pll* p) {
    p->have_prev = false;
    if (p->state == PLL_TRACK && p->locked) {
        // Keep the frequency; the phase is found again by the loop.
        const double f = pll_frequency(p);
        start_tracking(p, f, p->phase, p->track_since);
    } else if (p->cfg.f_start <= 0.0) {
        p->state = PLL_ACQUIRE;
        p->zc_count = 0;
        p->peak = 0.0;
        p->armed = false;
    }
}

// The frequency the integrator holds: the oscillator advances delta0 + k_p e + k_i acc cycles a frame (pll_feed);
// the proportional term k_p e is the transient that vanishes as e goes to 0, so the steady frequency is
// (delta0 + k_i acc) cycles a frame, times fs frames a second.
double pll_frequency(const Pll* p) {
    if (p->state != PLL_TRACK) return 0.0;
    return (p->delta0 + p->ki * p->acc) * p->fs;
}

void pll_feed(Pll* p, float r, uint64_t index) {
    if (p->state == PLL_ACQUIRE) {
        // The start (pll.h): rising zero crossings with hysteresis, timed by linear interpolation.
        // The running peak jumps to any larger |r| and otherwise decays by the factor 1 - 1e-5 a frame, a time
        // constant of 1 / -ln(1 - 1e-5) = 1.0e5 frames (2.08 s at 48 kHz, 0.52 s at 192 kHz), so that it follows a
        // reference whose level falls without forgetting it between two peaks. 1e-5 is a design choice of commit
        // 45790646.
        const double a = std::fabs(static_cast<double>(r));
        p->peak = a > p->peak ? a : p->peak * (1.0 - 1e-5);  // a slowly falling peak
        // The hysteresis: a crossing counts only after the signal has gone below -h = -0.1 peak since the last one
        // (a Schmitt trigger), so noise riding on the waveform near zero cannot count extra crossings unless its
        // peak-to-peak size reaches a tenth of the reference's peak. 0.1 is a design choice (pll.h).
        const double h = 0.1 * p->peak;
        if (p->have_prev) {
            if (r <= -h) p->armed = true;
            if (p->armed && p->prev < 0.0f && r >= 0.0f) {
                // The crossing time by linear interpolation between frame index - 1 (value prev < 0) and frame index
                // (value r >= 0): the straight line prev + (r - prev) u reaches 0 at u = -prev / (r - prev) in [0, 1),
                // so t = (index - 1) + u in frames.
                const double t = static_cast<double>(index - 1) + (0.0 - p->prev) / (static_cast<double>(r) - p->prev);
                if (p->zc_count == 0) {
                    p->zc_first = t;
                    p->first_index = index;
                }
                p->zc_last = t;
                ++p->zc_count;
                p->armed = false;
            }
        }
        p->prev = r;
        p->have_prev = true;
        // At least 10 crossings and 0.25 s since the first (design choices, pll.h). The period is the span from the
        // first to the last crossing over the zc_count - 1 periods it holds: only the two end points enter, so the
        // timing error of the interpolation is divided by the number of periods.
        if (p->zc_count >= 10 && static_cast<double>(index - p->first_index) >= 0.25 * p->fs) {
            const double period = (p->zc_last - p->zc_first) / static_cast<double>(p->zc_count - 1);
            const double f = p->fs / period;
            // At the last crossing, cos(phase) rises through zero: phase = -1/4 cycle. Carry it to the next frame.
            // (cos(2 pi c) rises through zero where its derivative -2 pi sin(2 pi c) > 0, at c = -1/4 cycle.) The
            // phase of frame index + 1 is -1/4 + (index + 1 - t_last) / period cycles; its fraction in [0, 1) times
            // 2^64 is the oscillator's 64-bit phase (kTwoTo64 = 2^64, nco.h). If cycles is negative and smaller in size
            // than about 1e-16, frac rounds to exactly 1.0 and 2^64 does not fit a uint64_t, which would make the cast
            // undefined ([conv.fpint] paragraph 1 of the C++20 draft N4861): that phase is 0, as is the phase of a
            // fraction outside [0, 1) for any other reason (a NaN fails the test).
            const double cycles = -0.25 + (static_cast<double>(index + 1) - p->zc_last) / period;
            double frac = cycles - std::floor(cycles);
            if (!(frac >= 0.0 && frac < 1.0)) frac = 0.0;
            start_tracking(p, f, static_cast<uint64_t>(frac * kTwoTo64), index);
        }
        return;
    }
    if (p->state != PLL_TRACK) return;
    double c, s;
    nco_cos_sin_exact(p->phase, &c, &s);
    const double pr = r * c, pi = -r * s;  // r exp(-i theta)
    // With r = A cos(phi), the mixer gives (A/2)[exp(i(phi-theta)) + exp(-i(phi+theta))].
    // The two sections attenuate the sum-frequency image. A positive remaining phase error advances the NCO.
    p->z1r += p->alpha_pd * (pr - p->z1r);
    p->z1i += p->alpha_pd * (pi - p->z1i);
    p->z2r += p->alpha_pd * (p->z1r - p->z2r);
    p->z2i += p->alpha_pd * (p->z1i - p->z2i);
    // The phase detector: once the image is filtered away, z ~= (A / 2) exp(i (phi - theta)), so its angle is the
    // phase error phi - theta itself, in (-pi, pi], whatever the amplitude A. Taking the angle rather than the
    // imaginary part (A / 2) sin(phi - theta) of a plain multiplying detector makes the detector's gain exactly 1 rad
    // per rad, the unit gain the loop gains assume (pll.h), and keeps it linear up to +-pi.
    const double e = std::atan2(p->z2i, p->z2r);
    p->e = e;
    p->acc += e;
    // The detector returns half the tone's peak amplitude, so sqrt(2) |z| converts it to RMS.
    // Average residual image ripple with the lock detector's time constant 1 / B_L.
    // (|z| = A / 2 for r = A cos(phi), and the rms value A / sqrt(2) = sqrt(2) |z|: the same sqrt(2) as in the
    // lock-in's X + iY, plan Eq. 25.)
    const double amp_now = std::sqrt(2.0) * std::sqrt(p->z2r * p->z2r + p->z2i * p->z2i);
    p->amplitude = p->amplitude > 0.0 ? p->amplitude + p->alpha_lock * (amp_now - p->amplitude) : amp_now;
    p->e2 += p->alpha_lock * (e * e - p->e2);
    double corr = p->kp * e + p->ki * p->acc;  // cycles per frame
    // The advance in 64-bit phase units (2^64 per cycle, kTwoTo64 in nco.h): delta0 * 2^64 is a fraction of a cycle
    // below one half for any frequency below fs / 2, and the correction, which can be negative, goes through int64_t
    // so that the unsigned sum subtracts it modulo 2^64 ([conv.integral] paragraph 3 of the C++20 draft N4861 makes
    // the conversion of a negative int64_t to uint64_t modular). Converting a double to int64_t is undefined when the
    // value does not fit ([conv.fpint] paragraph 1 of N4861), so |corr| must stay below half a cycle per frame. It
    // does while the loop tracks: k_p e is at most k_p pi (2.8e-5 cycles for B_L = 1 Hz at 48 kHz) and k_i acc is the
    // frequency correction (f - f_start) / fs, far below one half for a reference below fs / 2. Nothing bounds acc,
    // though, if the loop runs for long on a signal it cannot follow, and a NaN reaching the detector makes corr NaN:
    // so corr is clamped into (-1/2, 1/2) cycle per frame, just inside the range whose conversion is defined, and a
    // NaN gives no correction. The clamp never acts while the loop tracks; when it acts the loop has lost the tone,
    // which the lock test below reports.
    if (!(corr == corr)) corr = 0.0;
    corr = std::clamp(corr, -0.4999999, 0.4999999);
    p->phase += static_cast<uint64_t>(p->delta0 * kTwoTo64) + static_cast<uint64_t>(static_cast<int64_t>(corr * kTwoTo64));
    // The lock test (pll.h): both conditions held without a break for 2 / B_L seconds, which is 2 fs / B_L frames;
    // a single failing frame clears the lock and starts the count again.
    const bool ok = std::sqrt(p->e2) < p->cfg.lock_phase_rms && p->amplitude >= p->cfg.min_amplitude;
    if (ok && !p->locked) {
        if (p->locked_since == 0 || p->locked_since < p->track_since) p->locked_since = index;
        if (static_cast<double>(index - p->locked_since) >= 2.0 * p->fs / p->cfg.bandwidth) p->locked = true;
    } else if (!ok) {
        p->locked = false;
        p->locked_since = index;
    }
}
