// Decay views of a measured impulse response: see decay_views.h, interfaces.md Section 13.10 and framework_plan.md
// Section 122.
#include "decay_views.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <map>
#include <string>
#include <vector>

#include "fft.h"

namespace {

const double kPi = 3.14159265358979323846;
const double kNaN = std::numeric_limits<double>::quiet_NaN();
// The request's limits, design choices of the interface (interfaces.md, Section 13.10): at most 401 slices, 192
// points per octave, 1/96 octave smoothing and a span of 200 periods. REW's own smoothing goes from 1/48 octave, "the
// minimum, and recommended", to 1/3 octave (graph_waterfall.html, "Waterfall Controls").
const int kMaxSlices = 401, kMaxPpo = 192, kMaxSmoothing = 96, kMaxPeriods = 200;
// 2^20 = 1 048 576 samples, a design choice that bounds the transform (at least 4 times this, below) and its memory;
// 2^20 / 48 000 Hz = 21.8 s.
const int64_t kMaxWindow = int64_t{1} << 20;  // samples of one slice's window, 21.8 s at 48 kHz
// 0.45 fs, the room parameters' top (room_acoustics.cpp; framework_plan.md, Section 47), a design choice that the
// decay views share so that a band picked in the room table is shown whole (Section 122.8).
const double kTopShare = 0.45;                 // the highest frequency shown, as the room parameters' band (13.4)
// REW's burst decay runs "with 10 Hz as the lowest frequency allowed" (graph_waterfall.html, section "How a Burst
// Decay Waterfall Plot is Generated").
const double kBurstLowest = 10.0;              // Hz, the burst decay's lowest frequency, as REW's (graph_waterfall)

// The smallest power of two at or above n, capped at 2^30 so that the result stays inside uint32_t and the loop ends
// (the cap is never reached for the windows kMaxWindow allows).
uint32_t pow2_at_least(int64_t n) {
    uint32_t p = 1;
    while (static_cast<int64_t>(p) < n && p < (1u << 30)) p <<= 1;
    return p;
}

// Sample i of the kept impulse, 0 outside it.
inline double sample(const FraImpulse& imp, int64_t i) {
    if (i < 0 || i >= static_cast<int64_t>(imp.samples.size())) return 0.0;
    return static_cast<double>(imp.samples[static_cast<size_t>(i)]);
}

int64_t peak_index(const FraImpulse& imp) { return imp.peak_frame - imp.first_frame; }

// The points lo 2^(i/ppo), i = 0, 1, ..., up to hi.
// The count is floor(ppo log2(hi/lo)) + 1; the 1e-9 added before the floor keeps a top that lies exactly a whole
// number of steps above lo, as hi/lo = 2^k does, from being lost when log2 rounds just below the whole number (a
// rounding guard of a billionth of a step, far below one point).
std::vector<double> log_grid(double lo, double hi, int ppo) {
    std::vector<double> f;
    if (!(lo > 0.0) || !(hi >= lo)) return f;
    const int n = static_cast<int>(std::floor(ppo * std::log2(hi / lo) + 1e-9));
    for (int i = 0; i <= n; ++i) f.push_back(lo * std::pow(2.0, static_cast<double>(i) / ppo));
    return f;
}

// The sliding window's and the CSD's grid starts at 1 Hz at the lowest, a design choice (interfaces.md, Section 13.10;
// the logarithmic grid needs a positive start).
double fourier_low(const DecayRequest& rq) { return std::max(rq.low_hz, 1.0); }
double fourier_high(const FraImpulse& imp, const DecayRequest& rq) {
    return std::min(rq.high_hz, kTopShare * imp.sample_rate);
}
double burst_low(const DecayRequest& rq) { return std::max(rq.low_hz, kBurstLowest); }
// the band's upper edge, f 2^(b/2), stays below 0.45 fs
// (b = 1/bandwidth octaves, so the edge is f 2^(0.5/bandwidth) and f stays below 0.45 fs 2^(-0.5/bandwidth). REW
// stops where the burst's band reaches half the sample rate; here it stops at the room parameters' 0.45 fs, a little
// lower: at 48 kHz with 1/3 octave, 0.45 x 48 000 x 2^(-1/6) = 19 243 Hz against REW's 24 000 x 2^(-1/6) = 21 382 Hz,
// framework_plan.md, Section 122.8.)
double burst_high(const FraImpulse& imp, const DecayRequest& rq) {
    return std::min(rq.high_hz, kTopShare * imp.sample_rate * std::pow(2.0, -0.5 / rq.bandwidth));
}

// The power of the spectrum at f (Hz), linearly between the bins around it.
// (Bins k and k + 1 with k df <= f < (k + 1) df, weighted by the distance; at the top bin the last value. Linear
// interpolation of the power is a design choice of interfaces.md, Section 13.10, for points where no bin falls
// inside the smoothing width or with no smoothing; with the transform at least four times the window (below), the
// bins lie at most a quarter of the slice's resolution apart.)
double power_at(const std::vector<double>& pw, double f, double df) {
    const double u = f / df;
    const size_t k = static_cast<size_t>(std::floor(u));
    if (k + 1 >= pw.size()) return pw.back();
    const double w = u - static_cast<double>(k);
    return (1.0 - w) * pw[k] + w * pw[k + 1];
}

// The sliding window and the cumulative spectral decay (Eqs. 480 and 481).
DecayResult fourier(const FraImpulse& imp, const DecayRequest& rq) {
    DecayResult r;
    const double fs = static_cast<double>(imp.sample_rate);
    const int64_t p = peak_index(imp);
    // the left side, the rise time, before the delay and the right side, REW's Window, after it (graph_waterfall.html)
    // mtap: the right side's tapered part, a quarter of it, REW's Tukey 0.25 ("for 75% of its width it is flat, then
    // the remaining 25% is a Hann window", graph_waterfall.html), at least one sample.
    const int64_t nr = std::llround(rq.rise_ms * fs / 1000.0), nright = std::llround(rq.window_ms * fs / 1000.0);
    const int64_t nw = nr + nright, mtap = std::max<int64_t>(1, std::llround(0.25 * static_cast<double>(nright)));
    // The transform: the power of two at or above 4 (n_r + n_w) and at least 16 384 points (interfaces.md, Section
    // 13.10), design choices. The zero padding interpolates the slice's spectrum to bins a quarter of its resolution
    // f_s / (n_r + n_w) apart or closer; for the short windows of the Speaker case (11 ms, 528 samples at 48 kHz) the
    // 16 384 points give bins of 48 000 / 16 384 = 2.9 Hz.
    const uint32_t nfft = pow2_at_least(std::max<int64_t>(4 * nw, 16384));
    const double df = fs / nfft;
    const bool csd = rq.view == DecayView::Csd;
    r.freq_hz = log_grid(fourier_low(rq), fourier_high(imp, rq), rq.ppo);
    r.resolution_hz = fs / static_cast<double>(nw);
    r.peak_ms = static_cast<double>(imp.peak_frame) * 1000.0 / fs;
    FftRealD* plan = fft_reald_create(nfft);
    if (plan == nullptr) {
        r.error = "Out of memory for the transform.";
        return r;
    }
    std::vector<double> x(nfft), spec(2 * (static_cast<size_t>(nfft) / 2 + 1)), work(nfft), pw(nfft / 2 + 1);
    // the right side, j samples after its start: flat, then a Hann half over its last quarter (Tukey 0.25), 0 after;
    // before its start 1, for the left side's samples
    // The falling Hann half over mtap samples is 0.5 + 0.5 cos(pi (k + 0.5) / mtap), k = 0 .. mtap - 1: the half
    // sample offset samples the half cosine at the centres of its mtap cells, so that it neither starts at exactly 1
    // nor ends at exactly 0 and w(k) + w(mtap - 1 - k) = 1 (cos a + cos(pi - a) = 0); the rising left side below is
    // its mirror image.
    auto right = [&](int64_t j) {
        if (j < 0) return 1.0;
        if (j >= nright) return 0.0;
        const int64_t k = j - (nright - mtap);
        return k < 0 ? 1.0 : 0.5 + 0.5 * std::cos(kPi * (static_cast<double>(k) + 0.5) / static_cast<double>(mtap));
    };
    // the left side, j samples after its start: a Hann half rising over nr samples to the delay
    auto left = [&](int64_t j) {
        return 0.5 - 0.5 * std::cos(kPi * (static_cast<double>(j) + 0.5) / static_cast<double>(nr));
    };
    // Half the smoothing width as a ratio: 1/N octave around f spans f 2^(-1/(2N)) to f 2^(1/(2N)).
    const double half = rq.smoothing > 0 ? std::pow(2.0, 0.5 / rq.smoothing) : 1.0;
    // Slice k at the delay tau_k = R k / (K - 1), R the time range and K the slices, so that the first slice lies at
    // the peak and the last at R, as REW steps its window (300 ms over 51 slices, 6 ms a step; graph_waterfall.html).
    for (int k = 0; k < rq.slices; ++k) {
        const double tau = rq.range_ms * k / (rq.slices - 1);
        // The delay rounded to a whole sample (interfaces.md, Section 13.10); the window spans from nr samples before
        // the delay to nright after it (the sliding window, Eq. 481), or to nright after the peak (the CSD, Eq. 480).
        const int64_t ts = std::llround(tau * fs / 1000.0);
        const int64_t start = p + ts - nr;
        const int64_t end = csd ? p + nright : p + ts + nright;  // the CSD's right end stays where the first slice's is
        std::fill(x.begin(), x.end(), 0.0);
        for (int64_t i = start; i < end; ++i) {
            const int64_t j = i - start;
            double w = j < nr ? left(j) : 1.0;
            w *= csd ? right(i - p) : right(i - (p + ts));
            x[static_cast<size_t>(j)] = sample(imp, i) * w;
        }
        std::vector<double> row(r.freq_hz.size(), kNaN);
        // |X_b|^2 of each bin, the power of the windowed slice; the window is 1 at the reference in the first slice,
        // so a unit impulse at the peak reads |X| = 1, 0 dB, in every bin (interfaces.md, Section 13.10).
        if (fft_reald_forward(plan, x.data(), spec.data(), work.data()) == 0) {
            for (size_t b = 0; b < pw.size(); ++b)
                pw[b] = spec[2 * b] * spec[2 * b] + spec[2 * b + 1] * spec[2 * b + 1];
            for (size_t i = 0; i < r.freq_hz.size(); ++i) {
                const double f = r.freq_hz[i];
                double m = kNaN;
                if (rq.smoothing > 0) {
                    // the power averaged over the bins within 1/N octave around f (half an Nth each way)
                    // (a plain mean of the power over the bins from ceil(f / half / df) to floor(f half / df); REW's
                    // help names its 1/N octave smoothing without giving its kernel, so this rectangular average is
                    // the program's own, interfaces.md, Section 13.10)
                    const int64_t kl = static_cast<int64_t>(std::ceil(f / half / df));
                    const int64_t kh = std::min<int64_t>(static_cast<int64_t>(std::floor(f * half / df)),
                                                         static_cast<int64_t>(pw.size()) - 1);
                    if (kh >= kl) {
                        double s = 0.0;
                        for (int64_t b = kl; b <= kh; ++b) s += pw[static_cast<size_t>(b)];
                        m = s / static_cast<double>(kh - kl + 1);
                    }
                }
                if (!(m >= 0.0)) m = power_at(pw, f, df);  // no bin inside: between the two around f
                // 10 log10 of a power; a point with no power at all is left empty (NaN, null in the reply).
                row[i] = m > 0.0 ? 10.0 * std::log10(m) : kNaN;
            }
        }
        r.delays.push_back(tau);
        r.levels.push_back(std::move(row));
    }
    fft_reald_destroy(plan);
    r.ok = true;
    return r;
}

// The burst decay (Eqs. 483 and 484): at each frequency the response through a Gaussian band of unit gain at f, the
// envelope of that band as its analytic signal's magnitude (the filtered response and its Hilbert transform, both by an
// inverse real transform of the half spectrum), normalised by the band's own peak so that a flat response reads its
// gain at the reference, and read at the reference plus n periods.
// Why this is REW's complex Morlet convolution: the wavelet psi_f(t) = exp(-t^2 / (2 sigma_t^2)) exp(j 2 pi f t) of
// Eq. 483 has the spectrum of a Gaussian centred on f (and nothing at negative frequencies, to the accuracy of the
// Gaussian's tail there), so convolving h with it multiplies H by that Gaussian G and keeps only positive
// frequencies, which is the analytic signal of h filtered by G. Its real part is the filtered response (the half
// spectrum times G, transformed back) and its imaginary part that response's Hilbert transform (the half spectrum
// times G times -j, transformed back), and its magnitude is the envelope. Doing it by a transform per frequency
// costs O(N log N) where a direct convolution would cost a sum of about 12 sigma_t fs products per output sample.
DecayResult burst(const FraImpulse& imp, const DecayRequest& rq) {
    DecayResult r;
    const double fs = static_cast<double>(imp.sample_rate);
    const int64_t p = peak_index(imp);
    const double c = decay_wavelet_periods(rq.bandwidth);
    r.freq_hz = log_grid(burst_low(rq), burst_high(imp, rq), rq.ppo);
    r.peak_ms = static_cast<double>(imp.peak_frame) * 1000.0 / fs;
    for (int k = 0; k < rq.slices; ++k) r.delays.push_back(rq.periods * k / (rq.slices - 1));
    r.levels.assign(static_cast<size_t>(rq.slices), std::vector<double>(r.freq_hz.size(), kNaN));
    std::map<uint32_t, FftRealD*> plans;
    std::vector<double> x, spec, yr, yh, work, xr, xh;
    for (size_t i = 0; i < r.freq_hz.size(); ++i) {
        // sigma_t = (sigma_t f) / f from Eq. 484, and the Gaussian's spectral width sigma_f = 1 / (2 pi sigma_t).
        const double f = r.freq_hz[i], sigma_t = c / f, sigma_f = 1.0 / (2.0 * kPi * sigma_t);
        // The stretch transformed: from 6 sigma_t before the peak to 6 sigma_t after the last slice's time
        // t_0 + S / f (interfaces.md, Section 13.10). The Gaussian falls to exp(-6^2 / 2) = 1.5e-8 of its peak,
        // -156 dB, at 6 sigma_t, so the response outside the stretch cannot reach the envelopes read inside it; the 6
        // is a design choice. The 2 extra samples hold the sample after the last read point, which the linear
        // reading below takes, and the rounding of ceil.
        const int64_t s = static_cast<int64_t>(std::ceil(6.0 * sigma_t * fs));
        const double qb = static_cast<double>(p) + rq.periods * fs / f;
        const int64_t a = p - s, e = static_cast<int64_t>(std::ceil(qb)) + s + 2;
        // A power of two of at least 256 points, a design choice of the smallest transform. The stretch is not
        // padded further: the Gaussian's response reaches 6 sigma_t either way of each sample, and the stretch's
        // own 6 sigma_t margins keep the circular wrap of the product's inverse transform away from the slices read.
        const uint32_t n = pow2_at_least(std::max<int64_t>(e - a, 256));
        FftRealD*& plan = plans[n];
        if (plan == nullptr) plan = fft_reald_create(n);
        if (plan == nullptr) {
            r.error = "Out of memory for the transform.";
            break;
        }
        const size_t nh = n / 2 + 1;
        x.assign(n, 0.0);
        spec.assign(2 * nh, 0.0);
        yr.assign(2 * nh, 0.0);
        yh.assign(2 * nh, 0.0);
        work.assign(n, 0.0);
        xr.assign(n, 0.0);
        xh.assign(n, 0.0);
        for (int64_t j = 0; j < e - a; ++j) x[static_cast<size_t>(j)] = sample(imp, a + j);
        if (fft_reald_forward(plan, x.data(), spec.data(), work.data()) != 0) continue;
        const double dfn = fs / n;
        double peak = 0.0;  // the band's own response to a unit impulse at its centre, (1/N) sum over all bins of G
        // Why that sum: G is real and even in the full N-point spectrum (G at bin b and at N - b alike), so its inverse
        // DFT at sample 0 is (1/N) sum_{b=0}^{N-1} G_b = (1/N) (G_0 + 2 sum_{0<b<N/2} G_b + G_{N/2}); bins 0 and N/2
        // appear once, the others twice. That is the filtered unit impulse at the impulse's own time, the band's
        // largest response. Dividing every envelope by it makes a unit impulse read 0 dB at the reference at every
        // frequency and for either band (framework_plan.md, Section 122.8: REW's help gives no scale for its burst
        // levels, so they may differ from these by a constant for each bandwidth).
        // Times -j for the Hilbert transform: the analytic signal's spectrum is 2 X on positive frequencies, so its
        // imaginary part has the half spectrum -j X there; (re + j im)(-j) = im - j re. At bin 0 and bin N/2 the
        // Hilbert transform should be 0; the inverse real transform takes only the real part of those two bins, and
        // the Gaussian there is negligible anyway (G(0) = 6e-12 at the lowest frequency, 10 Hz, with 1/3 octave).
        for (size_t b = 0; b < nh; ++b) {
            const double fb = b * dfn, g = std::exp(-(fb - f) * (fb - f) / (2.0 * sigma_f * sigma_f));
            yr[2 * b] = spec[2 * b] * g;
            yr[2 * b + 1] = spec[2 * b + 1] * g;
            yh[2 * b] = yr[2 * b + 1];        // times -j: (re, im) to (im, -re)
            yh[2 * b + 1] = -yr[2 * b];
            peak += (b == 0 || 2 * b == n) ? g : 2.0 * g;
        }
        peak /= n;
        if (fft_reald_inverse(plan, yr.data(), xr.data()) != 0 || fft_reald_inverse(plan, yh.data(), xh.data()) != 0)
            continue;
        // Slice k reads the envelope n_k = S k / (K - 1) periods after the peak, at the sample position
        // q = (p - a) + n_k fs / f of the stretch, linearly between the two samples around it, in 20 log10 since the
        // envelope is an amplitude (Eq. 483; REW reads its slices so, "the selected span ... divided by the number of
        // slices minus 1", graph_waterfall.html).
        for (int k = 0; k < rq.slices; ++k) {
            const double q = static_cast<double>(p - a) + r.delays[static_cast<size_t>(k)] * fs / f;
            const size_t j = static_cast<size_t>(std::floor(q));
            if (j + 1 >= n) continue;
            const double w = q - static_cast<double>(j);
            const double e0 = std::hypot(xr[j], xh[j]), e1 = std::hypot(xr[j + 1], xh[j + 1]);
            const double env = ((1.0 - w) * e0 + w * e1) / peak;
            r.levels[static_cast<size_t>(k)][i] = env > 0.0 ? 20.0 * std::log10(env) : kNaN;
        }
    }
    for (auto& kv : plans)
        if (kv.second != nullptr) fft_reald_destroy(kv.second);
    r.ok = r.error.empty();
    return r;
}

}  // namespace

