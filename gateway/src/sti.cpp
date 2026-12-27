// The speech transmission index from an impulse response and the levels at the listener (sti.h; framework_plan.md,
// Section 106; interfaces.md, Section 13.6).
#include "sti.h"

#include <algorithm>
#include <cmath>
#include <complex>
#include <limits>

#include "room_acoustics.h"

// IEC 60268-16:2020 Annex A constants for the seven octave bands (125 Hz .. 8 kHz), taken from the open-access
// Architectural Institute of Japan Benchmark Problem A-21 ("Speech Transmission Index",
// https://news-sv.aij.or.jp/kankyo/s24/benchmark/a21/a21.html, which prints Tables A.1-A.4 of the 2020 edition) and
// cross-checked against MATLAB Audio Toolbox `speechTransmissionIndex` (framework_plan.md, Section 106; the IEC
// standard text itself was not read directly):
// - Table A.1 (male speech): octave weighting factors alpha_k and adjacent-band redundancy factors beta_k.
// - Table A.3: absolute speech reception threshold A_k (dB SPL) per octave band.
// - Table A.4 (male speech): octave levels (dB) relative to the overall A-weighted speech level.
const double kStiAlpha[kStiBands] = {0.085, 0.127, 0.230, 0.233, 0.309, 0.224, 0.173};
const double kStiBeta[kStiBands - 1] = {0.085, 0.078, 0.065, 0.011, 0.047, 0.095};
const double kStiThresholdDb[kStiBands] = {46.0, 27.0, 12.0, 6.5, 7.5, 8.0, 12.0};
const double kStiSpeechDb[kStiBands] = {-2.5, 0.5, 0.0, -6.0, -12.0, -18.0, -24.0};

namespace {

const double kPi = 3.14159265358979323846;
const double kNaN = std::numeric_limits<double>::quiet_NaN();
const char* kLabels[kStiBands] = {"125", "250", "500", "1k", "2k", "4k", "8k"};
const double kInrLow = 20.0;  // the impulse-to-noise ratio under which an octave's transfer is flagged (Section 106.6)
// Zeros placed before the start: the backward band-pass moves each sample's band energy ahead of it (Eq. 445), so the
// direct sound's band energy lands in them and is counted. 0.3 s, the user's choice, leaves under 1e-9 of the
// energy of every octave band-pass; the slowest, the 125 Hz octave's of order 8, after 278 ms (framework_plan.md,
// Section 109).
const double kZerosBeforeStartS = 0.3;

}  // namespace

StiMtf::StiMtf() {
    for (int k = 0; k < kStiBands; ++k) inr_db[k] = kNaN;
}

double sti_mod_hz(int n) { return std::pow(10.0, (n - 2) / 10.0); }

std::vector<Biquad> sti_octave_sos(double f1, double f2, double fs) {
    const double w1 = 2.0 * fs * std::tan(kPi * f1 / fs), w2 = 2.0 * fs * std::tan(kPi * f2 / fs);
    return zpk2sos(bilinear_zpk(lp2bp_zpk(buttap(8), std::sqrt(w1 * w2), w2 - w1), fs));
}

double sti_mtf_of(const double* e, size_t n, double fs, double f) {
    // exp(-j 2 pi f i/fs) by rotation, set exactly again every 4096 samples so that rounding does not build up
    const double w = -2.0 * kPi * f / fs;
    const std::complex<double> step(std::cos(w), std::sin(w));
    std::complex<double> acc(0.0, 0.0), z(1.0, 0.0);
    double total = 0.0;
    for (size_t i = 0; i < n; ++i) {
        if ((i & 4095) == 0) {
            const double a = w * static_cast<double>(i);
            z = std::complex<double>(std::cos(a), std::sin(a));
        }
        acc += e[i] * z;
        total += e[i];
        z *= step;
    }
    return total > 0.0 ? std::abs(acc) / total : 0.0;
}

