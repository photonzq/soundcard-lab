// A phase-locked loop that follows a reference on an input channel, for the lock-in (framework plan, Section 22;
// notes/framework/interfaces.md, Section 16).
//
// Each frame the reference sample r is multiplied by the phasor exp(-i theta) of the loop's oscillator, the product is
// filtered by two first-order sections (the phase detector's filter, corner 10 B_L but at most a fifth of the
// reference frequency), and its angle is the phase error e (radians, independent of the reference's amplitude). The
// oscillator's phase then advances by delta_0 + k_p e + k_i sum(e) cycles, a second-order loop with an integrator,
// with k_p = 2 zeta omega_n / (2 pi fs), k_i = omega_n^2 / (2 pi fs^2), omega_n = 2 B_L / (zeta + 1 / (4 zeta)) and
// zeta = 1 / sqrt(2) (framework plan, Section 22).
//
// Where these gains come from (framework plan, Section 22, Eq. 31). In continuous time the oscillator's phase obeys
// d theta / dt = omega_0 + K_p e + K_i int e dt, with K_p = 2 pi fs k_p (rad/s per rad of error) and
// K_i = 2 pi fs^2 k_i (rad/s^2 per rad). For small errors the detector gives e = phi - theta (unit gain, since the
// angle of the filtered product does not depend on the reference's amplitude), and the closed loop from the reference
// phase phi to theta is
//   H(s) = (K_p s + K_i) / (s^2 + K_p s + K_i) = (2 zeta omega_n s + omega_n^2) / (s^2 + 2 zeta omega_n s + omega_n^2),
// the second-order loop with a proportional-plus-integral filter: K_p = 2 zeta omega_n, K_i = omega_n^2, and a
// constant frequency offset leaves no phase error once the integrator holds it. Its one-sided loop noise bandwidth is
//   B_L = int_0^inf |H(i 2 pi f)|^2 df = (omega_n / 2) (zeta + 1 / (4 zeta))   (B_L in Hz, omega_n in rad/s),
// which inverts to the omega_n above. A numerical quadrature of the integral for omega_n = 1 rad/s and
// zeta = 1/sqrt(2) gives 0.5303301 Hz, as the formula does. Example: B_L = 1 Hz gives omega_n = 2 / (0.7071 +
// 0.3536) = 1.886 rad/s, and at fs = 48 kHz k_p = 8.84e-6 cycles per frame and rad and k_i = 2.46e-10 (plan Eq. 31).
// The per-frame form is valid while B_L is far below fs, where the forward running sum is a good integrator.
//
// The same omega_n from B_L, written as 8 zeta B_L / (4 zeta^2 + 1) (equal, since zeta + 1 / (4 zeta) =
// (4 zeta^2 + 1) / (4 zeta)), is in GNSS-SDR's carrier loop: GNSS-SDR v0.0.20 (commit cca9e3f0),
// src/algorithms/tracking/libs/tracking_2nd_PLL_filter.cc, Tracking_2nd_PLL_filter::calculate_lopp_coef, line 29,
// GPL-3.0-or-later:
// https://github.com/gnss-sdr/gnss-sdr/blob/v0.0.20/src/algorithms/tracking/libs/tracking_2nd_PLL_filter.cc
// That file names K. Borre et al., "A Software-Defined GPS and Galileo Receiver", Birkhauser 2007, as its source.
// It differs from this loop in the integrator (its loop filter, line 59, integrates by the trapezoidal rule) and in
// its default damping of 0.7 (line 67).
//
// zeta = 1/sqrt(2) is a design choice, the damping of the maximally flat (Butterworth) second-order denominator
// s^2 + sqrt(2) omega_n s + omega_n^2 (plan Section 22).
//
// Start: unless a starting frequency is given, the loop first counts the reference's rising zero crossings (with a
// hysteresis of a tenth of the running peak) for at least 0.25 s and 10 crossings, interpolates the first and the
// last, and starts its oscillator at the frequency they give, with the phase of the last crossing.
// Why a start is needed: a second-order loop pulls in only frequency offsets of the order of its own bandwidth (plan,
// Section 22, "The loop pulls in only offsets of the order of its bandwidth"), so a loop of 1 Hz started far from the
// reference would never lock. The constants of the start (a tenth of the peak, 0.25 s, 10 crossings, and the peak's
// fall of 1e-5 per frame in pll.cpp) are design choices made when the loop was written (commit 45790646). What they
// do: the hysteresis keeps noise of up to a tenth
// of the peak from counting extra crossings, and 10 crossings over at least 0.25 s average the period over at least
// nine periods and a quarter of a second, whichever is longer.
//
// Lock: the loop reports itself locked while the root mean square of the phase error, averaged with a time constant of
// 1 / B_L, stays below lock_phase_rms and the reference's rms amplitude stays at or above min_amplitude, for at least
// 2 / B_L.
// The averaged squared error starts at 1 rad^2 when tracking begins (pll.cpp, start_tracking) and decays at best as
// exp(-B_L t), so its root falls below a limit L at t_1 = 2 ln(1/L) / B_L and the lock needs 2 / B_L more (plan,
// Section 78.5): with L = 0.05 rad and B_L = 10 Hz, at least (5.99 + 2) / 10 Hz = 0.80 s. The time constant 1 / B_L
// and the hold of 2 / B_L are design choices (commit 45790646), tied to the loop's own speed; the limits L and
// min_amplitude are the user's settings (plan, Table 38, which lists 0.01 or 0.1 rad and -60 or -40 dBFS as cases).
#pragma once

#include <cmath>
#include <cstdint>

struct PllConfig {
    uint32_t channel;      // input channel of the reference
    double f_start;        // Hz; 0: from the zero crossings
    double bandwidth;      // one-sided loop noise bandwidth B_L, Hz
    double lock_phase_rms; // rad
    double min_amplitude;  // FS rms
};

enum PllState : uint32_t { PLL_OFF = 0, PLL_ACQUIRE = 1, PLL_TRACK = 2 };

struct Pll {
    PllConfig cfg;
    double fs;
    PllState state;
    uint64_t phase;       // the oscillator's 64-bit phase for the current frame (2^64 = one cycle)
    double delta0;        // cycles per frame at the start
    double kp, ki;
    double acc;           // sum of the phase errors
    double alpha_pd;      // the phase detector's filter
    double z1r, z1i, z2r, z2i;
    double e;             // the latest phase error, rad
    double e2;            // the averaged square of the phase error
    double alpha_lock;
    double amplitude;     // the reference's rms amplitude, sqrt(2) |z| averaged with the time constant 1 / B_L
    bool locked;
    uint64_t locked_since, track_since;
    // zero-crossing start
    double peak;
    float prev;
    bool armed, have_prev;
    uint64_t zc_count;
    double zc_first, zc_last;
    uint64_t first_index;
};

void pll_init(Pll* p, const PllConfig* cfg, double fs);
// Forget the reference's history (a break in the capture stream): the loop starts again from acquisition, or from its
// last frequency if it was locked.
void pll_break(Pll* p);
// Feed the reference sample of frame `index`. Before the call, pll_phase gives the oscillator's phase for this frame,
// which the demodulators use; the call then advances it to the next frame.
void pll_feed(Pll* p, float r, uint64_t index);
inline uint64_t pll_phase(const Pll* p) { return p->phase; }
// The oscillator's frequency in Hz, on the capture stream's clock (the integrator's part, without the transient).
double pll_frequency(const Pll* p);
inline double pll_phase_error_rms(const Pll* p) { return p->e2 > 0.0 ? std::sqrt(p->e2) : 0.0; }
