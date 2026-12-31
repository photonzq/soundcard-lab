// Pure numerical and formatting functions of the FRA part (a port of frontend/scm_client/fra.py and the FRA helpers of
// frontend/gateway.py).
#include "fra_calc.h"

#include <algorithm>
#include <cfloat>
#include <cmath>
#include <cstring>
#include <limits>

#include "fft.h"

namespace {

constexpr double kPi = 3.1415926535897932384626433832795;
const double kNaN = std::numeric_limits<double>::quiet_NaN();

// Python's round() of a float, which rounds halfway cases to the even neighbour ("if two multiples are equally close,
// rounding is done toward the even choice", Python 3 documentation, Built-in Functions, round), as numpy.rint does.
// std::llrint rounds in the current rounding mode, which the gateway never changes from round-to-nearest, where
// halfway cases go to even (cppreference, std::rint, Notes), so the two agree, including on the gate's ends.
int64_t py_round(double x) { return static_cast<int64_t>(std::llrint(x)); }

// The principal value of a phase in degrees, in [-180, 180): fmod truncates towards zero, so a negative remainder is
// moved up by 360 to give the floored modulo of Python's %.
double wrap_deg(double deg) {
    double r = std::fmod(deg + 180.0, 360.0);
    if (r < 0.0) r += 360.0;
    return r - 180.0;
}

uint32_t fra_next_pow2(uint64_t v) {
    if (v <= 1) return 1;
    uint64_t p = 1;
    while (p < v) p <<= 1;
    return static_cast<uint32_t>(p);
}

void append_u16_le(std::string* s, uint16_t v) {
    char b[2] = {static_cast<char>(v & 0xFFu), static_cast<char>((v >> 8) & 0xFFu)};
    s->append(b, 2);
}

void append_u32_le(std::string* s, uint32_t v) {
    char b[4] = {
        static_cast<char>(v & 0xFFu), static_cast<char>((v >> 8) & 0xFFu),
        static_cast<char>((v >> 16) & 0xFFu), static_cast<char>((v >> 24) & 0xFFu),
    };
    s->append(b, 4);
}


}  // namespace

bool fra_impulse_from_result(const Result& r, FraImpulse* out) {
    if (out == nullptr || r.h.points == 0) return false;
    if (r.values.size() < static_cast<size_t>(r.h.points) * sizeof(float)) return false;
    ImpulseResultInfo info = {};
    std::memcpy(&info, r.raw_header + 152, sizeof(info));
    out->run = info.run_id;
    out->level_dbfs = info.level_dbfs;
    out->low_hz = info.low_hz;
    out->high_hz = info.high_hz;
    out->sweep_s = info.sweep_s;
    out->tail_s = info.tail_s;
    out->first_frame = info.first_frame;
    out->peak_frame = info.peak_frame;
    out->sample_rate = static_cast<int32_t>(r.h.sample_rate);
    out->output = info.output_channel;
    out->response = info.response_channel;
    out->reference = info.reference_channel;
    out->excitation = info.excitation;
    out->rms_dbfs = info.rms_dbfs;
    out->periods = info.periods;
    out->level_rms = info.level_rms != 0;
    out->filtered = (r.h.flags & RESF_FILTERED) != 0;
    out->partial = (r.h.flags & RESF_PARTIAL) != 0;
    out->has_unfilter = false;
    out->unfilter = FilterRatio{};
    out->samples.resize(r.h.points);
    std::memcpy(out->samples.data(), r.f32(), static_cast<size_t>(r.h.points) * sizeof(float));
    // the noise impulse, the second channel when the engine has one (plan Section 45); with RESF_UNITY the last channel
    // is the unity path's impulse (fra_impulse_review.md, finding 1), and the noise is there only with three
    out->noise.clear();
    const uint32_t unity_rows = (r.h.flags & RESF_UNITY) != 0 ? 1u : 0u;
    if (r.h.channels >= 2 + unity_rows && r.values.size() >= 2 * static_cast<size_t>(r.h.points) * sizeof(float)) {
        out->noise.resize(r.h.points);
        std::memcpy(out->noise.data(), r.f32() + r.h.points, static_cast<size_t>(r.h.points) * sizeof(float));
    }
    // the unity path's impulse, the last channel with RESF_UNITY (fra_impulse_review.md, finding 1)
    out->unity.clear();
    if (unity_rows && r.h.channels >= 2 &&
        r.values.size() >= static_cast<size_t>(r.h.channels) * r.h.points * sizeof(float)) {
        out->unity.resize(r.h.points);
        std::memcpy(out->unity.data(), r.f32() + static_cast<size_t>(r.h.channels - 1) * r.h.points,
                    static_cast<size_t>(r.h.points) * sizeof(float));
    }
    // the band played (layout version 16), the analysis band where it is 0
    out->excite_low_hz = info.excite_low_hz > 0.0f ? info.excite_low_hz : info.low_hz;
    out->excite_high_hz = info.excite_high_hz > 0.0f ? info.excite_high_hz : info.high_hz;
    out->end_frame = out->first_frame + static_cast<int64_t>(out->samples.size());
    return true;
}

yyjson_mut_val* fra_impulse_json(yyjson_mut_doc* d, const FraImpulse& imp) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "fra_impulse");
    jset_int(d, o, "run", static_cast<int64_t>(imp.run));
    jset_num(d, o, "level_dbfs", imp.level_dbfs);
    jset_num(d, o, "low_hz", imp.low_hz);
    jset_num(d, o, "high_hz", imp.high_hz);
    // the band the excitation played, beyond the analysis band with margins (fra_impulse_review.md, finding 1)
    if (imp.excite_low_hz > 0.0 && imp.excite_high_hz > 0.0) {
        jset_num(d, o, "excite_low_hz", imp.excite_low_hz);
        jset_num(d, o, "excite_high_hz", imp.excite_high_hz);
    }
    jset_num(d, o, "sweep_s", imp.sweep_s);
    jset_num(d, o, "tail_s", imp.tail_s);
    jset_int(d, o, "first_frame", imp.first_frame);
    jset_int(d, o, "end_frame", imp.end_frame);
    jset_int(d, o, "peak_frame", imp.peak_frame);
    jset_int(d, o, "sample_rate", imp.sample_rate);
    jset_int(d, o, "output", static_cast<int64_t>(imp.output));
    jset_int(d, o, "response", static_cast<int64_t>(imp.response));
    jset_int(d, o, "reference", static_cast<int64_t>(imp.reference));
    jset_int(d, o, "excitation", static_cast<int64_t>(imp.excitation));
    if (std::isfinite(imp.rms_dbfs)) jset_num(d, o, "rms_dbfs", imp.rms_dbfs);
    else jset_null(d, o, "rms_dbfs");
    jset_int(d, o, "periods", static_cast<int64_t>(imp.periods));
    jset_str(d, o, "level", imp.level_rms ? "rms" : "peak");
    if (imp.partial) jset_bool(d, o, "partial", true);  // left out of a complete impulse, which stays as it was
    return o;
}

