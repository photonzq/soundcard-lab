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
// Start: unless a starting frequency is given, the loop first counts the reference's rising zero crossings (with a
// hysteresis of a tenth of the running peak) for at least 0.25 s and 10 crossings, interpolates the first and the
// last, and starts its oscillator at the frequency they give, with the phase of the last crossing.
//
// Lock: the loop reports itself locked while the root mean square of the phase error, averaged with a time constant of
// 1 / B_L, stays below lock_phase_rms and the reference's rms amplitude stays at or above min_amplitude, for at least
// 2 / B_L.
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