bool decay_view_of(const std::string& name, DecayView* out) {
    if (name == "window") *out = DecayView::Window;
    else if (name == "csd") *out = DecayView::Csd;
    else if (name == "burst") *out = DecayView::Burst;
    else return false;
    return true;
}

const char* decay_view_name(DecayView v) {
    return v == DecayView::Csd ? "csd" : v == DecayView::Burst ? "burst" : "window";
}

// Eq. 484, derived in decay_views.h: sigma_t f = sqrt(ln 2) / (pi (2^(b/2) - 2^(-b/2))), b = 1/bandwidth octaves.
double decay_wavelet_periods(int bandwidth) {
    const double b = 1.0 / bandwidth;
    return std::sqrt(std::log(2.0)) / (kPi * (std::pow(2.0, b / 2.0) - std::pow(2.0, -b / 2.0)));
}

std::string decay_refusal(const FraImpulse& imp, const DecayRequest& rq) {
    if (imp.samples.empty() || imp.sample_rate <= 0) return "There is no impulse response.";
    const int64_t p = peak_index(imp);
    if (p < 0 || p >= static_cast<int64_t>(imp.samples.size())) return "The impulse response has no peak inside it.";
    if (!(std::isfinite(rq.low_hz) && std::isfinite(rq.high_hz) && rq.low_hz > 0.0 && rq.low_hz < rq.high_hz))
        return "Give the band a low frequency above 0 and below its high one.";
    if (rq.slices < 2 || rq.slices > kMaxSlices) return "Take 2 to 401 slices.";
    if (rq.ppo < 1 || rq.ppo > kMaxPpo) return "Take 1 to 192 points per octave.";
    const double fs = static_cast<double>(imp.sample_rate);
    if (rq.view == DecayView::Burst) {
        // REW offers burst bandwidths "of 1/3rd or 1/6th of an octave" (graph_waterfall.html, "Waterfall Controls").
        if (rq.bandwidth != 3 && rq.bandwidth != 6) return "The burst decay's band is 1/3 or 1/6 octave.";
        if (!(std::isfinite(rq.periods) && rq.periods > 0.0 && rq.periods <= kMaxPeriods))
            return "Take a span of more than 0 and at most 200 periods.";
        if (!(burst_low(rq) < burst_high(imp, rq)))
            return "The band lies outside what the burst decay shows: from 10 Hz to just under 0.45 times the rate.";
        return "";
    }
    if (!(std::isfinite(rq.rise_ms) && std::isfinite(rq.window_ms) && std::isfinite(rq.range_ms)))
        return "Enter finite times.";
    if (!(rq.rise_ms > 0.0)) return "Give the rise time more than 0 ms.";
    if (!(rq.window_ms > 0.0)) return "Give the window more than 0 ms.";
    if (!(rq.range_ms >= 0.0)) return "Give a time range of 0 ms or more.";
    // At least 1 sample of left side (the Hann half divides by n_r) and 4 of right side (so that its quarter, the
    // Tukey taper, rounds to at least one sample): design choices.
    if (std::llround(rq.rise_ms * fs / 1000.0) < 1 || std::llround(rq.window_ms * fs / 1000.0) < 4)
        return "The rise time and the window need a few samples each at this rate.";
    if (std::llround((rq.rise_ms + rq.window_ms) * fs / 1000.0) > kMaxWindow)
        return "Make the rise time and the window shorter: at most 2^20 samples together.";
    if (rq.smoothing < 0 || rq.smoothing > kMaxSmoothing)
        return "Take a smoothing of 1/1 to 1/96 octave, or 0 for none.";
    // REW: "In CSD mode window width should be greater than the time range" (graph_waterfall.html): with the right
    // end fixed at the peak plus the window, a slice at a delay equal to the window would keep only its rising left
    // side (framework_plan.md, Section 122.8).
    if (rq.view == DecayView::Csd && !(rq.range_ms < rq.window_ms))
        return "In the cumulative spectral decay the window's right end stays: make the time range shorter than the "
               "window.";
    if (!(fourier_low(rq) < fourier_high(imp, rq)))
        return "The band lies outside what the views show: up to 0.45 times the rate.";
    return "";
}