FraGateResult fra_impulse_gate(const FraImpulse& imp, double start_ms, double end_ms, double taper_ms, bool at_peak) {
    FraGateResult res = {};
    res.ok = false;
    res.at_peak = at_peak;
    res.filter_corrected = false;
    res.equaliser_corrected = false;

    // scale converts milliseconds to frames. The gate's ends may lie half a frame outside the recorded impulse, so that
    // times rounded to the nearest frame (py_round below) still fall on recorded frames.
    const double scale = static_cast<double>(imp.sample_rate) / 1000.0;
    if (!(std::isfinite(start_ms) && std::isfinite(end_ms) && std::isfinite(taper_ms))) {
        res.error = "Enter finite gate times.";
        return res;
    }
    if (!(static_cast<double>(imp.first_frame) / scale - 0.5 / scale <= start_ms && start_ms < end_ms &&
          end_ms <= static_cast<double>(imp.end_frame) / scale + 0.5 / scale)) {
        res.error = "Put the start and end of the gate inside the recorded impulse.";
        return res;
    }
    const int64_t start = std::max(imp.first_frame, py_round(start_ms * scale));
    const int64_t end = std::min(imp.end_frame, py_round(end_ms * scale));
    const int64_t n = end - start;
    // At least 16 samples (a design choice of fra.py's gate, which this ports; the MLS orders are bounded so that one
    // period holds at least this gate, interfaces.md, Section 13), and each taper at most half the gate, so that the
    // rising and the falling taper do not overlap.
    if (n < 16 || !(0.0 <= taper_ms && taper_ms <= (static_cast<double>(n) / 2.0) / scale)) {
        res.error = "The gate needs at least 16 samples and room for both tapers.";
        return res;
    }
    const int64_t taper = std::min(py_round(taper_ms * scale), n / 2);

    // The gate covers [start, end) in signed impulse frames. Padding makes the FFT grid finer
    // for phase unwrapping and plotting. The nominal resolution below still uses the n gated samples.
    // nfft is the power of two at or above max(2 n, fs / 2), as fra.py's gate has it (a design choice): at least twice
    // the gate, so that the zero-padded spectrum interpolates between the gate's own bins, and at least half a second's
    // worth of samples, a grid of at most 2 Hz whatever the gate, which keeps neighbouring bins close in phase.
    const uint32_t nfft = fra_next_pow2(static_cast<uint64_t>(std::max<int64_t>(2 * n, imp.sample_rate / 2)));
    std::vector<double> x(nfft, 0.0);
    const size_t off = static_cast<size_t>(start - imp.first_frame);
    for (int64_t i = 0; i < n; ++i) x[static_cast<size_t>(i)] = static_cast<double>(imp.samples[off + static_cast<size_t>(i)]);
    // the noise impulse through the same gate (plan Section 45.6)
    const bool with_noise = imp.noise.size() == imp.samples.size();
    std::vector<double> xn(with_noise ? nfft : 0, 0.0);
    for (int64_t i = 0; with_noise && i < n; ++i)
        xn[static_cast<size_t>(i)] = static_cast<double>(imp.noise[off + static_cast<size_t>(i)]);
    // The tapers: the first and the last `taper` samples of the gate are weighted by the rising half of a Hann window,
    // w_i = 0.5 - 0.5 cos(pi (i + 0.5) / taper) = sin^2(pi (i + 0.5) / (2 taper)), mirrored at the end, a
    // cosine-tapered (Tukey) gate. Sampling at the half-integers i + 0.5 makes the ramp symmetric,
    // w_i + w_{taper-1-i} = 1, and never
    // exactly 0 or 1, so no gated sample is discarded. A smooth ramp instead of a cut lowers the spectral leakage of
    // the gate's edges; the noise impulse takes the same weights, so that its SNR (Eq. 163) is that of the gated data.
    if (taper > 0) {
        for (int64_t i = 0; i < taper; ++i) {
            const double w = 0.5 - 0.5 * std::cos(kPi * (static_cast<double>(i) + 0.5) / static_cast<double>(taper));
            x[static_cast<size_t>(i)] *= w;
            x[static_cast<size_t>(n - 1 - i)] *= w;
            if (with_noise) {
                xn[static_cast<size_t>(i)] *= w;
                xn[static_cast<size_t>(n - 1 - i)] *= w;
            }
        }
    }

    FftRealD* plan = fft_reald_create(nfft);
    if (plan == nullptr) {
        res.error = "Out of memory for FFT.";
        return res;
    }
    const size_t n_half = static_cast<size_t>(nfft / 2 + 1);
    std::vector<double> spec(2 * n_half, 0.0);
    std::vector<double> work(nfft, 0.0);
    const int rc = fft_reald_forward(plan, x.data(), spec.data(), work.data());
    // the gated noise's power on every bin, as prefix sums for the averages of Eq. (163)
    std::vector<double> noise_sum;
    if (with_noise && rc == 0) {
        std::vector<double> nspec(2 * n_half, 0.0);
        if (fft_reald_forward(plan, xn.data(), nspec.data(), work.data()) == 0) {
            noise_sum.assign(n_half + 1, 0.0);
            for (size_t k = 0; k < n_half; ++k)
                noise_sum[k + 1] = noise_sum[k] + nspec[2 * k] * nspec[2 * k] + nspec[2 * k + 1] * nspec[2 * k + 1];
        }
    }
    fft_reald_destroy(plan);
    if (rc != 0) {
        res.error = "FFT failed.";
        return res;
    }

    const double df = static_cast<double>(imp.sample_rate) / static_cast<double>(nfft);
    const int64_t lo = std::max<int64_t>(0, static_cast<int64_t>(std::ceil(imp.low_hz / df)));
    const int64_t hi = std::min<int64_t>(static_cast<int64_t>(n_half - 1),
                                         static_cast<int64_t>(std::floor(imp.high_hz / df)));
    if (hi < lo) {
        res.error = "Frequency range contains no FFT bins.";
        return res;
    }

    const size_t m = static_cast<size_t>(hi - lo + 1);
    // The FFT takes start as time zero. Move zero near the energy before unwrapping so that a
    // long propagation delay contributes few turns to the residual phase. A gate on a later echo
    // can exclude the peak, so use its midpoint then. The two shifts add to start minus the
    // requested phase origin (the peak or frame zero), independent of this temporary centre.
    const int64_t centre = (start <= imp.peak_frame && imp.peak_frame < end) ? imp.peak_frame : (start + n / 2);
    const double shift_frames = static_cast<double>(start - centre);
    const double delay_frames = static_cast<double>(centre - (at_peak ? imp.peak_frame : 0));

    std::vector<double> f(m), magnitude(m), delay_phase(m), phase(m), h_angle(m), unwrapped(m, kNaN);
    double max_mag = 0.0;
    for (size_t i = 0; i < m; ++i) {
        const size_t bin = static_cast<size_t>(lo) + i;
        const double fi = df * static_cast<double>(bin);
        f[i] = fi;
        const std::complex<double> raw(spec[2 * bin], spec[2 * bin + 1]);
        const double a_shift = -2.0 * kPi * fi * shift_frames / static_cast<double>(imp.sample_rate);
        const std::complex<double> h = raw * std::polar(1.0, a_shift);
        const double mag = std::abs(h);
        magnitude[i] = mag;
        if (mag > max_mag) max_mag = mag;
        h_angle[i] = std::arg(h);
        const double dp = -360.0 * fi * delay_frames / static_cast<double>(imp.sample_rate);
        delay_phase[i] = dp;
        const std::complex<double> hd = h * std::polar(1.0, dp * (kPi / 180.0));
        phase[i] = std::arg(hd) * (180.0 / kPi);
    }

    // Unwrap contiguous valid segments on the full FFT grid near the impulse, then add the reference delay analytically.
    // A bin counts as valid when its magnitude exceeds 32 eps times the largest, fra.py's threshold (a design choice):
    // below it the bin is at the rounding level of the transform, its phase is noise, and an unwrap across it would
    // insert spurious turns.
    const double thresh = 32.0 * DBL_EPSILON * max_mag;
    size_t i = 0;
    while (i < m) {
        if (!(magnitude[i] > thresh)) {
            ++i;
            continue;
        }
        const size_t seg_start = i;
        while (i < m && magnitude[i] > thresh) ++i;
        const size_t seg_end = i;
        double acc = 0.0;
        double prev_rad = h_angle[seg_start];
        const double p0 = prev_rad * (180.0 / kPi) + delay_phase[seg_start];
        // Anchor each segment to the first wrapped value by one constant number of turns.
        // A spectral zero separates segments because phase is undefined there.
        const double branch = 360.0 * std::rint((p0 - phase[seg_start]) / 360.0);
        unwrapped[seg_start] = p0 - branch;
        for (size_t j = seg_start + 1; j < seg_end; ++j) {
            const double cur = h_angle[j];
            double dd = cur - prev_rad;
            // Match numpy.unwrap: map delta into (-pi, pi] (modulo 2*pi, -pi mapped to +pi when dd > 0).
            // numpy/lib/_function_base_impl.py at the tag v2.3.5, unwrap, lines 1798 to 1822 (BSD-3-Clause); the same
            // port as unwrap() in pz_fit.cpp, where each line is matched to numpy's.
            double ddmod = std::fmod(dd + kPi, 2.0 * kPi);
            if (ddmod < 0.0) ddmod += 2.0 * kPi;
            ddmod -= kPi;
            if (ddmod == -kPi && dd > 0.0) ddmod = kPi;
            const double corr = (std::abs(dd) < kPi) ? 0.0 : (ddmod - dd);
            acc += corr;
            prev_rad = cur;
            const double pj = (cur + acc) * (180.0 / kPi) + delay_phase[j];
            unwrapped[j] = pj - branch;
        }
    }
    for (size_t j = 0; j < m; ++j) {
        if (!std::isfinite(unwrapped[j])) phase[j] = kNaN;
    }

    // Reduce only after unwrapping. Adjacent displayed points can span many FFT bins and
    // more than half a turn of phase, especially towards the top of the band.
    // Sample onto unique rounded indices of np.geomspace(lo, hi, 1800) - lo.
    // 1800 logarithmically spaced points over the band are fra.py's choice (a design choice); numpy.geomspace returns
    // its two ends exactly (numpy/_core/function_base.py at the tag v2.3.5, geomspace, lines 440 to 445, which set
    // result[0] = start and result[-1] = stop), which the loop reproduces by taking lo and hi themselves for k = 0 and
    // k = 1799 instead of
    // 10^(log10 lo) and 10^(log10 hi). Where the bins are denser than the points (the low end), duplicates are dropped,
    // as numpy.unique does in fra.py.
    std::vector<size_t> bins;
    bins.reserve(1800);
    if (lo == hi) {
        bins.push_back(0);
    } else {
        const double log_lo = std::log10(static_cast<double>(lo));
        const double log_hi = std::log10(static_cast<double>(hi));
        int64_t last_b = -1;
        for (int k = 0; k < 1800; ++k) {
            double v;
            if (k == 0) v = static_cast<double>(lo);
            else if (k == 1799) v = static_cast<double>(hi);
            else v = std::pow(10.0, log_lo + (log_hi - log_lo) * (static_cast<double>(k) / 1799.0));
            int64_t b = py_round(v);
            if (b < lo) b = lo;
            if (b > hi) b = hi;
            if (b != last_b) {
                bins.push_back(static_cast<size_t>(b - lo));
                last_b = b;
            }
        }
    }

    res.ok = true;
    res.start_ms = static_cast<double>(start) / scale;
    res.end_ms = static_cast<double>(end) / scale;
    res.taper_ms = static_cast<double>(taper) / scale;
    res.gate_resolution_hz = static_cast<double>(imp.sample_rate) / static_cast<double>(n);
    res.freq_hz.resize(bins.size());
    res.mag_db.resize(bins.size());
    res.phase_deg.resize(bins.size());
    res.unwrapped_phase_deg.resize(bins.size());
    for (size_t k = 0; k < bins.size(); ++k) {
        const size_t idx = bins[k];
        res.freq_hz[k] = f[idx];
        // The floor 1e-15 (-300 dB) only keeps log10 of an exactly zero bin finite; a design choice.
        res.mag_db[k] = 20.0 * std::log10(std::max(magnitude[idx], 1e-15));
        res.phase_deg[k] = phase[idx];
        res.unwrapped_phase_deg[k] = unwrapped[idx];
    }
    if (!noise_sum.empty()) {
        // Eq. (163): the noise power averaged over the bins within +-1/12 octave of the point, at least the bin and its
        // two neighbours, on the whole grid of the transform
        // (framework_plan.md, Section 45.6) One bin's |N|^2 scatters as an exponential variable, by +-100 % of its
        // mean, so it is averaged; the band f / 2^(1/12) to f 2^(1/12) is one sixth of an octave wide, a design choice
        // there. The prefix sums make each average one subtraction: sum_{a..b} = noise_sum[b + 1] - noise_sum[a].
        const double twelfth_octave = std::pow(2.0, 1.0 / 12.0);
        res.snr_db.resize(bins.size());
        for (size_t k = 0; k < bins.size(); ++k) {
            const size_t bin = static_cast<size_t>(lo) + bins[k];
            const double fi = df * static_cast<double>(bin);
            int64_t a = static_cast<int64_t>(std::ceil(fi / twelfth_octave / df));
            int64_t b = static_cast<int64_t>(std::floor(fi * twelfth_octave / df));
            a = std::max<int64_t>(0, std::min<int64_t>(a, static_cast<int64_t>(bin) - 1));
            b = std::min<int64_t>(static_cast<int64_t>(n_half) - 1, std::max<int64_t>(b, static_cast<int64_t>(bin) + 1));
            const double mean = (noise_sum[static_cast<size_t>(b) + 1] - noise_sum[static_cast<size_t>(a)]) /
                                static_cast<double>(b - a + 1);
            const double signal = magnitude[bins[k]] * magnitude[bins[k]];
            res.snr_db[k] = mean > 0.0 && signal > 0.0 ? 10.0 * std::log10(signal / mean) : kNaN;
        }
    }
    // The gate's own error (fra_impulse_review.md, finding 1, option D). The unity path's impulse is even about lag 0;
    // delayed to the impulse's peak it is what a device that is a pure delay there would give, and through the same
    // gate, with its phase origin at that peak whatever the measurement's origin, its gain and phase are what the gate
    // alone makes of the band-limited impulse. None when the gate leaves out the peak: an echo gated alone has no
    // such reference.
    if (imp.unity.size() == imp.samples.size() && start <= imp.peak_frame && imp.peak_frame < end) {
        FraImpulse u = {};
        u.low_hz = imp.low_hz;
        u.high_hz = imp.high_hz;
        u.sample_rate = imp.sample_rate;
        u.first_frame = imp.first_frame;
        u.end_frame = imp.end_frame;
        u.peak_frame = imp.peak_frame;
        const auto count = static_cast<int64_t>(imp.samples.size());
        const int64_t d = imp.peak_frame;  // u at frame t holds the unity path's value at frame t - d
        u.samples.assign(imp.samples.size(), 0.0f);
        for (int64_t t = std::max<int64_t>(0, d); t < std::min<int64_t>(count, count + d); ++t)
            u.samples[static_cast<size_t>(t)] = imp.unity[static_cast<size_t>(t - d)];
        const FraGateResult ug = fra_impulse_gate(u, start_ms, end_ms, taper_ms, true);
        if (ug.ok && ug.freq_hz.size() == res.freq_hz.size()) {
            res.gate_error_db = ug.mag_db;
            res.gate_error_deg = ug.unwrapped_phase_deg;
        }
    }
    return res;
}