// IEC 60268-16:2020 Table A.2 (via AIJ Benchmark A-21, Step 9; framework_plan.md, Section 106.1, Eq. 435): upward
// auditory masking slope L_{a,k} (dB) caused by the lower octave band's total speech+noise level L_{k-1} (dB SPL),
// giving masking intensity I_{am,k} = 10^(L_{a,k}/10) * I_{k-1}. Table A.2 as A-21 prints it: 0.5 L - 65 below 63 dB,
// 1.8 L - 146.9 from 63 to 67 dB, 0.5 L - 59.8 from 67 to 100 dB and -10 dB from 100 dB on, with no lower limit. The
// pieces meet at 63 dB (-33.5 dB) and 67 dB (-26.3 dB) and step by 0.2 dB at 100 dB (-9.8 to -10 dB).
double sti_masking_slope_db(double level_db) {
    if (level_db < 63.0) return 0.5 * level_db - 65.0;
    if (level_db < 67.0) return 1.8 * level_db - 146.9;
    if (level_db < 100.0) return 0.5 * level_db - 59.8;
    return -10.0;
}

void sti_factors(const StiLevels& lv, double c_noise[kStiBands], double c_aud[kStiBands]) {
    for (int k = 0; k < kStiBands; ++k) c_noise[k] = c_aud[k] = 1.0;
    if (!lv.has_speech) return;
    double is[kStiBands], in[kStiBands], ik[kStiBands];
    for (int k = 0; k < kStiBands; ++k) {
        is[k] = std::pow(10.0, lv.speech_db[k] / 10.0);
        in[k] = lv.has_noise ? std::pow(10.0, lv.noise_db[k] / 10.0) : 0.0;
        ik[k] = is[k] + in[k];
        if (lv.has_noise) c_noise[k] = is[k] / ik[k];  // Eq. 434: 1/(1 + 10^(-rho/10))
    }
    if (!lv.absolute) return;
    for (int k = 0; k < kStiBands; ++k) {  // Eq. 435: masking by the speech and noise of the octave below
        const double iam =
            k == 0 ? 0.0 : std::pow(10.0, sti_masking_slope_db(10.0 * std::log10(ik[k - 1])) / 10.0) * ik[k - 1];
        const double irt = std::pow(10.0, kStiThresholdDb[k] / 10.0);
        c_aud[k] = ik[k] / (ik[k] + iam + irt);
    }
}

double sti_index(const double mti[kStiBands]) {
    double s = 0.0;
    for (int k = 0; k < kStiBands; ++k) s += kStiAlpha[k] * mti[k];
    for (int k = 0; k + 1 < kStiBands; ++k) s -= kStiBeta[k] * std::sqrt(mti[k] * mti[k + 1]);
    return s;
}

StiResult sti_result(const StiMtf& mtf, const StiLevels& lv) {
    StiResult r;
    if (!mtf.ok) return r;
    sti_factors(lv, r.c_noise, r.c_aud);
    r.noise_applied = lv.has_speech && lv.has_noise;
    r.auditory_applied = lv.has_speech && lv.absolute;
    for (int k = 0; k < kStiBands; ++k) {
        double sum = 0.0;
        for (int n = 0; n < kStiMods; ++n) {
            const double m = std::min(1.0, std::max(0.0, mtf.m[k][n] * r.c_noise[k] * r.c_aud[k]));
            r.m_eff[k][n] = m;
            // the apparent signal-to-noise ratio, clipped to +-15 dB, and its transmission index (Eq. 436)
            double snr = m >= 1.0 ? 15.0 : m <= 0.0 ? -15.0 : 10.0 * std::log10(m / (1.0 - m));
            snr = std::min(15.0, std::max(-15.0, snr));
            sum += (snr + 15.0) / 30.0;
        }
        r.mti[k] = sum / kStiMods;
    }
    r.sti = sti_index(r.mti);
    r.ok = true;
    return r;
}

