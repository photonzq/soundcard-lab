// The speech transmission index from an impulse response and the levels at the listener (sti.h; framework_plan.md,
// Section 106; interfaces.md, Section 13.6).
#include "sti.h"

#include <algorithm>
#include <cmath>
#include <complex>
#include <limits>

#include "room_acoustics.h"

// IEC 60268-16:2020 Annex A constants for the seven octave bands (125 Hz .. 8 kHz), as the open-access
// Architectural Institute of Japan Benchmark Problem A-21 ("Speech Transmission Index",
// https://news-sv.aij.or.jp/kankyo/s24/benchmark/a21/a21.html) prints Tables A.1 to A.4 of the 2020 edition at the
// foot of its page. The whole chain was cross-checked against MATLAB R2026a Audio Toolbox `speechTransmissionIndex`,
// which gives 0.3120 on A-21's response and levels against the benchmark's published 0.311, 0.311 and 0.310
// (framework_plan.md, Section 106), and against MATLAB on 48 synthetic cases within 0.004 (Section 109). The values
// are also those of the open implementations listed in sti.h (Cieslar-Simon/STI, pyrato):
// - Table A.1 (male speech): octave weighting factors alpha_k and adjacent-band redundancy factors beta_k
//   (A-21 repeats them between its Steps 17 and 18, under "Weighting factors of Male voice").
// - Table A.3: absolute speech reception threshold A_k (dB SPL) per octave band (A-21's row A_k between Steps 11
//   and 12).
// - Table A.4 (male speech): octave levels (dB) relative to the overall A-weighted speech level; their A-weighted
//   sum is 0.0 dB (A-21's last column; with the A-weighting at the nominal centres, -16.19, -8.67, -3.25, 0, +1.20,
//   +0.96 and -1.15 dB, the sum 10 log10 sum 10^((L_k + A_k)/10) comes to -0.016 dB, framework_plan.md,
//   Section 106.2), so the spectrum shifted by a level X has an A-weighted level of X dB(A) (sti_levels.cpp, the
//   "curve" source).
const double kStiAlpha[kStiBands] = {0.085, 0.127, 0.230, 0.233, 0.309, 0.224, 0.173};
const double kStiBeta[kStiBands - 1] = {0.085, 0.078, 0.065, 0.011, 0.047, 0.095};
const double kStiThresholdDb[kStiBands] = {46.0, 27.0, 12.0, 6.5, 7.5, 8.0, 12.0};
const double kStiSpeechDb[kStiBands] = {-2.5, 0.5, 0.0, -6.0, -12.0, -18.0, -24.0};

namespace {

const double kPi = 3.14159265358979323846;
const double kNaN = std::numeric_limits<double>::quiet_NaN();
const char* kLabels[kStiBands] = {"125", "250", "500", "1k", "2k", "4k", "8k"};
// The impulse-to-noise ratio under which an octave's transfer is flagged (Section 106.6): the 20 dB signal-to-noise
// ratio of the response that MATLAB's speechTransmissionIndex.m (lines 355-359) attributes to IEC 60268-16:2020
// clause 6.2 for a "noise-free" impulse response, and pyrato's warning threshold (parameters.py, lines 882-887); see
// sti.h at sti_attach_room.
const double kInrLow = 20.0;  // the impulse-to-noise ratio under which an octave's transfer is flagged (Section 106.6)
// Zeros placed before the start: the backward band-pass moves each sample's band energy ahead of it (Eq. 445), so the
// direct sound's band energy lands in them and is counted. 0.3 s, the user's choice, leaves under 1e-9 of the
// energy of every octave band-pass; the slowest, the 125 Hz octave's of order 8, after 278 ms (framework_plan.md,
// Section 109).
// Why the energy moves ahead: run on the reversed record, a causal filter g becomes anti-causal in forward time,
// y[n] = sum_{i >= 0} g[i] x[n + i] (Eq. 445), so a direct sound A delta[n - n0] at the start n0 gives
// y[n] = A g[n0 - n] for n <= n0 and nothing after it. Without room before the start only A^2 g[0]^2 of its band
// energy would remain, under 2e-8 of it for these 8th-order band-passes in every octave (Section 109), and the
// direct sound would vanish from every octave. Section 109 found the program's STI 0.036 to 0.057 below MATLAB's on
// a response with a direct sound and an echo before the zeros were added, and within 0.004 of MATLAB in all 48
// cases with them. Eq. 433 takes a magnitude, so where the zeros sit in time does not change the transfer.
const double kZerosBeforeStartS = 0.3;

}  // namespace