yyjson_mut_val* fra_gate_json(yyjson_mut_doc* d, const FraImpulse& imp, const FraGateResult& g,
                              yyjson_val* revision) {
    yyjson_mut_val* o = fra_impulse_json(d, imp);
    jset_str(d, o, "type", "fra_gate");
    jset_str(d, o, "method", "impulse");
    jset_num(d, o, "start_ms", g.start_ms);
    jset_num(d, o, "end_ms", g.end_ms);
    jset_num(d, o, "taper_ms", g.taper_ms);
    jset_bool(d, o, "at_peak", g.at_peak);
    jset_num(d, o, "gate_resolution_hz", g.gate_resolution_hz);
    if (g.filter_corrected) jset_bool(d, o, "filter_corrected", true);
    if (g.equaliser_corrected) jset_bool(d, o, "equaliser_corrected", true);

    yyjson_mut_val* rows = yyjson_mut_arr(d);
    auto push_row = [&](const std::vector<double>& v) {
        yyjson_mut_val* a = yyjson_mut_arr(d);
        for (double x : v) {
            if (std::isfinite(x)) yyjson_mut_arr_append(a, yyjson_mut_real(d, x));
            else yyjson_mut_arr_append(a, yyjson_mut_null(d));
        }
        return a;
    };
    yyjson_mut_arr_append(rows, push_row(g.freq_hz));
    yyjson_mut_arr_append(rows, push_row(g.mag_db));
    yyjson_mut_arr_append(rows, push_row(g.phase_deg));
    jset_val(d, o, "rows", rows);
    jset_val(d, o, "unwrapped_phase_deg", push_row(g.unwrapped_phase_deg));
    if (!g.snr_db.empty()) jset_val(d, o, "snr_db", push_row(g.snr_db));  // plan Section 45.6
    if (!g.gate_error_db.empty()) {  // the gate's own error (fra_impulse_review.md, finding 1, option D)
        jset_val(d, o, "gate_error_db", push_row(g.gate_error_db));
        jset_val(d, o, "gate_error_deg", push_row(g.gate_error_deg));
    }
    if (revision != nullptr) jset_val(d, o, "revision", jcopy_imm(d, revision));
    return o;
}

std::string fra_impulse_wav(const FraImpulse& imp) {
    const uint32_t rate = static_cast<uint32_t>(imp.sample_rate);
    const uint32_t n_samples = static_cast<uint32_t>(imp.samples.size());
    const uint32_t data_bytes = n_samples * 4u;
    const uint32_t zero = static_cast<uint32_t>(-imp.first_frame);

    // The RIFF/WAVE layout of "Multimedia Programming Interface and Data Specifications 1.0" (IBM Corporation and
    // Microsoft Corporation, August 1991), chapter "Waveform Audio File Format (WAVE)": the sections "WAVE Format
    // Chunk" (wFormatTag, wChannels, dwSamplesPerSec, dwAvgBytesPerSec, wBlockAlign, then wBitsPerSample), "FACT Chunk"
    // (dwFileSize, the number of samples) and "Cue-Points Chunk" (dwCuePoints, then per point dwName, dwPosition,
    // fccChunk, dwChunkStart, dwBlockStart, dwSampleOffset), pp. 56 to 61 of the PDF at
    // https://www.mmsp.ece.mcgill.ca/Documents/AudioFormats/WAVE/Docs/riffmci.pdf. The format code 3 is
    // WAVE_FORMAT_IEEE_FLOAT (0x0003), which the 1991 specification does not yet list; P. Kabal's WAVE page gives it in
    // its table of format codes, with Microsoft's mmreg.h and RFC 2361 as its references
    // (https://www.mmsp.ece.mcgill.ca/Documents/AudioFormats/WAVE/WAVE.html, updated 2022-09-27).
    // The sizes: fmt 18 bytes (2 + 2 + 4 + 4 + 2 + 2, then the 2-byte cbSize), dwAvgBytesPerSec = 4 * rate and
    // wBlockAlign = 4 for one channel of 4-byte samples; fact 4 bytes; cue 4 + 24 = 28 bytes for one cue point. The
    // 1991 specification requires the fact chunk for compressed formats; Kabal's page reads the later documents as
    // requiring it for every non-PCM format, which includes floating point. That page also says a non-PCM fmt chunk
    // carries cbSize, the size of an extension that follows it: 18 bytes with cbSize = 0 for floating point, which has
    // no extension. The chunk used to be the 16 bytes of PCM, without cbSize, as fra.py's (ImpulseResponse.wav) was;
    // both now write the 18. The cue point marks the impulse's time origin: dwSampleOffset = -first_frame, the sample
    // at t = 0 within the data chunk.
    std::string chunks;
    chunks.reserve(100);
    // fmt chunk: 18 bytes, IEEE float (format 3), mono, 32-bit, cbSize 0.
    chunks.append("fmt ", 4);
    append_u32_le(&chunks, 18);
    append_u16_le(&chunks, 3);
    append_u16_le(&chunks, 1);
    append_u32_le(&chunks, rate);
    append_u32_le(&chunks, 4u * rate);
    append_u16_le(&chunks, 4);
    append_u16_le(&chunks, 32);
    append_u16_le(&chunks, 0);
    // fact chunk: sample count.
    chunks.append("fact", 4);
    append_u32_le(&chunks, 4);
    append_u32_le(&chunks, n_samples);
    // cue chunk: the reference origin is stored as a cue at -first_frame.
    chunks.append("cue ", 4);
    append_u32_le(&chunks, 28);
    append_u32_le(&chunks, 1);
    append_u32_le(&chunks, 1);
    append_u32_le(&chunks, zero);
    chunks.append("data", 4);
    append_u32_le(&chunks, 0);
    append_u32_le(&chunks, 0);
    append_u32_le(&chunks, zero);
    // data header.
    chunks.append("data", 4);
    append_u32_le(&chunks, data_bytes);

    std::string out;
    out.reserve(12 + chunks.size() + data_bytes);
    out.append("RIFF", 4);
    append_u32_le(&out, static_cast<uint32_t>(4 + chunks.size() + data_bytes));
    out.append("WAVE", 4);
    out.append(chunks);
    if (data_bytes > 0) out.append(reinterpret_cast<const char*>(imp.samples.data()), data_bytes);
    return out;
}

// The continuous phase in degrees of the filter ratio at the ascending frequencies f, for the unwrapped row: its
// principal value would put a whole turn into the corrected trace wherever the filter's phase crosses +-180 degrees
// (fra_impulse_review.md, finding 4). The FIR parts' delays, (taps - 1) / 2 frames each, are taken out analytically as
// a phase linear in f; what is left, the sections' phase and the FIR's residual, is followed through intermediate
// frequencies at most kStepHz apart, so that a fast change between two points of the reduced grid, a resonance's for
// example, is not taken for a short one. The first point keeps the principal value of what is left.
static std::vector<double> filter_ratio_phase_continuous(const FilterRatio& ratio, const std::vector<double>& f) {
    const size_t n = f.size();
    std::vector<double> out(n, kNaN);
    if (n == 0 || !(ratio.fs > 0.0)) return out;
    const auto fir_delay = [](const std::shared_ptr<const FilterDesign>& d) {
        const size_t taps = d ? filter_fir_taps(*d).size() : 0;
        return taps > 1 ? 0.5 * static_cast<double>(taps - 1) : 0.0;
    };
    const double delay = fir_delay(ratio.response) - fir_delay(ratio.reference);  // frames, as the ratio has them
    // A symmetric (linear-phase) FIR filter of N taps delays by (N - 1) / 2 frames, its phase -2 pi f (N - 1) / 2 / fs;
    // the ratio's delay is the response filter's minus the reference filter's. kStepHz and kMaxSteps are design
    // choices: phase is followed through points at most 2 Hz apart, and at most 4096 points within one interval of the
    // reduced grid, which bounds the work where the grid is sparse at high frequencies (a span above 8192 Hz is then
    // stepped more coarsely than 2 Hz).
    constexpr double kStepHz = 2.0;
    constexpr size_t kMaxSteps = 4096;  // within one interval of the reduced grid
    std::vector<double> grid;          // f[0], the frequencies between it and f[1], f[1], ...
    std::vector<size_t> at(n);         // where each f[i] lies in grid
    grid.reserve(2 * n);
    for (size_t i = 0; i < n; ++i) {
        if (i > 0 && f[i] > f[i - 1]) {
            const double span = f[i] - f[i - 1];
            const size_t steps = std::min(kMaxSteps, static_cast<size_t>(std::ceil(span / kStepHz)));
            for (size_t s = 1; s < steps; ++s) grid.push_back(f[i - 1] + span * static_cast<double>(s) / steps);
        }
        at[i] = grid.size();
        grid.push_back(f[i]);
    }
    std::vector<std::complex<double>> h(grid.size());
    filter_ratio_eval(ratio, grid.data(), grid.size(), h.data());
    bool started = false;
    double acc = 0.0, prev = 0.0;  // radians: the residual's continuous phase, and its principal value last seen
    size_t next = 0;
    for (size_t j = 0; j < grid.size(); ++j) {
        const double linear = 2.0 * kPi * grid[j] * delay / ratio.fs;  // the delay's phase is -linear
        const double residual = std::arg(h[j] * std::polar(1.0, linear));
        if (std::isfinite(residual)) {
            if (started) {
                // the step between neighbouring points reduced to the nearest value within +-pi, which assumes the
                // true phase moves by less than half a turn between points at most kStepHz apart
                double d = residual - prev;
                d -= 2.0 * kPi * std::rint(d / (2.0 * kPi));
                acc += d;
            } else {
                acc = residual;
                started = true;
            }
            prev = residual;
        }
        if (next < n && at[next] == j) {
            out[next] = std::isfinite(residual) ? (acc - linear) * (180.0 / kPi) : kNaN;
            ++next;
        }
    }
    return out;
}

void fra_gate_divide(FraGateResult* res, const FilterRatio& ratio) {
    if (res == nullptr || !res->ok || res->freq_hz.empty()) return;
    const size_t n = res->freq_hz.size();
    std::vector<std::complex<double>> h(n);
    filter_ratio_eval(ratio, res->freq_hz.data(), n, h.data());
    const std::vector<double> continuous = filter_ratio_phase_continuous(ratio, res->freq_hz);
    // Dividing by H(f) subtracts its gain in dB and its phase; the floor 1e-300 (as in fra_renormalize and
    // fra_unfilter) only keeps log10 finite for a filter response that is exactly zero, a design choice.
    for (size_t i = 0; i < n; ++i) {
        const double db = 20.0 * std::log10(std::max(std::abs(h[i]), 1e-300));
        const double deg = std::arg(h[i]) * (180.0 / kPi);
        res->mag_db[i] -= db;
        if (std::isfinite(res->phase_deg[i])) res->phase_deg[i] = wrap_deg(res->phase_deg[i] - deg);
        // the unwrapped row loses the filter's continuous phase, not its principal value (finding 4)
        if (std::isfinite(res->unwrapped_phase_deg[i])) res->unwrapped_phase_deg[i] -= continuous[i];
    }
    // the row's convention (fra_impulse_gate): its first finite point within half a turn of its wrapped value
    for (size_t i = 0; i < n; ++i) {
        if (!std::isfinite(res->unwrapped_phase_deg[i]) || !std::isfinite(res->phase_deg[i])) continue;
        const double turns = std::rint((res->unwrapped_phase_deg[i] - res->phase_deg[i]) / 360.0);
        if (turns != 0.0)
            for (double& v : res->unwrapped_phase_deg)
                if (std::isfinite(v)) v -= 360.0 * turns;
        break;
    }
    res->filter_corrected = true;
}

