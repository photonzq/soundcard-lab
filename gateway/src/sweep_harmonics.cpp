// The harmonics from a synchronised sweep (sweep_harmonics.h; interfaces.md, Section 13.3; framework_plan.md, Section 46).
#include "sweep_harmonics.h"

#include <algorithm>
#include <cmath>
#include <complex>
#include <limits>

#include "fft.h"

namespace {

const double kPi = 3.14159265358979323846;
const double kNaN = std::numeric_limits<double>::quiet_NaN();
// The sweep's raised-cosine fades at both ends: the engine's own value, frames(0.02) in prepare_sweep
// (engine/src/fra_run.cpp, the call that adds the sweep with gen_add_sweep's `fade`), the tau of plan Eq. (169). It
// must equal the engine's, since it decides where the levels stop being trustworthy (below).
const double kFadeS = 0.02;
// Eq. (168): 24 frequencies per octave, each standing for a band of a 24th of an octave; the plan's design choice
// (Table 90), against reading the transform's bins.
const int kPointsPerOctave = 24;
// The cap on w (Eq. 167), so that a longer sweep lowers the noise floor (Eq. 172). The plan's design choice, taken
// after the live run (Table 90; Section 46, "Live results": with the window growing as L, a longer sweep bought
// resolution but no lower floor, since the noise in the window grows with its length while the response's energy
// does not; with the cap, the floor falls by 10 log10 of the ratio of the L's less that of the windows' lengths).
const double kMaxWindowS = 0.1;

// The least power of two of at least v (at most 2^30). The cap keeps the result inside uint32_t and the transform's
// size bounded; 2^30 points is far beyond any window here (at most 0.12 s times the sample rate, zero-padded to at
// least half the sample rate), so the cap is a guard, not a limit that is ever met.
uint32_t pow2_at_least(uint64_t v) {
    uint32_t p = 1;
    while (p < v && p < (1u << 30)) p <<= 1;
    return p;
}

// The mean power over the band of a 24th of an octave around nu (Eq. 168), or the power interpolated at nu where the
// band holds fewer than two bins; NaN outside the transform. The band runs from nu 2^(-1/48) to nu 2^(1/48): its
// width is 2^(1/24) in ratio, a 24th of an octave, centred on nu in log frequency, so that the bands of neighbouring
// grid points (Eq. 168's f_j = f1 2^(j/24)) touch without overlapping and the grid leaves no frequency out. Bin b of
// the transform lies at b df, so the band holds the bins ceil(lo / df) to floor(hi / df). With fewer than two of them
// (a narrow band at low frequency, or a coarse df) a mean would rest on one bin or none, and the power is instead
// interpolated linearly between the two bins around nu.
double band_power(const std::vector<double>& power, double df, double nu) {
    const double lo = nu * std::pow(2.0, -0.5 / kPointsPerOctave), hi = nu * std::pow(2.0, 0.5 / kPointsPerOctave);
    const auto last = static_cast<int64_t>(power.size()) - 1;
    const int64_t b0 = static_cast<int64_t>(std::ceil(lo / df)), b1 = static_cast<int64_t>(std::floor(hi / df));
    if (b1 - b0 + 1 >= 2 && b0 >= 0 && b1 <= last) {
        double sum = 0.0;
        for (int64_t b = b0; b <= b1; ++b) sum += power[static_cast<size_t>(b)];
        return sum / static_cast<double>(b1 - b0 + 1);
    }
    const double x = nu / df;
    const auto i0 = static_cast<int64_t>(std::floor(x));
    if (i0 < 0 || i0 + 1 > last) return kNaN;
    const double frac = x - static_cast<double>(i0);
    return power[static_cast<size_t>(i0)] * (1.0 - frac) + power[static_cast<size_t>(i0 + 1)] * frac;
}

std::string list_text(const std::vector<int>& ks) {
    std::string s;
    for (size_t i = 0; i < ks.size(); ++i) {
        if (i > 0) s += i + 1 == ks.size() ? " and " : ", ";
        s += std::to_string(ks[i]);
    }
    return s;
}

}  // namespace