DecayResult decay_compute(const FraImpulse& imp, const DecayRequest& rq) {
    const std::string why = decay_refusal(imp, rq);
    if (!why.empty()) {
        DecayResult r;
        r.error = why;
        return r;
    }
    DecayResult r = rq.view == DecayView::Burst ? burst(imp, rq) : fourier(imp, rq);
    // the last slice past the response's end says so
    const double fs = static_cast<double>(imp.sample_rate);
    const double end_ms = static_cast<double>(imp.end_frame - imp.peak_frame) * 1000.0 / fs;
    // how far after the peak the slices reach: the burst decay's span at its lowest frequency; the sliding window's
    // last right end; the CSD's fixed right end
    // (S periods of the lowest frequency last S / f_lowest seconds, the longest of the burst decay's spans. The
    // refusals leave at least one point in the grid; the 1 Hz for an empty one only keeps the division defined.)
    const double lowest = r.freq_hz.empty() ? 1.0 : r.freq_hz[0];
    const double reach_ms = rq.view == DecayView::Burst ? rq.periods * 1000.0 / lowest
                            : rq.view == DecayView::Csd ? rq.window_ms
                                                        : rq.range_ms + rq.window_ms;
    if (r.ok && reach_ms > end_ms)
        r.note = "The later slices reach past the recorded response's end, " + std::to_string(std::lround(end_ms)) +
                 " ms after its peak, and take zeros there.";
    return r;
}