// THD as a power ratio is the sum of the harmonics' power ratios, THD^2 = sum_k HD_k^2 (each HD_k relative to the
// fundamental), so 10^(THD_dB / 10) = sum_k 10^(HD_k,dB / 10). When rows 7 to 9 (HD2 to HD4) were corrected, the
// measured THD's power is updated by removing each measured HD_k's power and adding the corrected one's; harmonics
// beyond the fourth, which THD may also hold, keep their measured share. The floor 1e-20 (-200 dB) keeps log10 finite
// should the difference round to zero or below; a design choice.
void fra_thd_follows(const std::vector<std::vector<double>>& measured, std::vector<std::vector<double>>* corrected) {
    if (corrected == nullptr || corrected->size() <= 9 || measured.size() <= 9) return;
    auto& out = *corrected;
    const size_t n = out[6].size();
    for (size_t i = 0; i < n; ++i) {
        const double thd = measured[6][i];
        if (!std::isfinite(thd)) continue;
        double p = std::pow(10.0, thd / 10.0);
        bool changed = false;
        for (int r : {7, 8, 9}) {
            const double a = measured[r][i], b = out[r][i];
            if (std::isfinite(a) && std::isfinite(b)) {
                p = p - std::pow(10.0, a / 10.0) + std::pow(10.0, b / 10.0);
                if (a != b) changed = true;
            }
        }
        if (changed) out[6][i] = 10.0 * std::log10(std::max(p, 1e-20));
    }
}

void fra_renormalize(std::vector<std::vector<double>>* rows, std::complex<double> h1k) {
    if (rows == nullptr) return;
    auto& out = *rows;
    // the gains only: the normalization at 1 kHz divides by a magnitude, the phases stay (plan Section 115)
    const double db = 20.0 * std::log10(std::max(std::abs(h1k), 1e-300));
    for (const int r : {1, 3}) {
        if (static_cast<size_t>(r) >= out.size()) continue;
        for (double& g : out[r])
            if (std::isfinite(g)) g -= db;
    }
}

void fra_unfilter(std::vector<std::vector<double>>* rows, int response, int ref, bool normalized) {
    if (rows == nullptr || rows->size() < 5) return;
    auto& out = *rows;
    const size_t n = out[0].size();
    if (n == 0) return;

    std::vector<bool> ok(n);
    std::vector<double> fv(n);
    for (size_t i = 0; i < n; ++i) {
        ok[i] = std::isfinite(out[0][i]) && out[0][i] > 0.0;
        fv[i] = ok[i] ? out[0][i] : 1.0;
    }

    std::vector<std::complex<double>> hr(n), hq(n, {1.0, 0.0}), h(n);
    filter_correction(response, fv.data(), n, hr.data());
    if (ref >= 0) filter_correction(ref, fv.data(), n, hq.data());
    for (size_t i = 0; i < n; ++i) h[i] = hr[i] / hq[i];

    if (normalized) {
        // the gain kept normalized at 1 kHz: the filter's magnitude there divided out, its phase not (plan Section 115)
        // 1 kHz is the frequency of the FRA's normalization (framework_plan.md, Section 115), not a free constant here.
        const FilterRatio ratio = filter_ratio(response, ref);
        const double f1k = 1000.0;
        std::complex<double> h1k(1.0, 0.0);
        filter_ratio_eval(ratio, &f1k, 1, &h1k);
        const double m = std::abs(h1k);
        if (m > 0.0)
            for (size_t i = 0; i < n; ++i) h[i] /= m;
    }

    // H1, H2 and, since results layout version 17, H_r (rows 13 and 14; framework_plan.md, Section 175.7): each a ratio
    // of the response to the reference, so each takes the same correction; a table without those rows keeps the two
    const int pairs[3][2] = {{1, 2}, {3, 4}, {13, 14}};
    for (size_t i = 0; i < n; ++i) {
        if (!ok[i]) continue;
        const double db = 20.0 * std::log10(std::max(std::abs(h[i]), 1e-300));
        const double deg = std::arg(h[i]) * (180.0 / kPi);
        for (const auto& pr : pairs) {
            if (static_cast<size_t>(pr[1]) >= out.size()) continue;
            if (std::isfinite(out[pr[0]][i])) out[pr[0]][i] -= db;
            if (std::isfinite(out[pr[1]][i])) out[pr[1]][i] = wrap_deg(out[pr[1]][i] - deg);
        }
    }

    // The harmonics' rows (HD2 to HD4, rows 7 to 9, in dBc of the fundamental): the k-th harmonic of a tone at f passes
    // the input filter at k f, so its level relative to the fundamental is corrected by the filter's gain at f minus
    // its gain at k f. Harmonics at or above half the sample rate are not corrected (the test k f < 0.5 fs below);
    // 0.4999 fs only keeps the frequencies passed to filter_correction just below the Nyquist frequency for those
    // skipped points, a design choice.
    const double fs = filter_applied_fs();
    if (out.size() > 9 && fs > 0.0) {
        std::vector<double> fk(n);
        std::vector<std::complex<double>> hk(n);
        const int hrows[3][2] = {{2, 7}, {3, 8}, {4, 9}};
        for (const auto& hr_pair : hrows) {
            const int k = hr_pair[0];
            const int row = hr_pair[1];
            for (size_t i = 0; i < n; ++i) fk[i] = std::min(static_cast<double>(k) * fv[i], 0.4999 * fs);
            filter_correction(response, fk.data(), n, hk.data());
            for (size_t i = 0; i < n; ++i) {
                if (!ok[i] || !(static_cast<double>(k) * fv[i] < 0.5 * fs)) continue;
                if (!std::isfinite(out[row][i])) continue;
                const double corr = 20.0 * std::log10(std::max(std::abs(hr[i]), 1e-300)) -
                                    20.0 * std::log10(std::max(std::abs(hk[i]), 1e-300));
                out[row][i] += corr;
            }
        }
    }
}

// The smoothing (fra.py, smooth_fractional_octave): at each point, the power |H|^2 averaged over the points within
// +-1/(2 N) octave (N = bands_per_octave), with Hann weights 0.5 (1 + cos(pi (u_j - u_i) / half)) in u = log2 f, so
// the window spans 1/N octave in all and falls to half its weight 1/(4 N) octave from the centre. Each point's weight
// also carries its share du of the log2-frequency axis (the trapezoid rule's weights: half the distance between its
// neighbours, the full distance at the ends), so that the average approximates an integral over log frequency and a
// stretch of densely spaced points, such as linear FFT bins at high frequencies, does not outweigh a sparse one. The
// window is the same width in octaves at every frequency, a constant-Q smoothing. Power, not dB, is averaged. The
// floors 1e-12 (a spacing) and 1e-30 (-300 dB) only avoid zero divisors and log10(0); design choices.
std::vector<double> fra_smooth_fractional_octave(const std::vector<double>& freqs, const std::vector<double>& mag_db,
                                                 double bands_per_octave) {
    std::vector<double> out = mag_db;
    if (!(bands_per_octave > 0.0) || freqs.size() < 2 || freqs.size() != mag_db.size()) return out;

    std::vector<size_t> idx;
    idx.reserve(freqs.size());
    for (size_t i = 0; i < freqs.size(); ++i) {
        if (std::isfinite(freqs[i]) && freqs[i] > 0.0 && std::isfinite(mag_db[i])) idx.push_back(i);
    }
    const size_t n = idx.size();
    if (n < 2) return out;

    std::vector<double> u(n), p(n), du(n);
    for (size_t i = 0; i < n; ++i) {
        u[i] = std::log2(freqs[idx[i]]);
        p[i] = std::pow(10.0, mag_db[idx[i]] / 10.0);
    }
    du[0] = std::max(u[1] - u[0], 1e-12);
    du[n - 1] = std::max(u[n - 1] - u[n - 2], 1e-12);
    for (size_t i = 1; i + 1 < n; ++i) du[i] = std::max(0.5 * (u[i + 1] - u[i - 1]), 1e-12);

    const double half = 0.5 / bands_per_octave;
    size_t lo = 0, hi = 0;
    for (size_t i = 0; i < n; ++i) {
        const double ui = u[i];
        while (lo < n && u[lo] < ui - half) ++lo;
        while (hi < n && u[hi] <= ui + half) ++hi;
        double num = 0.0, den = 0.0;
        for (size_t j = lo; j < hi; ++j) {
            const double w = 0.5 * (1.0 + std::cos(kPi * (u[j] - ui) / half)) * du[j];
            num += w * p[j];
            den += w;
        }
        const double sm = den > 0.0 ? num / den : p[i];
        out[idx[i]] = 10.0 * std::log10(std::max(sm, 1e-30));
    }
    return out;
}