// Novak, Simon and Lotton, J. Audio Eng. Soc. 63(10), 786-798 (2015), https://doi.org/10.17743/jaes.2015.0071,
// Section 3.4: the sweep's initial phase 2 pi f1 T / ln(f2 / f1) (Eq. 29) must be a multiple of 2 pi, so the number
// of cycles k = f1 T / ln(f2 / f1) (Eq. 31) is rounded to a whole number for the length asked for (Eq. 32), and
// L = k / f1 (Eq. 33). At least one cycle, so that L > 0 for a very short sweep or a very wide band; this matches
// engine/src/generator.cpp, gen_sweep_frames, which made the sweep.
double sweep_rate_constant(double f1, double f2, double played_s) {
    if (!(f1 > 0.0) || !(f2 > f1) || !(played_s > 0.0)) return kNaN;
    const double cycles = std::max(1.0, std::round(f1 * played_s / std::log(f2 / f1)));
    return cycles / f1;
}

SweepHarmonics sweep_harmonics(const FraImpulse& imp, const FilterRatio* unfilter) {
    SweepHarmonics h;
    if (imp.excitation != 0 || imp.partial) return h;
    const double f1 = imp.low_hz, f2 = imp.high_hz, fs = static_cast<double>(imp.sample_rate);
    // The sweep's own band s1 to s2 sets its rate and where each harmonic is excited; with margins it reaches beyond
    // the analysis band f1 to f2, at whose frequencies the levels are read (fra_impulse_review.md, finding 1, B).
    const double s1 = imp.excite_low_hz > 0.0 ? imp.excite_low_hz : f1;
    const double s2 = imp.excite_high_hz > 0.0 ? imp.excite_high_hz : f2;
    const double L = sweep_rate_constant(s1, s2, imp.sweep_s);
    if (!(fs > 0.0) || !std::isfinite(L) || imp.samples.empty()) return h;
    h.ok = true;
    h.run = imp.run;
    h.sample_rate = imp.sample_rate;
    h.low_hz = f1;
    h.high_hz = f2;
    h.rate_constant_s = L;
    const double ratio = f2 / f1;
    // the highest harmonic the sweep excites while its fundamental lies in the analysis band: s2 / f1
    // (a fundamental at f1 has its k-th harmonic at k f1, which the sweep reaches only if k f1 <= s2). K is that
    // floor, capped at 5, the plan's design choice (Eq. 167's K = min(5, floor(f2/f1)); Table 90): written here as
    // "reach >= 6 gives 5", which is min(5, floor(reach)) for every reach >= 1.
    const double reach = s2 / f1;
    const int K = reach >= 6.0 ? 5 : static_cast<int>(std::floor(reach));
    h.highest = K;
    if (K < 2) {
        h.message = "No harmonics: the band is less than an octave.";
        return h;
    }
    // Eq. (167): one window for every response, from t_k - p to t_k + w, half-Hann tapers of p at both ends; w at
    // most 0.1 s, since the noise in a window grows with its length while the response's energy does not (Eq. 172).
    // The derivation of the length: harmonic k's response lies at t_1 - L ln k (Novak et al. 2015, Eq. 34), so two
    // neighbouring responses k - 1 and k lie L ln k - L ln(k - 1) = L ln(k / (k - 1)) apart, a gap that shrinks as k
    // grows; the smallest is the one between K - 1 and K. A window that starts at t_k - p and reaches t_k + w must stop
    // short of the window of harmonic k - 1, which starts p before that response's place t_k + L ln(k / (k - 1)), so
    // w + p must stay below that gap. The factor 0.8 (w four fifths of the smallest gap) and p = w / 5 (so that
    // w + p = 0.96 of the gap, leaving 4 % of it, and the tapers, as the margin) are the plan's design choices
    // (Eq. 167). Worked example from the plan:
    // a 2 s sweep from 100 Hz to 10 kHz has L = 0.43 s, so w = 0.8 x 0.43 x ln(5/4) = 76.8 ms and p = 15.4 ms.
    const double w = std::min(0.8 * L * std::log(static_cast<double>(K) / (K - 1)), kMaxWindowS), p = w / 5.0;
    h.window_ms = 1000.0 * w;
    h.pre_ms = 1000.0 * p;
    h.resolution_hz = 1.0 / (w + p);
    const auto nw = static_cast<int64_t>(std::llround(w * fs)), np = static_cast<int64_t>(std::llround(p * fs));
    const int64_t n = nw + np;
    // A window of fewer than 16 frames (or a taper of less than one frame) would hold too little of a response to give
    // a level; the floor of 16 is a design choice.
    if (np < 1 || n < 16) {
        h.message = "No harmonics: the sweep is too short for this band.";
        return h;
    }
    // The half-Hann tapers: the first np frames rise as 0.5 - 0.5 cos(pi (i + 0.5) / np) and the last np fall as its
    // mirror image, which is the Hann window w_j = (1 - cos(2 pi j / N)) / 2 (G. Heinzel, A. Ruediger, R. Schilling,
    // "Spectrum and spectral density estimation by the Discrete Fourier transform (DFT), including a comprehensive list
    // of window functions and some new flat-top windows", Max-Planck-Institut fuer Gravitationsphysik, Hannover, 15
    // February 2002, Eq. (17), p. 12; handle https://hdl.handle.net/11858/00-001M-0000-0013-557A-5; plan reference
    // [A4]) cut at its peak, N = 2 np, and sampled at the frames' midpoints j = i + 0.5. Sampling at the midpoints
    // makes the taper symmetric about the window's middle and keeps its first and last values above 0, so that no frame
    // of the window is thrown away. The flat middle (weight 1) passes the response unchanged.
    std::vector<double> taper(static_cast<size_t>(n), 1.0);
    for (int64_t i = 0; i < np; ++i) {
        const double v = 0.5 - 0.5 * std::cos(kPi * (static_cast<double>(i) + 0.5) / static_cast<double>(np));
        taper[static_cast<size_t>(i)] = v;
        taper[static_cast<size_t>(n - 1 - i)] = v;
    }
    // Zero padding to a power of two of at least twice the window's length and at least half the sample rate, as the
    // page's gate pads (plan Section 46, "The windows"). Twice the length samples the window's spectrum at least twice
    // per 1 / (w + p) of resolution, so that a band of Eq. (168) does not fall between two widely spaced bins; half the
    // sample rate in points gives a bin spacing df = fs / nfft of at most 2 Hz, so that even the narrow bands at the
    // lowest frequencies hold bins (a 24th of an octave at 100 Hz is 2.9 Hz wide). Both factors are design choices.
    const uint32_t nfft = pow2_at_least(static_cast<uint64_t>(std::max<int64_t>(2 * n, imp.sample_rate / 2)));
    const double df = fs / nfft;
    FftRealD* plan = fft_reald_create(nfft);
    if (plan == nullptr) {
        h.ok = false;
        return h;
    }
    std::vector<double> x(nfft), spec(2 * (nfft / 2 + 1)), work(nfft);
    std::vector<std::vector<double>> power(static_cast<size_t>(K) + 1);
    // All windows use the same peak as H1. The sweep passes k*f exactly L*ln(k) seconds after f,
    // so division shifts the k-th response that far earlier. Subtract np to include its leading taper.
    const int64_t t1 = imp.peak_frame;
    for (int k = 1; k <= K; ++k) {
        const int64_t start = t1 - std::llround(L * std::log(static_cast<double>(k)) * fs) - np;
        if (start < imp.first_frame || start + n > imp.end_frame) {
            if (k == 1) {
                fft_reald_destroy(plan);
                h.message = "No harmonics: the linear response lies at the edge of the record.";
                return h;
            }
            h.cut.push_back(k);
            continue;
        }
        std::fill(x.begin(), x.end(), 0.0);
        const auto off = static_cast<size_t>(start - imp.first_frame);
        for (int64_t i = 0; i < n; ++i)
            x[static_cast<size_t>(i)] = static_cast<double>(imp.samples[off + static_cast<size_t>(i)]) *
                                        taper[static_cast<size_t>(i)];
        if (fft_reald_forward(plan, x.data(), spec.data(), work.data()) != 0) continue;
        // |X_k(b)|^2 unnormalised: every window has the same length, taper and transform size, so any scale factor
        // (Heinzel et al. 2002's S1^2 of Eq. 23, p. 15) cancels in the ratios P_k(k f) / P_1(f) of Eq. (168).
        auto& pw = power[static_cast<size_t>(k)];
        pw.resize(nfft / 2 + 1);
        for (size_t b = 0; b < pw.size(); ++b) pw[b] = spec[2 * b] * spec[2 * b] + spec[2 * b + 1] * spec[2 * b + 1];
    }
    // The noise window (Eq. 172): the last n frames of the decay tail, ending tail_s after the origin, where neither
    // the response nor a harmonic lies. Noise at nu reaches the response at tau from tau + L ln(nu/f1) after the
    // origin, and the capture covers the sweep and the tail after it for certain: up to tail_s every frequency of the
    // band has its noise, past it (the search's slack) the capture may have ended. None when the window would reach
    // back into the linear response's window.
    std::vector<double> noise;
    h.noise_from_ms = kNaN;
    const int64_t noise_end = std::min<int64_t>(imp.end_frame, std::llround(imp.tail_s * fs));
    const int64_t noise_start = noise_end - n;
    if (noise_start >= t1 - np + n) {
        std::fill(x.begin(), x.end(), 0.0);
        const auto off = static_cast<size_t>(noise_start - imp.first_frame);
        for (int64_t i = 0; i < n; ++i)
            x[static_cast<size_t>(i)] = static_cast<double>(imp.samples[off + static_cast<size_t>(i)]) *
                                        taper[static_cast<size_t>(i)];
        if (fft_reald_forward(plan, x.data(), spec.data(), work.data()) == 0) {
            noise.resize(nfft / 2 + 1);
            for (size_t b = 0; b < noise.size(); ++b)
                noise[b] = spec[2 * b] * spec[2 * b] + spec[2 * b + 1] * spec[2 * b + 1];
            h.noise_from_ms = 1000.0 * static_cast<double>(noise_start) / fs;
        }
    }
    fft_reald_destroy(plan);

    // The frequencies (Eq. 168) and the range of every harmonic (Eq. 169).
    // jmax: the last j with f1 2^(j/24) <= f2, i.e. j <= 24 log2(f2/f1). The 1e-9 lets a band whose width is a whole
    // number of 24ths of an octave keep its top point when log2 rounds to just below the whole number; a design choice,
    // far below the 1/24 spacing.
    const int jmax = static_cast<int>(std::floor(std::log2(ratio) * kPointsPerOctave + 1e-9));
    for (int j = 0; j <= jmax; ++j) h.freq_hz.push_back(f1 * std::pow(2.0, static_cast<double>(j) / kPointsPerOctave));
    const size_t m = h.freq_hz.size();
    // Eq. (169), the lower limit. The sweep's frequency is f(t) = s1 exp(t / L) (Novak et al. 2015, Eq. 35), so its
    // fade-in of kFadeS covers s1 to s1 exp(kFadeS / L), where the reference is weaker than the output assumes and a
    // level reads wrong; and the window's short length smears the response's edge at s1 over a few multiples of its
    // resolution 1 / (w + p): five of them is the plan's design choice (Eq. 169). The plan's worked example:
    // max(100 exp(0.02 / 0.43), 100 + 5 x 10.9) = 154 Hz for the default 2 s sweep from 100 Hz to 10 kHz.
    const double f_lo = std::max(s1 * std::exp(kFadeS / L), s1 + 5.0 / (w + p));
    std::vector<std::complex<double>> F1, Fk;
    if (unfilter != nullptr) {
        F1.resize(m);
        filter_ratio_eval(*unfilter, h.freq_hz.data(), m, F1.data());
        h.filter_corrected = true;
    }
    std::vector<double> p1(m);
    for (size_t i = 0; i < m; ++i) p1[i] = band_power(power[1], df, h.freq_hz[i]);
    std::vector<double> sum(m, 0.0), noise_sum(m, 0.0);
    std::vector<int> count(m, 0);
    bool any = false;
    for (int k = 2; k <= K; ++k) {
        SweepHarmonic hk;
        hk.k = k;
        hk.offset_ms = -1000.0 * L * std::log(static_cast<double>(k));
        hk.low_hz = f_lo;
        // Eq. (169), the upper limit: the fade-out covers s2 exp(-kFadeS / L) to s2, and the k-th harmonic of f must
        // lie below its start, k f <= s2 exp(-kFadeS / L).
        hk.high_hz = s2 * std::exp(-kFadeS / L) / k;
        hk.dbc.assign(m, kNaN);
        hk.noise_dbc.assign(m, kNaN);
        const bool present = !power[static_cast<size_t>(k)].empty();
        if (present && unfilter != nullptr) {
            std::vector<double> kf(m);
            for (size_t i = 0; i < m; ++i) kf[i] = k * h.freq_hz[i];
            Fk.assign(m, {});
            filter_ratio_eval(*unfilter, kf.data(), m, Fk.data());
        }
        for (size_t i = 0; present && i < m; ++i) {
            const double f = h.freq_hz[i];
            // The relative 1e-12 keeps a grid point that equals a limit up to rounding (a design choice, some
            // thousands of times the double's 2.2e-16 and far below any spacing of the grid).
            if (f < f_lo * (1.0 - 1e-12) || f > hk.high_hz * (1.0 + 1e-12)) continue;
            // The plot uses the driving frequency f. The k-th harmonic was received at k*f, so its
            // power and input-filter correction both use k*f while the fundamental uses f.
            const double pk = band_power(power[static_cast<size_t>(k)], df, k * f);
            if (!(p1[i] > 0.0) || !std::isfinite(pk)) continue;
            // Eqs. (166) and (168): HD_k(f) = |H_k(k f)| / |H_1(f)|, here from band powers, sqrt(P_k(k f) / P_1(f)).
            // Why the ratio of the two responses is the harmonic distortion of a sine: by Novak et al.'s Eq. (10),
            // y(t) = sum_k sin(k phi(t)) * h_k(t), a sine of frequency f excites in the k-th branch the input
            // sin(k 2 pi f t), whose output has the amplitude |H_k(k f)|, against |H_1(f)| for the fundamental. The
            // plan's Section 46 adds why one sweep gives that ratio at every f: the k-th harmonic of the sweep is a
            // sweep with the same rate constant, so the stationary-phase spectra of both scale alike and their ratio
            // keeps A_k / A.
            double hd = std::sqrt(pk / p1[i]);
            // Eq. (172): the noise floor of that reading, the noise window's band power at k f over the same P_1(f).
            double fl = noise.empty() ? kNaN : std::sqrt(band_power(noise, df, k * f) / p1[i]);
            // With the input filter on, the response input's filter shaped the fundamental by |F(f)| and the harmonic
            // by |F(k f)|; multiplying by |F(f)| / |F(k f)| undoes both (interfaces.md, Section 20.4; plan Section 46,
            // as the stepped sine's harmonics are corrected).
            if (unfilter != nullptr) {
                const double a = std::abs(F1[i]), b = std::abs(Fk[i]);
                hd = b > 0.0 ? hd * a / b : kNaN;
                fl = b > 0.0 ? fl * a / b : kNaN;
            }
            if (!std::isfinite(hd) || !(hd > 0.0)) continue;
            hk.dbc[i] = 20.0 * std::log10(hd);
            sum[i] += hd * hd;
            ++count[i];
            if (std::isfinite(fl) && fl > 0.0) {
                hk.noise_dbc[i] = 20.0 * std::log10(fl);
                noise_sum[i] += fl * fl;
            }
            any = true;
        }
        h.harmonics.push_back(std::move(hk));
    }
    h.thd_dbc.assign(m, kNaN);
    h.thd_noise_dbc.assign(m, kNaN);
    // Eq. (170): THD(f) = sqrt(sum_k HD_k(f)^2) over the harmonics read at f, so 20 log10 THD = 10 log10 sum HD_k^2.
    // This is the root-sum-square of the harmonic amplitudes relative to the fundamental that IEEE Std 1241-2010
    // defines (https://doi.org/10.1109/IEEESTD.2011.5692956, Clause 8.8.1, Eq. (50), p. 52), there over the 2nd to
    // the 10th harmonic unless specified, here over the 2nd to the K-th read at f (K <= 5).
    for (size_t i = 0; i < m; ++i) {
        if (count[i] > 0) h.thd_dbc[i] = 10.0 * std::log10(sum[i]);
        if (count[i] > 0 && noise_sum[i] > 0.0) h.thd_noise_dbc[i] = 10.0 * std::log10(noise_sum[i]);
    }
    if (!h.cut.empty()) {
        h.message = (h.cut.size() == 1 ? "Harmonic " : "Harmonics ") + list_text(h.cut) +
                    " cut: the response kept is too short. Shorten the tail or the sweep.";
    } else if (!any) {
        h.message = "No harmonics: the sweep is too short for this band.";
    }
    return h;
}