yyjson_mut_val* decay_json(yyjson_mut_doc* d, const DecayResult& r, const DecayRequest& rq, uint64_t run,
                           yyjson_val* revision) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "fra_decay");
    jset_int(d, o, "run", static_cast<int64_t>(run));
    if (revision != nullptr) jset_val(d, o, "revision", jcopy_imm(d, revision));
    else jset_null(d, o, "revision");
    jset_str(d, o, "view", decay_view_name(rq.view));
    if (!r.ok) {
        jset_str(d, o, "error", r.error.empty() ? "The decay view could not be computed." : r.error);
        return o;
    }
    yyjson_mut_val* s = yyjson_mut_obj(d);  // the settings used
    jset_num(d, s, "low_hz", rq.low_hz);
    jset_num(d, s, "high_hz", rq.high_hz);
    if (rq.view == DecayView::Burst) {
        jset_int(d, s, "bandwidth", rq.bandwidth);
        jset_num(d, s, "periods", rq.periods);
    } else {
        jset_num(d, s, "rise_ms", rq.rise_ms);
        jset_num(d, s, "window_ms", rq.window_ms);
        jset_num(d, s, "range_ms", rq.range_ms);
        jset_int(d, s, "smoothing", rq.smoothing);
    }
    jset_int(d, s, "slices", rq.slices);
    jset_int(d, s, "ppo", rq.ppo);
    jset_val(d, o, "settings", s);
    // v to the nearest multiple of step, as the double nearest that decimal (a whole number of steps divided by the
    // whole number 1/step), so that 0.2 is written 0.2 and not 0.19999999999999998
    // (Why division: the quotient of two exactly representable whole numbers is correctly rounded by IEEE 754, so
    // round(v x 10^6) / 10^6 is the double nearest the decimal, whereas multiplying by the inexact 1e-6 adds a second
    // rounding; framework_plan.md, Section 122.8. The steps, 1e-4 Hz for the frequencies, 1e-6 for the delays and
    // 0.01 dB for the levels, are the reply's precisions in interfaces.md, Section 13.10, design choices.)
    auto round_to = [](double v, double step) {
        const double per = std::round(1.0 / step);
        return std::round(v * per) / per;
    };
    yyjson_mut_val* f = yyjson_mut_arr(d);
    for (double v : r.freq_hz) yyjson_mut_arr_append(f, yyjson_mut_real(d, round_to(v, 1e-4)));
    jset_val(d, o, "freq_hz", f);
    yyjson_mut_val* t = yyjson_mut_arr(d);
    for (double v : r.delays) yyjson_mut_arr_append(t, yyjson_mut_real(d, round_to(v, 1e-6)));
    jset_val(d, o, "delays", t);
    jset_str(d, o, "delay_unit", rq.view == DecayView::Burst ? "periods" : "ms");
    yyjson_mut_val* lv = yyjson_mut_arr(d);
    for (const std::vector<double>& row : r.levels) {
        yyjson_mut_val* a = yyjson_mut_arr(d);
        for (double v : row)
            yyjson_mut_arr_append(a, std::isfinite(v) ? yyjson_mut_real(d, round_to(v, 0.01)) : yyjson_mut_null(d));
        yyjson_mut_arr_append(lv, a);
    }
    jset_val(d, o, "levels", lv);
    if (rq.view != DecayView::Burst) jset_num(d, o, "resolution_hz", r.resolution_hz);
    jset_num(d, o, "peak_ms", r.peak_ms);
    jset_str(d, o, "note", r.note);
    return o;
}