// The impulse and step response of a measured frequency response by a direct inverse FFT: the response is
// interpolated onto the FFT's uniform grid (the magnitude in dB linearly against log10 f, the unwrapped phase linearly
// against f, since a delay's phase is linear in f), extended below the lowest point (held, or faded to 0 with a Hann
// half-window) and above the highest (faded to 0 by a Hann half-window, the phase continued with its last slope),
// and transformed with a Hermitian half spectrum, so that the impulse response is real. The sample at n of the
// inverse DFT, with fft_reald_inverse's 1/N (engine/src/fft.h), is h(n / fs) / fs for a continuous response h, which
// is why the impulse is reported times fs, in 1/s, and the step is its running sum. The half spectrum is padded with
// zeros to oversample times its length before the inverse transform (framework_plan.md, Section 180.2, Eq. 579), so
// that the samples come at oversample * fs, and the same holds with that rate. Samples at negative times come from the
// end of the circular result. The thresholds and limits of this function (150 deg, 2.05, 2.5, 48 kHz, the window
// clamps, the FFT lengths 2048 to 131072 before the padding, 1.25 f_hi plus 4 bins, n_long / 4 and n_long / 2, 4096
// output points per unit of oversample, oversample at most 8, 1e-12) are design choices, introduced with the FRA
// page's time-response panel and its Section 180; each is described where it is used.
FraTimeResult fra_time_from_response(const FraTimeRequest& rq) {
    FraTimeResult res;
    const size_t n_in = std::min({rq.freq_hz.size(), rq.mag_db.size(), rq.phase_deg.size()});
    struct Pt {
        double f, db, deg;
    };
    std::vector<Pt> pts;
    pts.reserve(n_in);
    for (size_t i = 0; i < n_in; ++i) {
        const double f = rq.freq_hz[i], db = rq.mag_db[i], deg = rq.phase_deg[i];
        if (std::isfinite(f) && f > 0.0 && std::isfinite(db) && std::isfinite(deg)) pts.push_back({f, db, deg});
    }
    if (pts.size() < 2) {
        res.error = "At least two valid frequency points with magnitude and phase are required.";
        return res;
    }
    std::sort(pts.begin(), pts.end(), [](const Pt& a, const Pt& b) { return a.f < b.f; });
    // Deduplicate identical frequencies.
    // Two frequencies within a relative 1e-12 (a few thousand units of rounding) count as one, the first kept; the
    // interpolation below needs strictly rising frequencies. A design choice.
    std::vector<Pt> uniq;
    uniq.reserve(pts.size());
    for (const auto& p : pts) {
        if (uniq.empty() || p.f > uniq.back().f * (1.0 + 1e-12)) uniq.push_back(p);
    }
    if (uniq.size() < 2) {
        res.error = "At least two distinct frequencies are required.";
        return res;
    }

    const size_t m = uniq.size();
    std::vector<double> fv(m), logf(m), dbv(m), phi(m);
    double max_step_deg = 0.0;
    for (size_t i = 0; i < m; ++i) {
        fv[i] = uniq[i].f;
        logf[i] = std::log10(fv[i]);
        dbv[i] = uniq[i].db;
        if (i == 0) {
            phi[i] = uniq[i].deg;
        } else {
            double d = std::fmod(uniq[i].deg - phi[i - 1] + 180.0, 360.0);
            if (d <= 0.0) d += 360.0;
            d -= 180.0;
            max_step_deg = std::max(max_step_deg, std::fabs(d));
            phi[i] = phi[i - 1] + d;
        }
    }
    for (size_t i = 0; i < m; ++i) phi[i] *= (kPi / 180.0);
    // The phase is unwrapped by taking each step between neighbouring points into (-180, 180]; a step near 180 deg is
    // ambiguous, so steps above 150 deg (a design choice, some margin below the 180 deg limit) raise a warning.
    if (max_step_deg > 150.0) {
        res.warning = "Large phase steps (>150 deg) between adjacent points: unwrapping or time-domain aliasing may affect the result.";
    }

    const double f_lo = fv.front();
    const double f_hi = fv.back();
    // The requested rate is kept when its Nyquist frequency lies above the highest point with 2.5 % to spare
    // (fs > 2.05 f_hi); otherwise fs = max(48 kHz, 2.5 f_hi), which leaves room above f_hi for the high-frequency
    // taper. The pre and post windows are clamped to 0..500 ms and 0.1..2000 ms. All design choices.
    double fs = (std::isfinite(rq.sample_rate) && rq.sample_rate > 2.05 * f_hi)
                    ? rq.sample_rate
                    : std::max(48000.0, 2.5 * f_hi);
    const double pre_ms = std::clamp(std::isfinite(rq.pre_ms) ? rq.pre_ms : 5.0, 0.0, 500.0);
    const double post_ms = std::clamp(std::isfinite(rq.post_ms) ? rq.post_ms : 50.0, 0.1, 2000.0);

    // Choose power-of-two FFT length covering at least 2x the requested window (and fine enough for f_lo).
    // need_s is the longer of twice the window ((pre + post) ms times 2 / 1000 s, so the circular result does not fold
    // the response's tail onto its start within the window) and 2 / f_lo (two periods of the lowest frequency, at most
    // 1 s), so that the grid df = fs / n_fft resolves the lowest point. n_fft runs from 2048 up to at most 131072
    // (2^17, 2.7 s at 48 kHz); design choices.
    const double need_s = std::max((pre_ms + post_ms) * 0.002, std::min(1.0, 2.0 / std::max(f_lo, 1.0)));
    uint32_t n_fft = 2048;
    while (n_fft < 131072 && static_cast<double>(n_fft) / fs < need_s) n_fft <<= 1;
    const size_t n_half = n_fft / 2 + 1;
    const double df = fs / static_cast<double>(n_fft);

    // DC phase for DC-hold: nearest multiple of pi to phi[0] so real H(0) keeps the low-frequency polarity.
    // The DC and Nyquist bins of a real signal's spectrum are real, so their phase must be 0 or pi. The high-frequency
    // taper ends at hf_stop = max(1.25 f_hi, f_hi + 4 df), capped at fs / 2: a quarter above the band, or 4 bins when
    // that is narrower, a design choice; beyond it the spectrum is 0. slope_hi continues the phase with the slope of
    // its last segment, which keeps a delay's linear phase going through the taper.
    const double phi_dc = std::round(phi[0] / kPi) * kPi;
    const double hf_stop = std::min(0.5 * fs, std::max(f_hi * 1.25, f_hi + 4.0 * df));
    const double slope_hi = (fv[m - 1] > fv[m - 2]) ? (phi[m - 1] - phi[m - 2]) / (fv[m - 1] - fv[m - 2]) : 0.0;

    std::vector<double> spec(2 * n_half, 0.0);
    size_t seg = 0;
    for (size_t k = 0; k < n_half; ++k) {
        const double fk = df * static_cast<double>(k);
        double mag = 0.0, ph = 0.0;
        // Below f_lo: with dc_hold the lowest point's gain is held down to DC and the phase eased linearly from the
        // real DC phase phi_dc to phi[0]; without it the gain fades to 0 at DC with a Hann half-window
        // w = 0.5 (1 - cos(pi f / f_lo)), an AC-coupled response with no step offset.
        if (fk <= 0.0) {
            mag = rq.dc_hold ? std::pow(10.0, dbv[0] / 20.0) : 0.0;
            ph = phi_dc;
        } else if (fk < f_lo) {
            const double u = fk / f_lo;
            if (rq.dc_hold) {
                mag = std::pow(10.0, dbv[0] / 20.0);
                ph = phi_dc + u * (phi[0] - phi_dc);
            } else {
                const double w = 0.5 * (1.0 - std::cos(kPi * u));
                mag = w * std::pow(10.0, dbv[0] / 20.0);
                ph = phi[0];
            }
        } else if (fk <= f_hi) {
            while (seg + 2 < m && fv[seg + 1] < fk) ++seg;
            const double lf = std::log10(fk);
            const double u_log = (logf[seg + 1] > logf[seg]) ? (lf - logf[seg]) / (logf[seg + 1] - logf[seg]) : 0.0;
            const double u_lin = (fv[seg + 1] > fv[seg]) ? (fk - fv[seg]) / (fv[seg + 1] - fv[seg]) : 0.0;
            const double db = dbv[seg] + u_log * (dbv[seg + 1] - dbv[seg]);
            mag = std::pow(10.0, db / 20.0);
            ph = phi[seg] + u_lin * (phi[seg + 1] - phi[seg]);
        } else if (fk < hf_stop) {
            const double u = (fk - f_hi) / (hf_stop - f_hi);
            const double w = 0.5 * (1.0 + std::cos(kPi * u));
            mag = w * std::pow(10.0, dbv[m - 1] / 20.0);
            ph = phi[m - 1] + slope_hi * (fk - f_hi);
        } else {
            mag = 0.0;
            ph = 0.0;
        }
        if (k == 0 || k == n_half - 1) {
            spec[2 * k] = mag * std::cos(ph);
            spec[2 * k + 1] = 0.0;
        } else {
            spec[2 * k] = mag * std::cos(ph);
            spec[2 * k + 1] = mag * std::sin(ph);
        }
    }

    // Four times as finely, as the user asked (framework_plan.md, Section 180.2, Eq. 579): the half spectrum above, on
    // the grid df = fs / n_fft up to fs / 2, padded with zeros to over * n_fft points, so that the inverse transform
    // gives the same band-limited response at over * fs: every over-th sample equals the n_fft-point transform's, and
    // the samples between are the same trigonometric sum (J. O. Smith III, "Mathematics of the Discrete Fourier
    // Transform (DFT)", 2nd ed., W3K Publishing, 2007, section "Periodic Interpolation (Spectral Zero Padding)",
    // https://ccrma.stanford.edu/~jos/mdft/Periodic_Interpolation_Spectral_Zero.html). The bin at fs / 2, the Nyquist
    // bin of the n_fft-point transform and an ordinary bin of the longer one, is halved so that it counts once in
    // every over-th sample, as the shorter transform counts it (it is 0 here: the taper ends at hf_stop <= fs / 2).
    // The factor is the request's oversample, 4 by default (the user's choice), at most 8, a design choice that keeps
    // the transform at most 2^20 points; 1 gives one sample per sample period.
    const uint32_t over = std::clamp<uint32_t>(rq.oversample, 1u, 8u);
    const uint32_t n_long = n_fft * over;
    const double fs_t = fs * static_cast<double>(over);  // the rate of the samples returned
    std::vector<double> spec_long(2 * (static_cast<size_t>(n_long) / 2 + 1), 0.0);
    std::copy(spec.begin(), spec.end(), spec_long.begin());
    if (over > 1) {
        spec_long[2 * (n_half - 1)] *= 0.5;
        spec_long[2 * (n_half - 1) + 1] *= 0.5;
    }

    FftRealD* plan = fft_reald_create(n_long);
    if (!plan) {
        res.error = "Could not allocate FFT plan.";
        return res;
    }
    std::vector<double> h(n_long, 0.0);
    const int rc = fft_reald_inverse(plan, spec_long.data(), h.data());
    fft_reald_destroy(plan);
    if (rc != 0) {
        res.error = "Inverse FFT failed.";
        return res;
    }

    // The window shown: at most a quarter of the circular result before t = 0 and half after it, so the two never
    // overlap (n_long / 4 + n_long / 2 < n_long); design choices. Counted in the padded transform's samples, at fs_t.
    const int64_t max_pre = static_cast<int64_t>(n_long / 4);
    const int64_t max_post = static_cast<int64_t>(n_long / 2);
    const int64_t n_pre = std::min<int64_t>(max_pre, static_cast<int64_t>(std::llround(pre_ms * fs_t / 1000.0)));
    const int64_t n_post =
        std::min<int64_t>(max_post, std::max<int64_t>(1, static_cast<int64_t>(std::llround(post_ms * fs_t / 1000.0))));
    const int64_t total = n_pre + n_post + 1;

    std::vector<double> h_win(static_cast<size_t>(total));
    std::vector<double> s_win(static_cast<size_t>(total));
    double running = 0.0;
    double peak_abs = -1.0;
    int64_t peak_idx = 0;
    for (int64_t i = 0; i < total; ++i) {
        const int64_t m_idx = i - n_pre;
        const size_t src = static_cast<size_t>(m_idx < 0 ? static_cast<int64_t>(n_long) + m_idx : m_idx);
        const double hi = h[src];
        running += hi;
        h_win[static_cast<size_t>(i)] = hi * fs_t;  // continuous-time density (1/s)
        s_win[static_cast<size_t>(i)] = running;
        if (std::fabs(h_win[static_cast<size_t>(i)]) > peak_abs) {
            peak_abs = std::fabs(h_win[static_cast<size_t>(i)]);
            peak_idx = i;
        }
    }

    // Decimate stride if the requested window has more than cap samples so JSON payloads stay light. The cap is 4096
    // per unit of oversample, so that the padding keeps a window's stride and sends that many times the points
    // (Section 180.2; 4096 a design choice; every stride-th sample is kept, with no low-pass first, which suits a curve
    // to be drawn, not a signal to be processed).
    const int64_t cap = int64_t{4096} * over;
    const size_t stride = total > cap ? static_cast<size_t>((total + cap - 1) / cap) : 1;
    const size_t n_out = (static_cast<size_t>(total) + stride - 1) / stride;
    res.impulse.resize(n_out);
    res.step.resize(n_out);
    for (size_t i = 0; i < n_out; ++i) {
        const size_t idx = std::min(i * stride, static_cast<size_t>(total - 1));
        res.impulse[i] = h_win[idx];
        res.step[i] = s_win[idx];
    }

    res.ok = true;
    res.sample_rate = fs_t;
    res.n_fft = n_long;
    res.oversample = over;
    res.t0_ms = -static_cast<double>(n_pre) * 1000.0 / fs_t;
    res.dt_ms = static_cast<double>(stride) * 1000.0 / fs_t;
    res.steady_state = spec[0];
    res.peak_impulse = h_win[static_cast<size_t>(peak_idx)];
    res.peak_time_ms = static_cast<double>(peak_idx - n_pre) * 1000.0 / fs_t;

    // Step metrics (rise time 10%-90% and overshoot %) when steady_state is non-zero.
    // As pz_step_metrics in pz_fit.cpp, after K. J. Astrom and R. M. Murray, Feedback Systems, 2nd ed., v3.1.5 (2020),
    // Section 6.3, p. 6-21 and Figure 6.9
    // (https://www.cds.caltech.edu/~murray/books/AM08/pdf/fbs-linsys_24Jul2020.pdf):
    // the rise time from 10 % to 90 % of the final value, the overshoot in percent of it. The final value is the DC
    // bin, spec[0] = H(0). A final value below 1e-12 gives no metrics; a design choice.
    if (std::fabs(res.steady_state) > 1e-12) {
        const double sgn = res.steady_state > 0.0 ? 1.0 : -1.0;
        const double target = std::fabs(res.steady_state);
        double peak_s = 0.0;
        double t10 = kNaN, t90 = kNaN;
        for (int64_t i = 0; i < total; ++i) {
            const double ti = static_cast<double>(i - n_pre) * 1000.0 / fs_t;
            const double v = sgn * s_win[static_cast<size_t>(i)];
            if (v > peak_s) peak_s = v;
            if (i > 0) {
                const double v0 = sgn * s_win[static_cast<size_t>(i - 1)];
                const double t0 = static_cast<double>(i - 1 - n_pre) * 1000.0 / fs_t;
                if (!std::isfinite(t10) && v0 < 0.1 * target && v >= 0.1 * target && v > v0)
                    t10 = t0 + (ti - t0) * (0.1 * target - v0) / (v - v0);
                if (std::isfinite(t10) && !std::isfinite(t90) && v0 < 0.9 * target && v >= 0.9 * target && v > v0)
                    t90 = t0 + (ti - t0) * (0.9 * target - v0) / (v - v0);
            }
        }
        if (std::isfinite(t10) && std::isfinite(t90) && t90 >= t10) res.step_rise_ms = t90 - t10;
        if (peak_s > 0.0) res.step_overshoot_pct = std::max(0.0, (peak_s / target - 1.0) * 100.0);
    }
    return res;
}