StiMtf sti_mtf(const FraImpulse& imp) {
    StiMtf R;
    if (imp.partial || imp.samples.empty() || imp.sample_rate <= 0) return R;
    const double fs = static_cast<double>(imp.sample_rate);
    R.run = imp.run;
    R.sample_rate = imp.sample_rate;
    // the part analysed, as room_acoustics.cpp takes it (Section 47): from the first rise to 20 dB below the peak
    // within 0.1 s before it, to the record's end or a sweep's tail
    const int64_t end_avail = imp.first_frame + static_cast<int64_t>(imp.samples.size());
    const auto at = [&](int64_t f) {
        return static_cast<double>(imp.samples[static_cast<size_t>(f - imp.first_frame)]);
    };
    int64_t peak_frame = imp.peak_frame;
    if (peak_frame < imp.first_frame || peak_frame >= end_avail) {
        peak_frame = imp.first_frame;
        double best = 0.0;
        for (int64_t f = imp.first_frame; f < end_avail; ++f)
            if (std::fabs(at(f)) > best) best = std::fabs(at(f)), peak_frame = f;
    }
    const double peak = std::fabs(at(peak_frame));
    if (!(peak > 0.0)) {
        R.message = "No STI: the impulse response is zero.";
        return R;
    }
    int64_t start = peak_frame;
    const int64_t look = std::max<int64_t>(imp.first_frame, peak_frame - static_cast<int64_t>(0.1 * fs));
    for (int64_t f = look; f <= peak_frame; ++f)
        if (std::fabs(at(f)) >= 0.1 * peak) {
            start = f;
            break;
        }
    int64_t end = std::min(imp.end_frame, end_avail);
    if ((imp.excitation == 0 || imp.excitation == 1) && imp.tail_s > 0)
        end = std::min(end, static_cast<int64_t>(std::llround(imp.tail_s * fs)));
    R.start_ms = 1000.0 * static_cast<double>(start) / fs;
    R.end_ms = 1000.0 * static_cast<double>(end) / fs;
    if (end - start < static_cast<int64_t>(0.05 * fs)) {
        R.message = "No STI: less than 50 ms of response after its start.";
        return R;
    }
    double lo = imp.low_hz, hi = imp.high_hz;
    if (!(lo > 0) || !(hi > lo)) {
        lo = 20.0;
        hi = 0.45 * fs;
    }
    hi = std::min(hi, 0.45 * fs);
    R.low_hz = lo;
    R.high_hz = hi;
    const size_t n = static_cast<size_t>(end - start);
    const size_t np = n + static_cast<size_t>(std::ceil(kZerosBeforeStartS * fs));  // the response and the zeros
    std::vector<double> rev(np, 0.0), y(np), e(np);
    for (int k = 0; k < kStiBands; ++k) {
        const double fm = 1000.0 * std::pow(10.0, 0.3 * (k - 3));
        const double f1 = fm * std::pow(10.0, -0.15), f2 = fm * std::pow(10.0, 0.15);
        R.centre_hz[k] = fm;
        R.f1_hz[k] = f1;
        R.f2_hz[k] = f2;
        if (f2 >= 0.5 * fs) {
            R.message = "No STI: the 8 kHz octave reaches past half the sample rate.";
            return R;
        }
        // time-reversed filtering, so that the filter's own ringing falls before the start (Section 106.5);
        // rev[n .. np) stay zero, the silence before the start, where the energy moved ahead of the start is kept
        // at its own times
        const std::vector<Biquad> sos = sti_octave_sos(f1, f2, fs);
        for (size_t i = 0; i < n; ++i) rev[i] = at(start + static_cast<int64_t>(n - 1 - i));
        sosfilt(sos, rev.data(), np, y.data(), nullptr);
        for (size_t i = 0; i < np; ++i) e[i] = y[np - 1 - i] * y[np - 1 - i];
        for (int j = 0; j < kStiMods; ++j) R.m[k][j] = sti_mtf_of(e.data(), np, fs, sti_mod_hz(j));
        if (f1 < lo || f2 > hi) {
            char buf[120];
            std::snprintf(buf, sizeof(buf), "partly outside the band measured (octave %.0f to %.0f Hz)", f1, f2);
            R.note[k] = buf;
        }
    }
    R.ok = true;
    return R;
}

