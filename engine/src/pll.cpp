#include "pll.h"

#include <cmath>
#include <cstring>

#include "nco.h"

static const double kPi = 3.14159265358979323846;

static void set_gains(Pll* p, double f_ref) {
    // For the continuous PI loop with a unity-gain phase detector, the denominator is
    // s^2 + 2 zeta wn s + wn^2. Its one-sided noise bandwidth is wn (zeta + 1/(4 zeta)) / 2.
    // Convert the phase advance from radians/second to cycles/frame. The integral is a running sum of
    // errors sampled once per frame, so ki includes a second factor of 1/fs.
    const double zeta = 1.0 / std::sqrt(2.0);
    const double wn = 2.0 * p->cfg.bandwidth / (zeta + 1.0 / (4.0 * zeta));
    p->kp = 2.0 * zeta * wn / (2.0 * kPi * p->fs);
    p->ki = wn * wn / (2.0 * kPi * p->fs * p->fs);
    double f_pd = 10.0 * p->cfg.bandwidth;
    if (f_ref > 0.0 && f_pd > f_ref / 5.0) f_pd = f_ref / 5.0;
    p->alpha_pd = 1.0 - std::exp(-2.0 * kPi * f_pd / p->fs);
    p->alpha_lock = 1.0 - std::exp(-p->cfg.bandwidth / p->fs);  // time constant 1 / B_L
}

static void start_tracking(Pll* p, double f, uint64_t phase, uint64_t index) {
    p->delta0 = f / p->fs;
    p->phase = phase;
    p->acc = 0.0;
    p->z1r = p->z1i = p->z2r = p->z2i = 0.0;
    p->e = 0.0;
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

double pll_frequency(const Pll* p) {
    if (p->state != PLL_TRACK) return 0.0;
    return (p->delta0 + p->ki * p->acc) * p->fs;
}

void pll_feed(Pll* p, float r, uint64_t index) {
    if (p->state == PLL_ACQUIRE) {
        const double a = std::fabs(static_cast<double>(r));
        p->peak = a > p->peak ? a : p->peak * (1.0 - 1e-5);  // a slowly falling peak
        const double h = 0.1 * p->peak;
        if (p->have_prev) {
            if (r <= -h) p->armed = true;
            if (p->armed && p->prev < 0.0f && r >= 0.0f) {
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
        if (p->zc_count >= 10 && static_cast<double>(index - p->first_index) >= 0.25 * p->fs) {
            const double period = (p->zc_last - p->zc_first) / static_cast<double>(p->zc_count - 1);
            const double f = p->fs / period;
            // At the last crossing, cos(phase) rises through zero: phase = -1/4 cycle. Carry it to the next frame.
            const double cycles = -0.25 + (static_cast<double>(index + 1) - p->zc_last) / period;
            const double frac = cycles - std::floor(cycles);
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
    const double e = std::atan2(p->z2i, p->z2r);
    p->e = e;
    p->acc += e;
    // The detector returns half the tone's peak amplitude, so sqrt(2) |z| converts it to RMS.
    // Average residual image ripple with the lock detector's time constant 1 / B_L.
    const double amp_now = std::sqrt(2.0) * std::sqrt(p->z2r * p->z2r + p->z2i * p->z2i);
    p->amplitude = p->amplitude > 0.0 ? p->amplitude + p->alpha_lock * (amp_now - p->amplitude) : amp_now;
    p->e2 += p->alpha_lock * (e * e - p->e2);
    const double corr = p->kp * e + p->ki * p->acc;  // cycles per frame
    p->phase += static_cast<uint64_t>(p->delta0 * kTwoTo64) + static_cast<uint64_t>(static_cast<int64_t>(corr * kTwoTo64));
    const bool ok = std::sqrt(p->e2) < p->cfg.lock_phase_rms && p->amplitude >= p->cfg.min_amplitude;
    if (ok && !p->locked) {
        if (p->locked_since == 0 || p->locked_since < p->track_since) p->locked_since = index;
        if (static_cast<double>(index - p->locked_since) >= 2.0 * p->fs / p->cfg.bandwidth) p->locked = true;
    } else if (!ok) {
        p->locked = false;
        p->locked_since = index;
    }
}