// The Time response of the newest impulse as measured (framework_plan.md, Section 180.3, way (a), the user's choice;
// the FRA page's Impulse response panel still draws the samples as measured). The window is the one the page cut from
// the impulse's own samples before (timeDirectFromImpulse, frontend/web/fra.js): round(pre fs) samples before the
// origin (the peak, or t = 0) to round(post fs) after it. It is made oversample times as fine by the padding of Eq. 579
// applied to a stretch around it: the window with a margin of the window's own length, but at least 1024 samples, on
// either side, rounded up to a power of two of at least 2048 and centred on the window, the frames outside the record
// taken as 0, as the page took them. The stretch is periodic in the transform, so its ends meet; their values ring into
// the window with an envelope falling as 1/(pi d) at d samples from an end (the sinc's), which the margins keep at least
// a window's length away. The forward transform has no 1/N and the inverse a 1/(over N), so the inverse's samples are
// the measured ones divided by over at every over-th sample: times fs_t = over * fs they are the impulse in 1/s, as fs
// times a measured sample was, and their running sum is the step, as the measured samples' was. Impulse and step are
// scaled by ratio, the units' scale the page applied, and steady_state is the last step value sent, as the page gave it.
// Design choices: the stretch is at most 2^18 samples (5.5 s at 48 kHz), its margins shrinking to fit a longer window,
// and a window that leaves less than 1024 samples of margin is returned as measured (oversample 1); the pre and post
// clamps, oversample's bound and the cap on the points sent are fra_time_from_response's.
FraTimeResult fra_time_from_impulse(const FraImpulse& imp, const FraTimeMeasuredRequest& rq) {
    FraTimeResult res;
    const double fs = static_cast<double>(imp.sample_rate);
    const int64_t n_rec = static_cast<int64_t>(imp.samples.size());
    if (!(fs > 0.0) || n_rec == 0) {
        res.error = "The impulse response is not available.";
        return res;
    }
    const double pre_ms = std::clamp(std::isfinite(rq.pre_ms) ? rq.pre_ms : 5.0, 0.0, 500.0);
    const double post_ms = std::clamp(std::isfinite(rq.post_ms) ? rq.post_ms : 50.0, 0.1, 2000.0);
    const double ratio = std::isfinite(rq.ratio) ? rq.ratio : 1.0;
    const int64_t origin = rq.at_peak ? imp.peak_frame : 0;
    const int64_t n_pre = std::max<int64_t>(0, static_cast<int64_t>(std::llround(pre_ms * fs / 1000.0)));
    const int64_t n_post = std::max<int64_t>(1, static_cast<int64_t>(std::llround(post_ms * fs / 1000.0)));
    const int64_t first = origin - n_pre;  // the window's first frame (t = 0 at frame 0)
    const int64_t win = n_pre + n_post + 1;
    auto sample = [&](int64_t frame) {  // a measured sample, 0 outside the record
        const int64_t idx = frame - imp.first_frame;
        return idx >= 0 && idx < n_rec ? static_cast<double>(imp.samples[static_cast<size_t>(idx)]) : 0.0;
    };
    const int64_t kStretchMax = int64_t{1} << 18, kMarginMin = 1024;
    const int64_t margin = std::min(std::max(win, kMarginMin), std::max<int64_t>(0, (kStretchMax - win) / 2));
    uint32_t over = std::clamp<uint32_t>(rq.oversample, 1u, 8u);
    if (margin < kMarginMin) over = 1;  // no room for a margin: the window's samples as measured

    // d[m], the window's samples at fs_t: d[over * i] is the i-th measured sample divided by over, so that d * fs_t is
    // the impulse in 1/s and the running sum of d the step, at any over
    const double fs_t = fs * static_cast<double>(over);
    const int64_t total = static_cast<int64_t>(over) * (win - 1) + 1;
    std::vector<double> d(static_cast<size_t>(total), 0.0);
    uint32_t n_used = 0;
    if (over == 1) {
        for (int64_t i = 0; i < win; ++i) d[static_cast<size_t>(i)] = sample(first + i);
    } else {
        int64_t n_s = 2048;
        while (n_s < win + 2 * margin) n_s <<= 1;
        const int64_t s0 = first - (n_s - win) / 2;  // the stretch's first frame, the window in its middle
        const int64_t n_long = n_s * static_cast<int64_t>(over);
        std::vector<double> x(static_cast<size_t>(n_s)), work(static_cast<size_t>(n_s));
        for (int64_t i = 0; i < n_s; ++i) x[static_cast<size_t>(i)] = sample(s0 + i);
        // the forward transform's half spectrum fills the first n_s / 2 + 1 bins, the rest stay 0 (Eq. 579); the bin
        // at half the rate, real for a real stretch, is halved so that it counts once in every over-th sample
        std::vector<double> spec(2 * (static_cast<size_t>(n_long) / 2 + 1), 0.0);
        const size_t n_half = static_cast<size_t>(n_s) / 2 + 1;
        FftRealD* fwd = fft_reald_create(static_cast<uint32_t>(n_s));
        FftRealD* inv = fwd ? fft_reald_create(static_cast<uint32_t>(n_long)) : nullptr;
        if (!fwd || !inv) {
            if (fwd) fft_reald_destroy(fwd);
            res.error = "Could not allocate FFT plan.";
            return res;
        }
        int rc = fft_reald_forward(fwd, x.data(), spec.data(), work.data());
        spec[2 * (n_half - 1)] *= 0.5;
        spec[2 * (n_half - 1) + 1] *= 0.5;
        std::vector<double> y(static_cast<size_t>(n_long), 0.0);
        if (rc == 0) rc = fft_reald_inverse(inv, spec.data(), y.data());
        fft_reald_destroy(fwd);
        fft_reald_destroy(inv);
        if (rc != 0) {
            res.error = "Inverse FFT failed.";
            return res;
        }
        const int64_t off = static_cast<int64_t>(over) * (first - s0);
        for (int64_t m = 0; m < total; ++m) d[static_cast<size_t>(m)] = y[static_cast<size_t>(off + m)];
        n_used = static_cast<uint32_t>(n_long);
    }

    // every stride-th sample sent past the cap, as in fra_time_from_response
    const int64_t cap = int64_t{4096} * over;
    const size_t stride = total > cap ? static_cast<size_t>((total + cap - 1) / cap) : 1;
    const size_t n_out = (static_cast<size_t>(total) + stride - 1) / stride;
    res.impulse.resize(n_out);
    res.step.resize(n_out);
    double running = 0.0;
    size_t next = 0;
    for (int64_t m = 0; m < total; ++m) {
        running += d[static_cast<size_t>(m)] * ratio;
        if (static_cast<size_t>(m) % stride == 0 && next < n_out) {
            res.impulse[next] = d[static_cast<size_t>(m)] * fs_t * ratio;
            res.step[next] = running;
            ++next;
        }
    }
    res.ok = true;
    res.sample_rate = fs_t;
    res.n_fft = n_used;
    res.oversample = over;
    res.t0_ms = -static_cast<double>(n_pre) * 1000.0 / fs;
    res.dt_ms = static_cast<double>(stride) * 1000.0 / fs_t;
    res.steady_state = n_out > 0 ? res.step[n_out - 1] : 0.0;
    res.peak_impulse = kNaN;  // the page showed no peak for the measured curve, and is shown none
    res.peak_time_ms = kNaN;
    return res;
}