StiMtf::StiMtf() {
    for (int k = 0; k < kStiBands; ++k) inr_db[k] = kNaN;
}

// Index n = 0 .. 13 to 10^((n - 2)/10) Hz: the exponent runs from -2/10 to 11/10, that is 0.631 to 12.589 Hz in steps
// of a tenth of a decade (one third of an octave); see sti.h at kStiMods for the source.
double sti_mod_hz(int n) { return std::pow(10.0, (n - 2) / 10.0); }

// The band-pass as SciPy designs butter(8, [f1, f2], btype='bandpass', fs=fs, output='sos') (SciPy 1.18.1,
// BSD-3-Clause, https://github.com/scipy/scipy/blob/v1.18.1/scipy/signal/_filter_design.py, iirfilter: line 2813
// divides the edges by fs/2, lines 2870-2872 prewarp them, lines 2888-2895 take wo = sqrt(w1 w2) and bw = w2 - w1 into
// lp2bp_zpk, line 2903 applies bilinear_zpk and line 2911 zpk2sos), with the same functions of filter_design.cpp:
//   - prewarping: the bilinear transform s = 2 fs (z - 1)/(z + 1) maps the analogue frequency Omega to the digital
//     frequency f with Omega = 2 fs tan(pi f / fs), so the analogue edges w1, w2 (rad/s) computed that way land
//     exactly on f1 and f2 after the transform (SciPy works with fs = 2 on edges divided by fs/2, which scales w1, w2
//     and the transform's 2 fs alike and gives the same digital filter);
//   - the low-pass to band-pass transform s -> (s^2 + wo^2) / (bw s) puts the prototype's -3 dB points at the two
//     edges when wo is their geometric mean and bw their difference; each of the 8 prototype poles gives two, hence
//     16 poles (8 second-order sections);
//   - buttap(8): the 8th-order Butterworth prototype, its poles on the unit circle (order chosen in sti.h).
std::vector<Biquad> sti_octave_sos(double f1, double f2, double fs) {
    const double w1 = 2.0 * fs * std::tan(kPi * f1 / fs), w2 = 2.0 * fs * std::tan(kPi * f2 / fs);
    return zpk2sos(bilinear_zpk(lp2bp_zpk(buttap(8), std::sqrt(w1 * w2), w2 - w1), fs));
}

double sti_mtf_of(const double* e, size_t n, double fs, double f) {
    // exp(-j 2 pi f i/fs) by rotation, set exactly again every 4096 samples so that rounding does not build up
    // Each complex multiplication z *= step rounds by about one unit in the last place (2.2e-16 relative), and the
    // errors add up over the steps: after N steps the phasor's magnitude and phase can be off by up to about
    // N x 2.2e-16 (typically about sqrt(N) x 2.2e-16, the errors being of random sign), which over a response of a
    // few million samples would reach 1e-10 to 1e-9. Setting z from cos and sin of the exact angle every 4096 = 2^12
    // samples bounds the drift at
    // about 4096 x 2.2e-16 = 9e-13, far below the five decimals the transfer is reported to (sti_json). The period
    // 4096 is a design choice; the masking test (i & 4095) == 0 is i mod 4096 == 0 for a power of two.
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
    // |sum e[i] z^i| / sum e[i], Eq. 433 (sti.h); a response with no energy has no modulation to transfer and gives 0.
    return total > 0.0 ? std::abs(acc) / total : 0.0;
}