yyjson_mut_val* sweep_harmonics_json(yyjson_mut_doc* d, const SweepHarmonics& h) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    const auto numbers = [d](const std::vector<double>& v) {
        yyjson_mut_val* a = yyjson_mut_arr(d);
        for (double x : v) {
            if (std::isfinite(x)) yyjson_mut_arr_append(a, yyjson_mut_real(d, x));
            else yyjson_mut_arr_append(a, yyjson_mut_null(d));
        }
        return a;
    };
    jset_str(d, o, "type", "fra_harmonics");
    jset_int(d, o, "run", static_cast<int64_t>(h.run));
    jset_num(d, o, "low_hz", h.low_hz);
    jset_num(d, o, "high_hz", h.high_hz);
    jset_int(d, o, "sample_rate", h.sample_rate);
    jset_num(d, o, "rate_constant_s", h.rate_constant_s);
    jset_int(d, o, "highest", h.highest);
    jset_num(d, o, "window_ms", h.window_ms);
    jset_num(d, o, "pre_ms", h.pre_ms);
    jset_num_or_null(d, o, "resolution_hz", h.highest >= 2 ? h.resolution_hz : kNaN);
    jset_val(d, o, "freq_hz", numbers(h.freq_hz));
    jset_val(d, o, "thd_dbc", numbers(h.thd_dbc));
    jset_val(d, o, "thd_noise_dbc", numbers(h.thd_noise_dbc));
    jset_num_or_null(d, o, "noise_from_ms", h.noise_from_ms);
    yyjson_mut_val* hs = yyjson_mut_arr(d);
    for (const SweepHarmonic& hk : h.harmonics) {
        yyjson_mut_val* e = yyjson_mut_obj(d);
        jset_int(d, e, "k", hk.k);
        jset_num(d, e, "low_hz", hk.low_hz);
        jset_num(d, e, "high_hz", hk.high_hz);
        jset_num(d, e, "offset_ms", hk.offset_ms);
        jset_val(d, e, "dbc", numbers(hk.dbc));
        jset_val(d, e, "noise_dbc", numbers(hk.noise_dbc));
        yyjson_mut_arr_append(hs, e);
    }
    jset_val(d, o, "harmonics", hs);
    yyjson_mut_val* cut = yyjson_mut_arr(d);
    for (int k : h.cut) yyjson_mut_arr_append(cut, yyjson_mut_int(d, k));
    jset_val(d, o, "cut", cut);
    jset_bool(d, o, "filter_corrected", h.filter_corrected);
    jset_str(d, o, "message", h.message);
    return o;
}