namespace {

// ln(coth(x/2)) = ln((1 + e^-x) / (1 - e^-x)), accurate across (0, +inf) without overflow or cancellation.
double bode_ln_coth_half(double x) {
    if (!(x > 0.0)) return 0.0;
    const double emx = std::exp(-x);
    if (x < 1.0) return std::log1p(emx) - std::log(-std::expm1(-x));
    return std::log1p(emx) - std::log1p(-emx);
}

// Bode's continuous-time gain-phase integral for a causal, stable, minimum-phase transfer function H(jw):
//
//   phi_min(w0) = (1/pi) * int_{-inf}^{+inf} (dA/du) * ln(coth(|u - u0| / 2)) du,
//
// where u = ln(w) = ln(2*pi*f) is log-frequency in Nepers and A(u) = ln|H(e^u)| is log-magnitude in Nepers
// (1 Neper = 20 / ln(10) ~= 8.686 dB, so dA/du = (dB/decade) / 20).
//
// Where ln(coth(|u - u0| / 2)) comes from (4-step derivation):
// 1. Because H(s) is analytic and zero-free in the open right half-plane Re(s) > 0, ln H(s) is analytic there.
//    Applying Cauchy's integral formula along the imaginary axis (traversed downward from +j*inf to -j*inf) gives the
//    Hilbert / Kramers-Kronig relation between A(w) = ln|H(jw)| (even) and phi_min(w) = arg H(jw) (odd):
//      phi_min(w0) = (1/pi) * P.V. int_{-inf}^{+inf} A(w) / (w - w0) dw
//                  = (2*w0/pi) * P.V. int_0^{+inf} A(w) / (w^2 - w0^2) dw.
// 2. Substitute normalized log-frequency v = ln(w / w0) = u - u0 (so w = w0*e^v, dw = w0*e^v dv):
//      2*w0*dw / (w^2 - w0^2) = 2*e^v / (e^{2v} - 1) dv = dv / sinh(v),
//    yielding phi_min(w0) = (1/pi) * P.V. int_{-inf}^{+inf} A(u0 + v) / sinh(v) dv.
// 3. Note that for all v != 0,
//      d/dv [ -ln(coth(|v| / 2)) ] = +1 / sinh(v)
//    (since ln(coth(v/2)) = ln((e^v + 1)/(e^v - 1)) has derivative -2*e^v/(e^{2v} - 1) = -1/sinh(v) for v > 0, and
//    the chain-rule sign flips with sinh(-v) = -sinh(v) for v < 0).
// 4. Integrating step 2 by parts over (-inf, -eps) U (+eps, +inf): the boundary terms
//    [-A(u0 + v) * ln(coth(|v|/2))] vanish at |v| -> inf (exponential kernel decay ~2*e^{-|v|} beats linear A(v))
//    and cancel across v = +/-eps as eps -> 0+ ([A(u0+eps) - A(u0-eps)] * ln(2/eps) = O(eps*ln(eps)) -> 0), leaving:
//      phi_min(u0) = (1/pi) * int_{-inf}^{+inf} (dA/du) * ln(coth(|u - u0| / 2)) du.
//
// Physical meaning:
// - The phase of a minimum-phase system at any frequency w0 is uniquely determined by the log-frequency slope dA/du
//   of its magnitude response across all frequencies, weighted by the symmetric, strictly positive kernel
//   K(x) = (1/pi) * ln(coth(|x|/2)).
// - K(x) peaks logarithmically at x = 0 (local slope dominates) and decays exponentially as (2/pi)*e^{-|x|} away
//   from w0, with total area int_{-inf}^{+inf} K(x) dx = pi/2. Thus a constant slope dA/du = alpha (20*alpha dB/dec)
//   yields phi_min = alpha * pi/2 (e.g., -20 dB/dec -> -90 deg, +20 dB/dec -> +90 deg).
// - Computing this integral on a uniform u = ln(f) grid (rather than a discrete-time real cepstrum at native sample
//   rate fs) avoids Nyquist-frequency phase warping and resolves multi-decade responses (e.g. 10 Hz..20 kHz) evenly.
//
// Numerical discretisation:
// - A(u) is interpolated piecewise-linearly onto a uniform u-grid with spacing du, giving a piecewise-constant slope
//   s[k] = (A[k+1] - A[k]) / du on each cell [u_k, u_{k+1}]. Integrating the exact kernel over each cell yields
//   phi_min(u_j) = sum_k s[k] * K_cell(k - j), evaluated via zero-padded FFT linear convolution.
// References:
// - Modern open-access derivation of this exact ln(coth(|u|/2)) integral (via integration by parts of the Hilbert /
//   Kramers-Kronig relation using int d(nu)/sinh(nu) = -ln(coth(|nu|/2))):
//     J. Bechhoefer, "Kramers-Kronig, Bode, and the meaning of zero", Am. J. Phys. 79(10), 1053-1059 (2011),
//     doi:10.1119/1.3614039, https://arxiv.org/abs/1107.0071 (from Eq. (4) by parts to Bode's relation, Eq. (9), p. 2
//     of the arXiv version)
// - Original derivation: H. W. Bode, Network Analysis and Feedback Amplifier Design (Van Nostrand, 1945), Ch. XIV
//   ("Relations Between Real and Imaginary Components of Network Functions"), §14.5 ("Alternative Formula for the
//   Relation between Loss and Phase"), Eq. (14-11), p. 313: B_c = (1/pi) int (dA/du) log coth(|u|/2) du. (Eq. (14-14),
//   p. 316, is the phase of a single step in attenuation; §14.7 treats an arithmetic frequency scale.)
// - Free online textbook (exact integral): K. J. Astrom & R. M. Murray, Feedback Systems: An Introduction for
//   Scientists and Engineers (2nd ed., v3.1.5, 2020), Ch. 10, Section 10.4 ("Bode's Relations and Minimum Phase
//   Systems"), p. 10-19 (PDF p. 20), Eqs. (10.9)-(10.10),
//   https://www.cds.caltech.edu/~murray/books/AM08/pdf/fbs-loopanal_24Jul2020.pdf
//   (Written there as (pi/2) * int_0^inf f(w) * (d log|G|/d log w) dw/w with f(w) = (2/pi^2)*ln|(w + w0)/(w - w0)|;
//    substituting v = ln(w/w0) gives (pi/2)*(2/pi^2) = 1/pi, dw/w = dv, and ln|(e^v + 1)/(e^v - 1)| = ln(coth(|v|/2)).)
// - Acoustic measurement usage (minimum phase, excess phase, excess group delay): Room EQ Wizard (REW) Help,
//   https://www.roomeqwizard.com/help/help_en-GB/html/minimumphase.html
// - Related discrete-time cepstral/Hilbert implementations in MATLAB & Python:
//     MATLAB Robust Control Toolbox `genphase` (https://www.mathworks.com/help/robust/ref/frd.genphase.html),
//     SciPy `scipy.signal.minimum_phase` (https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.minimum_phase.html),
//     pyfar `pyfar.dsp.minimum_phase` (https://github.com/pyfar/pyfar/blob/main/pyfar/dsp/dsp.py).
//
// Cell-averaged kernel weight K_cell(m) = (1/pi) * int_{m*du}^{(m+1)*du} ln(coth(x/2)) dx for m >= 0
// (by symmetry, K_cell(-1 - m) = K_cell(m)).
double bode_cell_weight(int m, double du) {
    if (m == 0) {
        // Near x = 0, coth(x/2) = (2/x)*(1 + x^2/12 - x^4/720 + ...), so
        //   ln(coth(x/2)) = ln(2/x) + x^2/12 - 7*x^4/1440 + O(x^6).
        // Integrating term-by-term over [0, du] gives:
        //   int_0^{du} ln(coth(x/2)) dx = du * (ln(2/du) + 1 + du^2/36 - 7*du^4/7200 + O(du^6)).
        const double du2 = du * du;
        return (du / kPi) * (std::log(2.0 / du) + 1.0 + du2 / 36.0 - (7.0 / 7200.0) * du2 * du2);
    }
    // 4-point Gauss-Legendre quadrature on [-1, 1] (exact for polynomials up to degree 7), computed directly from the
    // closed-form roots of the Legendre polynomial P_4(x) = (35 x^4 - 30 x^2 + 3) / 8 = 0:
    //   x_i = +/- sqrt((15 +/- 2*sqrt(30)) / 35),
    //   w_i = 2 / ((1 - x_i^2) * [P_4'(x_i)]^2) = (18 -/+ sqrt(30)) / 36.
    // References:
    // - M. Abramowitz & I. A. Stegun (eds.), Handbook of Mathematical Functions (NBS AMS 55, 1964), formula 25.4.29
    //   (p. 887, which gives these weights) and Table 25.4 (from p. 916).
    // - Online: NIST Digital Library of Mathematical Functions (DLMF), §3.5(v) "Gauss Quadrature", Eq. 3.5.21,
    //   https://dlmf.nist.gov/3.5#v ; SciPy `scipy.special.roots_legendre`,
    //   https://docs.scipy.org/doc/scipy/reference/generated/scipy.special.roots_legendre.html
    struct Gl4 {
        double nodes[4];
        double weights[4];
        Gl4() {
            const double r30 = std::sqrt(30.0);
            const double x_inner = std::sqrt((15.0 - 2.0 * r30) / 35.0);
            const double x_outer = std::sqrt((15.0 + 2.0 * r30) / 35.0);
            const double w_inner = (18.0 + r30) / 36.0;
            const double w_outer = (18.0 - r30) / 36.0;
            nodes[0] = -x_outer;
            nodes[1] = -x_inner;
            nodes[2] = x_inner;
            nodes[3] = x_outer;
            weights[0] = w_outer;
            weights[1] = w_inner;
            weights[2] = w_inner;
            weights[3] = w_outer;
        }
    };
    static const Gl4 gl4;
    const double mid = (static_cast<double>(m) + 0.5) * du;
    const double half = 0.5 * du;
    double sum = 0.0;
    for (int q = 0; q < 4; ++q) {
        sum += gl4.weights[q] * bode_ln_coth_half(mid + half * gl4.nodes[q]);
    }
    return (half / kPi) * sum;
}

// Ordinary least-squares log-magnitude slope da/du (Nepers per Neper) near the low or high band edge.
// The slope continues the log-magnitude beyond the measured band (fra_min_phase), since Bode's integral needs it over
// all frequencies. It is fitted to the points within the edge's last 0.35 octave (0.35 ln 2 in Nepers of frequency)
// or a quarter of the band if that is narrower, at most 12 points and at least 2, and clamped to +-6 Np/Np, that is
// +-120 dB per decade, the slope of six poles or zeros, so that a noisy edge cannot extrapolate wildly. In these
// units a slope of 1 is 20 dB per decade (u = ln f, A = ln|H|). The window, the point counts and the clamp are design
// choices; den <= 1e-18 (points at one frequency) gives slope 0.
double estimate_edge_slope(const std::vector<double>& u, const std::vector<double>& a, bool low_edge) {
    const size_t n = u.size();
    if (n < 2) return 0.0;
    const double span = u.back() - u.front();
    const double win = std::min(0.25 * span, 0.35 * std::log(2.0));
    std::vector<size_t> idx;
    if (low_edge) {
        for (size_t i = 0; i < n && idx.size() < 12; ++i) {
            if (u[i] - u.front() <= win || idx.size() < 2) idx.push_back(i);
            else break;
        }
    } else {
        for (size_t i = n; i-- > 0 && idx.size() < 12;) {
            if (u.back() - u[i] <= win || idx.size() < 2) idx.push_back(i);
            else break;
        }
    }
    if (idx.size() < 2) return 0.0;
    double um = 0.0, am = 0.0;
    for (size_t i : idx) {
        um += u[i];
        am += a[i];
    }
    um /= static_cast<double>(idx.size());
    am /= static_cast<double>(idx.size());
    double num = 0.0, den = 0.0;
    for (size_t i : idx) {
        const double du = u[i] - um;
        num += du * (a[i] - am);
        den += du * du;
    }
    if (!(den > 1e-18)) return 0.0;
    return std::clamp(num / den, -6.0, 6.0);
}

// Group delay tau_g = -(1/360) * d(phase_deg)/df in seconds using central secants (matching fra_math.js).
// tau_g = -d(phi)/d(omega) with phi in radians and omega = 2 pi f; with the phase in degrees, phi = phase_deg pi / 180,
// so tau_g = -(pi / 180) d(phase_deg) / (2 pi df) = -d(phase_deg) / (360 df). The secant spans the two neighbours where
// both are valid, else one neighbour and the point itself.
std::vector<double> compute_group_delay(const std::vector<double>& freqs, const std::vector<double>& phase_deg) {
    const size_t n = std::min(freqs.size(), phase_deg.size());
    std::vector<double> out(n, kNaN);
    auto ok = [&](size_t i) {
        return i < n && std::isfinite(freqs[i]) && freqs[i] > 0.0 && std::isfinite(phase_deg[i]);
    };
    for (size_t i = 0; i < n; ++i) {
        if (!ok(i)) continue;
        const size_t a = (i > 0 && ok(i - 1)) ? i - 1 : i;
        const size_t b = (i + 1 < n && ok(i + 1)) ? i + 1 : i;
        if (a == b) continue;
        const double df = freqs[b] - freqs[a];
        if (df != 0.0) out[i] = -(phase_deg[b] - phase_deg[a]) / (360.0 * df);
    }
    return out;
}

}  // namespace