// IEC 60268-16:2020 Table A.2 (via AIJ Benchmark A-21, Step 9; framework_plan.md, Section 106.1, Eq. 435): upward
// auditory masking slope L_{a,k} (dB) caused by the lower octave band's total speech+noise level L_{k-1} (dB SPL),
// giving masking intensity I_{am,k} = 10^(L_{a,k}/10) * I_{k-1}. Table A.2 as A-21 prints it: 0.5 L - 65 below 63 dB,
// 1.8 L - 146.9 from 63 to 67 dB, 0.5 L - 59.8 from 67 to 100 dB and -10 dB from 100 dB on, with no lower limit. The
// pieces meet at 63 dB (-33.5 dB) and 67 dB (-26.3 dB) and step by 0.2 dB at 100 dB (-9.8 to -10 dB).
// (0.5 x 63 - 65 = -33.5 = 1.8 x 63 - 146.9; 1.8 x 67 - 146.9 = -26.3 = 0.5 x 67 - 59.8; 0.5 x 100 - 59.8 = -9.8.)
// A-21 prints the table as "Table A.2 -- Auditory masking as a function of the octave band level" with the columns
// "< 63", ">= 63 and < 67", ">= 67 and < 100" and ">= 100", which fixes which piece owns each boundary: the code's
// strict "<" tests give 63 dB to the second piece, 67 dB to the third and 100 dB to the last, as the table does. Its
// Step 9 applies it to the 250 Hz to 8 kHz octaves (the 125 Hz octave has no octave below), for example
// 0.5 x 50 - 65 = -40 dB at 250 Hz from the 50 dB of the 125 Hz octave. The same pieces stand in Cieslar-Simon/STI,
// fullsti.m, computeLa, lines 500-514, and STI_IR.m, lines 380-395 (commit 1b4a0c3, GPL-3.0).
double sti_masking_slope_db(double level_db) {
    if (level_db < 63.0) return 0.5 * level_db - 65.0;
    if (level_db < 67.0) return 1.8 * level_db - 146.9;
    if (level_db < 100.0) return 0.5 * level_db - 59.8;
    return -10.0;
}

// The two factors that multiply an octave's modulation transfer, from levels in dB (relative intensities 10^(L/10)):
//   - the noise factor (Eq. 434; A-21, Steps 4 to 7): with I_S the speech's intensity and I_N the noise's, a
//     modulation of depth m in the speech becomes m I_S / (I_S + I_N) once a steady noise is added, because the noise
//     raises the mean intensity and leaves the fluctuation as it is. With rho = 10 log10(I_S / I_N) this is
//     I_S / (I_S + I_N) = 1 / (1 + I_N / I_S) = 1 / (1 + 10^(-rho/10)), A-21's Step 6 written both ways;
//   - the hearing factor (Eq. 435; A-21, Steps 8 to 14): C_k = I_k / (I_k + I_am,k + I_rt,k), where I_k is the
//     octave's speech and noise together (Step 8), I_am,k = 10^(L_a,k/10) I_{k-1} the masking that the octave below
//     spills upward (Steps 9 to 11, L_a,k from Table A.2 at the level L_{k-1} of I_{k-1}) and I_rt,k = 10^(A_k/10)
//     the absolute reception threshold (Table A.3, Step 12). Both added intensities act as noise does above.
// Without speech levels neither factor can be formed and both stay 1 (the STI of the response alone); without
// levels in dB SPL (`absolute` false) only the noise factor, a ratio of two levels on one scale, is formed.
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
    // The 125 Hz octave (k = 0) has no octave below to mask it: A-21's Step 11 sets I_am to zero there.
    for (int k = 0; k < kStiBands; ++k) {  // Eq. 435: masking by the speech and noise of the octave below
        const double iam =
            k == 0 ? 0.0 : std::pow(10.0, sti_masking_slope_db(10.0 * std::log10(ik[k - 1])) / 10.0) * ik[k - 1];
        const double irt = std::pow(10.0, kStiThresholdDb[k] / 10.0);
        c_aud[k] = ik[k] / (ik[k] + iam + irt);
    }
}