void sti_attach_room(StiMtf* m, const RoomResult& room) {
    if (!m->ok || !room.ok) return;
    for (int k = 0; k < kStiBands; ++k)
        for (const RoomBand& b : room.bands)
            if (b.label == kLabels[k]) {
                m->inr_db[k] = b.inr_db;
                if (std::isfinite(b.inr_db) && b.inr_db < kInrLow) {
                    char buf[120];
                    std::snprintf(buf, sizeof(buf), "INR %.1f dB under 20 dB: the response's noise lowers the transfer",
                                  b.inr_db);
                    m->note[k] = m->note[k].empty() ? buf : m->note[k] + "; " + buf;
                }
            }
}

yyjson_mut_val* sti_json(yyjson_mut_doc* d, const StiMtf& mtf, const StiLevels* levels,
                         const std::string& speech_source, const std::string& noise_source,
                         const std::string& levels_note) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "fra_sti");
    jset_int(d, o, "run", static_cast<int64_t>(mtf.run));
    jset_int(d, o, "sample_rate", mtf.sample_rate);
    jset_num(d, o, "start_ms", mtf.start_ms);
    jset_num(d, o, "end_ms", mtf.end_ms);
    jset_num(d, o, "low_hz", mtf.low_hz);
    jset_num(d, o, "high_hz", mtf.high_hz);
    yyjson_mut_val* mods = yyjson_mut_arr(d);
    for (int n = 0; n < kStiMods; ++n) yyjson_mut_arr_append(mods, yyjson_mut_real(d, sti_mod_hz(n)));
    jset_val(d, o, "mod_hz", mods);
    const StiLevels none;
    const StiResult alone = sti_result(mtf, none);
    const StiResult with = sti_result(mtf, levels ? *levels : none);
    jset_num_or_null(d, o, "sti_response", alone.ok ? alone.sti : kNaN);
    jset_num_or_null(d, o, "sti", levels && with.ok ? with.sti : kNaN);
    jset_bool(d, o, "noise_applied", levels != nullptr && with.noise_applied);
    jset_bool(d, o, "auditory_applied", levels != nullptr && with.auditory_applied);
    jset_bool(d, o, "absolute", levels != nullptr && levels->absolute);
    jset_str(d, o, "speech_source", speech_source);
    jset_str(d, o, "noise_source", noise_source);
    jset_str(d, o, "levels_note", levels_note);
    yyjson_mut_val* bands = yyjson_mut_arr(d);
    for (int k = 0; mtf.ok && k < kStiBands; ++k) {
        yyjson_mut_val* e = yyjson_mut_obj(d);
        jset_str(d, e, "label", kLabels[k]);
        jset_num(d, e, "centre_hz", mtf.centre_hz[k]);
        jset_num(d, e, "low_hz", mtf.f1_hz[k]);
        jset_num(d, e, "high_hz", mtf.f2_hz[k]);
        jset_num_or_null(d, e, "mti_response", alone.mti[k]);
        jset_num_or_null(d, e, "mti", levels && with.ok ? with.mti[k] : kNaN);
        jset_num_or_null(d, e, "speech_db", levels && levels->has_speech ? levels->speech_db[k] : kNaN);
        jset_num_or_null(d, e, "noise_db", levels && levels->has_noise ? levels->noise_db[k] : kNaN);
        jset_num(d, e, "c_noise", with.c_noise[k]);
        jset_num(d, e, "c_aud", with.c_aud[k]);
        jset_num_or_null(d, e, "inr_db", mtf.inr_db[k]);
        jset_str(d, e, "note", mtf.note[k]);
        yyjson_mut_val* m = yyjson_mut_arr(d);
        yyjson_mut_val* me = yyjson_mut_arr(d);
        for (int n = 0; n < kStiMods; ++n) {
            yyjson_mut_arr_append(m, yyjson_mut_real(d, std::round(mtf.m[k][n] * 1e5) / 1e5));
            yyjson_mut_arr_append(me, yyjson_mut_real(d, std::round(with.m_eff[k][n] * 1e5) / 1e5));
        }
        jset_val(d, e, "m", m);
        jset_val(d, e, "m_eff", me);
        yyjson_mut_arr_append(bands, e);
    }
    jset_val(d, o, "bands", bands);
    jset_str(d, o, "message", mtf.message);
    return o;
}