FraMinPhaseResult fra_min_phase(const FraMinPhaseRequest& rq) {
    FraMinPhaseResult res;
    const size_t n_in = std::min(rq.freq_hz.size(), rq.mag_db.size());
    struct Pt {
        size_t orig;
        double f;
        double db;
    };
    std::vector<Pt> pts;
    pts.reserve(n_in);
    for (size_t i = 0; i < n_in; ++i) {
        const double f = rq.freq_hz[i], db = rq.mag_db[i];
        if (std::isfinite(f) && f > 0.0 && std::isfinite(db)) pts.push_back({i, f, db});
    }
    if (pts.size() < 2) {
        res.error = "At least two valid frequency points with magnitude are required.";
        return res;
    }
    std::sort(pts.begin(), pts.end(), [](const Pt& a, const Pt& b) { return a.f < b.f; });

    // Deduplicate identical frequencies for the log-frequency grid.
    std::vector<double> u_pts, a_pts;
    u_pts.reserve(pts.size());
    a_pts.reserve(pts.size());
    // A in Nepers: ln|H| = (ln 10 / 20) * (|H| in dB), the inverse of 1 Np = 20 / ln 10 = 8.686 dB. Frequencies
    // within a relative 1e-12 of the previous one count as the same (a design choice), so that u strictly rises.
    const double db_to_nep = std::log(10.0) / 20.0;
    for (const auto& p : pts) {
        if (u_pts.empty() || p.f > std::exp(u_pts.back()) * (1.0 + 1e-12)) {
            u_pts.push_back(std::log(p.f));
            a_pts.push_back(p.db * db_to_nep);
        }
    }
    if (u_pts.size() < 2) {
        res.error = "At least two distinct frequencies are required.";
        return res;
    }

    const double u_lo = u_pts.front();
    const double u_hi = u_pts.back();
    const double s_lo = estimate_edge_slope(u_pts, a_pts, true);
    const double s_hi = estimate_edge_slope(u_pts, a_pts, false);

    // Uniform ln(f) grid padded by 12 Nepers (e^12 ~= 1.6e5x in frequency) on each side so the Bode kernel tail
    // contributes < 5e-4 deg inside [u_lo, u_hi].
    // The bound in detail: beyond the padded grid the slope is taken as 0, where the edge's continued slope s would
    // be; at a band edge the omitted part is (1/pi) s int_12^inf ln(coth(x/2)) dx = (1/pi) s 1.2288e-5
    // (= 2 e^-12 to 4 digits, the kernel tail 2 e^-x integrated), that is 3.9e-6 rad = 2.24e-4 deg per Np/Np of slope.
    // So the omitted part stays below 5e-4 deg for edge slopes up to 2.2 Np/Np (45 dB per decade); at the clamp of
    // estimate_edge_slope, 6 Np/Np (120 dB per decade), it reaches 1.3e-3 deg. Points inside the band lie farther
    // from the grid's ends and are affected less. kPad = 12 and kM = 8192 points are design choices; for a band of
    // 10 Hz to 20 kHz (7.6 Np) the spacing du = (7.6 + 24) / 8191 = 3.9e-3 Np, 0.39 % in frequency.
    // kL = 2 kM: the convolution below is circular over kL samples. The slope s[k] has kM - 1 entries and the kernel
    // h covers the lags -(kM - 2) to kM - 1; for the outputs j = 0 .. kM - 1 that are read, every lag j - k falls
    // in that range, and the positive lags (stored at 0 .. kM - 1) and the negative ones (stored at kL - m for
    // m = 1 .. kM - 2, from kM + 2 up) never share a slot, so the circular sum equals the linear one exactly there.
    constexpr uint32_t kM = 8192;
    constexpr uint32_t kL = 2 * kM;
    constexpr double kPad = 12.0;
    const double u_start = u_lo - kPad;
    const double u_end = u_hi + kPad;
    const double du = (u_end - u_start) / static_cast<double>(kM - 1);

    std::vector<double> a_grid(kM);
    size_t seg = 0;
    for (uint32_t j = 0; j < kM; ++j) {
        const double u = u_start + static_cast<double>(j) * du;
        if (u <= u_lo) {
            a_grid[j] = a_pts.front() + s_lo * (u - u_lo);
        } else if (u >= u_hi) {
            a_grid[j] = a_pts.back() + s_hi * (u - u_hi);
        } else {
            while (seg + 2 < u_pts.size() && u_pts[seg + 1] < u) ++seg;
            const double t = (u_pts[seg + 1] > u_pts[seg]) ? (u - u_pts[seg]) / (u_pts[seg + 1] - u_pts[seg]) : 0.0;
            a_grid[j] = a_pts[seg] + t * (a_pts[seg + 1] - a_pts[seg]);
        }
    }

    // Piecewise-constant slope s[k] on [u_k, u_{k+1}] and matching Bode cell kernel h[n] = K(-n).
    // phi(u_j) = sum_k s[k] K_cell(k - j), where the cell [u_k, u_{k+1}] seen from u_j covers x = u - u_j from
    // (k - j) du to (k - j + 1) du. For k - j = m >= 0 that is bode_cell_weight(m); for k - j = -n < 0 it is the
    // mirror cell, bode_cell_weight(n - 1), since ln coth(|x| / 2) is even. As a convolution phi[j] = sum_k s[k]
    // h[j - k], so h[n] = K_cell(-n): h[0] = K_cell(0), h[n] = K_cell(n - 1) for n >= 1 (h[1] = K_cell(0) too), and
    // h[-m] = K_cell(m), stored at kL - m.
    std::vector<double> s_buf(kL, 0.0);
    for (uint32_t k = 0; k + 1 < kM; ++k) s_buf[k] = (a_grid[k + 1] - a_grid[k]) / du;

    std::vector<double> h_buf(kL, 0.0);
    const double k0 = bode_cell_weight(0, du);
    h_buf[0] = k0;
    for (uint32_t n = 1; n < kM; ++n) {
        const double km = (n == 1) ? k0 : bode_cell_weight(static_cast<int>(n - 1), du);
        h_buf[n] = km;
    }
    for (uint32_t m = 1; m + 1 < kM; ++m) {
        h_buf[kL - m] = bode_cell_weight(static_cast<int>(m), du);
    }

    FftRealD* plan = fft_reald_create(kL);
    if (!plan) {
        res.error = "Could not allocate FFT plan.";
        return res;
    }
    const size_t n_half = kL / 2 + 1;
    std::vector<double> S(2 * n_half), H(2 * n_half), P(2 * n_half), work(kL), phi_rad(kL);
    const int rc1 = fft_reald_forward(plan, s_buf.data(), S.data(), work.data());
    const int rc2 = fft_reald_forward(plan, h_buf.data(), H.data(), work.data());
    int rc3 = -1;
    if (rc1 == 0 && rc2 == 0) {
        for (size_t k = 0; k < n_half; ++k) {
            const double sr = S[2 * k], si = S[2 * k + 1];
            const double hr = H[2 * k], hi = H[2 * k + 1];
            P[2 * k] = sr * hr - si * hi;
            P[2 * k + 1] = sr * hi + si * hr;
        }
        rc3 = fft_reald_inverse(plan, P.data(), phi_rad.data());
    }
    fft_reald_destroy(plan);
    if (rc1 != 0 || rc2 != 0 || rc3 != 0) {
        res.error = "FFT failed during minimum-phase transform.";
        return res;
    }

    // Interpolate minimum phase back onto the original frequency array.
    res.min_phase_deg.assign(rq.freq_hz.size(), kNaN);
    const double rad_to_deg = 180.0 / kPi;
    for (const auto& p : pts) {
        const double pos = (std::log(p.f) - u_start) / du;
        const double clamped = std::clamp(pos, 0.0, static_cast<double>(kM - 1));
        const uint32_t j0 = std::min<uint32_t>(static_cast<uint32_t>(clamped), kM - 2);
        const double frac = clamped - static_cast<double>(j0);
        const double ph = phi_rad[j0] + frac * (phi_rad[j0 + 1] - phi_rad[j0]);
        res.min_phase_deg[p.orig] = ph * rad_to_deg;
    }
    res.min_gd_s = compute_group_delay(rq.freq_hz, res.min_phase_deg);

    if (!rq.phase_deg.empty()) {
        const size_t n_ph = rq.freq_hz.size();
        res.excess_phase_deg.assign(n_ph, kNaN);
        double prev_raw = kNaN;
        double offset = 0.0;
        for (const auto& p : pts) {
            if (p.orig >= rq.phase_deg.size() || !std::isfinite(rq.phase_deg[p.orig])) {
                prev_raw = kNaN;
                offset = 0.0;
                continue;
            }
            double ph = rq.phase_deg[p.orig];
            // A wrapped measured phase is unwrapped along the ascending frequencies by whole turns wherever it jumps by
            // more than 180 deg between neighbours; a missing point restarts the count (offset 0), as a gap leaves
            // the number of turns across it unknown.
            if (!rq.phase_unwrapped) {
                if (std::isfinite(prev_raw)) {
                    const double jump = ph - prev_raw;
                    if (jump > 180.0) offset -= 360.0;
                    else if (jump < -180.0) offset += 360.0;
                }
                prev_raw = ph;
                ph += offset;
            }
            res.excess_phase_deg[p.orig] = ph - res.min_phase_deg[p.orig];
        }
        res.excess_gd_s = compute_group_delay(rq.freq_hz, res.excess_phase_deg);
    }

    res.ok = true;
    return res;
}