// Eq. 436 (A-21, Step 18): the weighted sum of the seven MTI less the redundancy terms beta_k sqrt(MTI_k MTI_{k+1})
// of adjacent octaves, which take out the information two neighbouring octaves carry twice. The weights sum to
// 0.085 + 0.127 + 0.230 + 0.233 + 0.309 + 0.224 + 0.173 = 1.381 and the redundancy factors to 0.381, so seven MTI of 1
// give 1.381 - 0.381 = 1.000, and seven of 0 give 0. A weak octave between strong ones can lift the sum above 1,
// because dropping octave k from all ones removes alpha_k but also the redundancy terms beta_{k-1} + beta_k: MTI of 1
// in every octave but 0 at 250 Hz gives 1.381 - 0.127 - (0.381 - 0.085 - 0.078) = 1.036, the largest value over
// MTI in [0, 1] (the sum is convex in the MTI, each -sqrt(xy) being convex, so its largest value lies at a corner of
// the cube, and 1.036 is the largest of the 128 corners). The index is capped at 1, as pyrato (parameters.py, line
// 1085, citing IEC 60268-16:2020 A.2.1) and Cieslar-Simon/STI (STI_IR.m, line 401) cap it; before the cap this
// function returned the sum as it was, and so could report an STI above 1. No lower bound is needed: each redundancy
// term is at most the mean of its two octaves' MTI (sqrt(x y) <= (x + y) / 2), and every weight alpha_k is at least
// half the redundancy factors beside it (alpha_k >= (beta_{k-1} + beta_k) / 2 for all seven octaves), so the sum is
// never negative for MTI in [0, 1].
double sti_index(const double mti[kStiBands]) {
    double s = 0.0;
    for (int k = 0; k < kStiBands; ++k) s += kStiAlpha[k] * mti[k];
    for (int k = 0; k + 1 < kStiBands; ++k) s -= kStiBeta[k] * std::sqrt(mti[k] * mti[k + 1]);
    return std::min(s, 1.0);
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
            // m'' = m c_noise c_aud (A-21, Steps 7 and 14), clipped to [0, 1] as pyrato clips its transfer
            // (parameters.py, lines 943-944, citing IEC 60268-16:2020 A.2.4). By the triangle inequality
            // |sum e[i] z^i| <= sum e[i] for e[i] >= 0, so the transfer exceeds 1 only by rounding, and both factors
            // are at most 1; the clip keeps the logarithm below defined.
            const double m = std::min(1.0, std::max(0.0, mtf.m[k][n] * r.c_noise[k] * r.c_aud[k]));
            r.m_eff[k][n] = m;
            // the apparent signal-to-noise ratio, clipped to +-15 dB, and its transmission index (Eq. 436)
            // (A-21, Steps 15 and 16.) Why m / (1 - m): a full modulation reduced only by a steady noise of ratio
            // rho reads m = 1 / (1 + 10^(-rho/10)) (Eq. 434); solving for rho gives 10^(-rho/10) = (1 - m) / m, so
            // rho = 10 log10(m / (1 - m)), the ratio that would leave the same depth. Clipped to [-15, 15] dB, the
            // index TI = (rho + 15) / 30 then runs linearly from 0 to 1. The ends m = 0 and m = 1, where the
            // logarithm or the division fails, take the clipped values directly. pyrato's _sti_calc (lines
            // 1062-1075) and Cieslar-Simon/STI (STI_IR.m, clipSNR and computeTI, lines 356-369) compute the same.
            double snr = m >= 1.0 ? 15.0 : m <= 0.0 ? -15.0 : 10.0 * std::log10(m / (1.0 - m));
            snr = std::min(15.0, std::max(-15.0, snr));
            sum += (snr + 15.0) / 30.0;
        }
        // MTI_k, the mean of the fourteen transmission indices of the octave (A-21, Step 17).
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
    // (The rule and its constants are explained at the same lines of room_acoustics.cpp: |h| >= 0.1 |h_peak| is
    // 20 log10(0.1) = -20 dB, the threshold pyfar takes from ISO 3382-1:2009; the look-back of 0.1 s and the 50 ms
    // minimum are design choices. Taking the same range keeps the STI's octaves and the room parameters' INR, which
    // sti_attach_room copies, on one stretch of the response.)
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
    // The band measured, used only to note octaves partly outside it. Every run states one, an external trigger's
    // too (engine/src/fra_run.cpp); for a response that states none, 20 Hz to 0.45 fs, the room parameters' default
    // band, design choices (room_acoustics.cpp).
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
        // The base-10 octaves of IEC 61260-1:2014: midband f_m = f_r G^x with f_r = 1000 Hz and G = 10^(3/10), so
        // f_m = 1000 x 10^(0.3 x) for x = k - 3 = -3 .. 3 (125.9 Hz to 7943 Hz, nominally 125 Hz to 8 kHz), and edges
        // f_m G^(-1/2) = f_m 10^(-0.15) and f_m G^(1/2) = f_m 10^(0.15). These are the standard's Eqs. 1, 2, 4 and 5
        // as python-acoustics v0.2.6 implements them (BSD-3-Clause,
        // https://github.com/python-acoustics/python-acoustics/blob/v0.2.6/acoustics/standards/iec_61260_1_2014.py:
        // REFERENCE_FREQUENCY, line 42; OCTAVE_FREQUENCY_RATIO = 10**(3/10), line 46, "equation 1";
        // exact_center_frequency, lines 53-74, "equation 2 and 3"; lower_frequency and upper_frequency, lines
        // 77-110, "equation 4" and "equation 5").
        const double fm = 1000.0 * std::pow(10.0, 0.3 * (k - 3));
        const double f1 = fm * std::pow(10.0, -0.15), f2 = fm * std::pow(10.0, 0.15);
        R.centre_hz[k] = fm;
        R.f1_hz[k] = f1;
        R.f2_hz[k] = f2;
        // The bilinear prewarp tan(pi f / fs) of sti_octave_sos is defined only below fs/2; the 8 kHz octave's upper
        // edge, 7943 x 10^0.15 = 11 220 Hz, needs a rate above 22 440 Hz.
        if (f2 >= 0.5 * fs) {
            R.message = "No STI: the 8 kHz octave reaches past half the sample rate.";
            return R;
        }
        // time-reversed filtering, so that the filter's own ringing falls before the start (Section 106.5);
        // rev[n .. np) stay zero, the silence before the start, where the energy moved ahead of the start is kept
        // at its own times
        // Filtering backward is what MATLAB's speechTransmissionIndex.m does for the indirect method, citing
        // IEC 60268-16:2020 A.3.2.2, so that the filters' settling does not distort the response's modulation
        // (lines 293-296: flipud, filter, flipud). In rev the response runs backward from
        // its last sample at rev[0] to its start at rev[n - 1], followed by the zeros of kZerosBeforeStartS; the
        // output reversed again, y[np - 1 - i], is in forward time with the zeros first, and e is its square, the
        // h_k^2 of Eq. 433.
        const std::vector<Biquad> sos = sti_octave_sos(f1, f2, fs);
        for (size_t i = 0; i < n; ++i) rev[i] = at(start + static_cast<int64_t>(n - 1 - i));
        sosfilt(sos, rev.data(), np, y.data(), nullptr);
        for (size_t i = 0; i < np; ++i) e[i] = y[np - 1 - i] * y[np - 1 - i];
        for (int j = 0; j < kStiMods; ++j) R.m[k][j] = sti_mtf_of(e.data(), np, fs, sti_mod_hz(j));
        // An octave whose edges lie outside the band the excitation covered holds mostly the deconvolution's noise
        // there: computed, and noted so.
        if (f1 < lo || f2 > hi) {
            char buf[120];
            std::snprintf(buf, sizeof(buf), "partly outside the band measured (octave %.0f to %.0f Hz)", f1, f2);
            R.note[k] = buf;
        }
    }
    R.ok = true;
    return R;
}

// The room parameters analyse the same octaves (base-10 midbands, labels "125" .. "8k"), with their own 3rd-order
// filters, and their Lundeby iteration gives each octave's impulse-to-noise ratio; the labels pair them up.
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
        // The transfer values rounded to five decimals (1e-5), a design choice of the message's precision; A-21
        // prints its Step 3 and Step 14 values to five decimals as well.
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
