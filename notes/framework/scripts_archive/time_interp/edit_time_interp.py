"""The Time response four times as finely, as built (framework_plan.md, Sections 180.2 to 180.4 and the user's choice of
way (a) in 180.3, with the user's word that only the Time response panel changes, not the Impulse response panel):
  - gateway/src/fra_calc.h, fra_calc.cpp: fra_time_from_response pads the half spectrum with zeros to oversample times
    its length (4 by default, at most 8; Eq. 579), the bin at fs / 2 halved, the cap on the points sent 4096 per unit
    of oversample; fra_time_from_impulse pads a stretch around the window of a measured impulse in the same way;
  - gateway/src/fra.cpp: the time_response message's mode "measured" (the run the gateway keeps), and "oversample" in
    the ifft reply;
  - frontend/web/fra.js: the Time response panel asks the gateway for the newest impulse's curve (mode "measured", the
    page's count of impulses in the cache key so that a later partial average of a run is asked for again) instead of
    summing its samples itself, and asks for a fit's model at 4000 points; the Impulse response panel is untouched;
  - frontend/web/fra.html: the panel's information bubble says so;
  - gateway/checks/fra_check.cpp: Eq. 579 checked (every fourth padded sample against the unpadded transform, and the
    padded transform at 48 kHz against the unpadded one at 192 kHz), the measured mode on a band-limited Gaussian pulse,
    and the message's new mode through the handler.

Each edit replaces a text found exactly once in HEAD's version of its file (git show HEAD:<path>), in the order given,
so that the result is HEAD's text plus these hunks alone. A working file is written only when it holds HEAD's text (or
the result already); otherwise the hunks are applied to it as it stands if each anchor occurs there once, else it is
left alone and said so; its line endings are kept.

Usage, from anywhere:
    python edit_time_interp.py <repository root> [--check | --write]
"""
import subprocess
import sys
from pathlib import Path

H = "gateway/src/fra_calc.h"
C = "gateway/src/fra_calc.cpp"
F = "gateway/src/fra.cpp"
JS = "frontend/web/fra.js"
HTML = "frontend/web/fra.html"
CHK = "gateway/checks/fra_check.cpp"

EDITS = {
    H: [
        (r'''// raises the rate when it does not exceed 2.05 times the highest frequency and clamps the window (fra_calc.cpp).
struct FraTimeRequest {
    std::vector<double> freq_hz;
    std::vector<double> mag_db;
    std::vector<double> phase_deg;
    double sample_rate = 48000.0;
    bool dc_hold = true;
    double pre_ms = 5.0;
    double post_ms = 50.0;
};
''',
         r'''// raises the rate when it does not exceed 2.05 times the highest frequency and clamps the window (fra_calc.cpp).
// oversample pads the spectrum with zeros to that many times its length, so that the samples come that many times as
// finely (framework_plan.md, Section 180.2, Eq. 579): 4, the user's choice, by default; 1 gives one sample per sample
// period, as before; at most 8.
struct FraTimeRequest {
    std::vector<double> freq_hz;
    std::vector<double> mag_db;
    std::vector<double> phase_deg;
    double sample_rate = 48000.0;
    bool dc_hold = true;
    double pre_ms = 5.0;
    double post_ms = 50.0;
    uint32_t oversample = 4;
};
'''),
        (r'''    double sample_rate = 0.0;
    uint32_t n_fft = 0;
    double t0_ms = 0.0;
''',
         r'''    double sample_rate = 0.0;  // the rate of the samples returned: oversample times the rate transformed at
    uint32_t n_fft = 0;        // the length of the inverse transform, padded
    uint32_t oversample = 1;   // the factor the spectrum was padded by (framework_plan.md, Section 180.2)
    double t0_ms = 0.0;
'''),
        (r'''FraTimeResult fra_time_from_response(const FraTimeRequest& rq);
''',
         r'''FraTimeResult fra_time_from_response(const FraTimeRequest& rq);

// The Time response of a measured impulse, the FRA page's newest (framework_plan.md, Section 180.3, way (a), the
// user's choice; the page's Impulse response panel still draws the samples as measured): the window from pre_ms before
// the origin (the peak with at_peak, else t = 0) to post_ms after it, oversample times as finely by padding the
// spectrum of a stretch around the window with zeros (Eq. 579); the impulse times ratio (the units' scale the page
// applies) and times the rate, in 1/s, the step the running sum from the window's start, steady_state the last step
// value sent.
struct FraTimeMeasuredRequest {
    bool at_peak = false;
    double pre_ms = 5.0;
    double post_ms = 50.0;
    double ratio = 1.0;
    uint32_t oversample = 4;
};

FraTimeResult fra_time_from_impulse(const FraImpulse& imp, const FraTimeMeasuredRequest& rq);
'''),
    ],
    C: [
        (r'''// is why the impulse is reported times fs, in 1/s, and the step is its running sum. Samples at negative times come
// from the end of the circular result. The thresholds and limits of this function (150 deg, 2.05, 2.5, 48 kHz, the
// window clamps, the FFT lengths 2048 to 131072, 1.25 f_hi plus 4 bins, n_fft / 4 and n_fft / 2, 4096 output points,
// 1e-12) are design choices, introduced with the FRA page's time-response panel; each is described where it is used.
''',
         r'''// is why the impulse is reported times fs, in 1/s, and the step is its running sum. The half spectrum is padded with
// zeros to oversample times its length before the inverse transform (framework_plan.md, Section 180.2, Eq. 579), so
// that the samples come at oversample * fs, and the same holds with that rate. Samples at negative times come from the
// end of the circular result. The thresholds and limits of this function (150 deg, 2.05, 2.5, 48 kHz, the window
// clamps, the FFT lengths 2048 to 131072 before the padding, 1.25 f_hi plus 4 bins, n_long / 4 and n_long / 2, 4096
// output points per unit of oversample, oversample at most 8, 1e-12) are design choices, introduced with the FRA
// page's time-response panel and its Section 180; each is described where it is used.
'''),
        (r'''    FftRealD* plan = fft_reald_create(n_fft);
    if (!plan) {
        res.error = "Could not allocate FFT plan.";
        return res;
    }
    std::vector<double> h(n_fft, 0.0);
    const int rc = fft_reald_inverse(plan, spec.data(), h.data());
''',
         r'''    // Four times as finely, as the user asked (framework_plan.md, Section 180.2, Eq. 579): the half spectrum above, on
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
'''),
        (r'''    // The window shown: at most a quarter of the circular result before t = 0 and half after it, so the two never
    // overlap (n_fft / 4 + n_fft / 2 < n_fft); design choices.
    const int64_t max_pre = static_cast<int64_t>(n_fft / 4);
    const int64_t max_post = static_cast<int64_t>(n_fft / 2);
    const int64_t n_pre = std::min<int64_t>(max_pre, static_cast<int64_t>(std::llround(pre_ms * fs / 1000.0)));
    const int64_t n_post = std::min<int64_t>(max_post, std::max<int64_t>(1, static_cast<int64_t>(std::llround(post_ms * fs / 1000.0))));
''',
         r'''    // The window shown: at most a quarter of the circular result before t = 0 and half after it, so the two never
    // overlap (n_long / 4 + n_long / 2 < n_long); design choices. Counted in the padded transform's samples, at fs_t.
    const int64_t max_pre = static_cast<int64_t>(n_long / 4);
    const int64_t max_post = static_cast<int64_t>(n_long / 2);
    const int64_t n_pre = std::min<int64_t>(max_pre, static_cast<int64_t>(std::llround(pre_ms * fs_t / 1000.0)));
    const int64_t n_post =
        std::min<int64_t>(max_post, std::max<int64_t>(1, static_cast<int64_t>(std::llround(post_ms * fs_t / 1000.0))));
'''),
        (r'''        const size_t src = static_cast<size_t>(m_idx < 0 ? static_cast<int64_t>(n_fft) + m_idx : m_idx);
        const double hi = h[src];
        running += hi;
        h_win[static_cast<size_t>(i)] = hi * fs;  // continuous-time density (1/s)
''',
         r'''        const size_t src = static_cast<size_t>(m_idx < 0 ? static_cast<int64_t>(n_long) + m_idx : m_idx);
        const double hi = h[src];
        running += hi;
        h_win[static_cast<size_t>(i)] = hi * fs_t;  // continuous-time density (1/s)
'''),
        (r'''    // Decimate stride if the requested window has > 4096 samples so JSON payloads stay light.
    // (4096 a design choice; every stride-th sample is kept, with no low-pass first, which suits a curve to be drawn,
    // not a signal to be processed.)
    const size_t stride = total > 4096 ? static_cast<size_t>((total + 4095) / 4096) : 1;
''',
         r'''    // Decimate stride if the requested window has more than cap samples so JSON payloads stay light. The cap is 4096
    // per unit of oversample, so that the padding keeps a window's stride and sends that many times the points
    // (Section 180.2; 4096 a design choice; every stride-th sample is kept, with no low-pass first, which suits a curve
    // to be drawn, not a signal to be processed).
    const int64_t cap = int64_t{4096} * over;
    const size_t stride = total > cap ? static_cast<size_t>((total + cap - 1) / cap) : 1;
'''),
        (r'''    res.ok = true;
    res.sample_rate = fs;
    res.n_fft = n_fft;
    res.t0_ms = -static_cast<double>(n_pre) * 1000.0 / fs;
    res.dt_ms = static_cast<double>(stride) * 1000.0 / fs;
    res.steady_state = spec[0];
    res.peak_impulse = h_win[static_cast<size_t>(peak_idx)];
    res.peak_time_ms = static_cast<double>(peak_idx - n_pre) * 1000.0 / fs;
''',
         r'''    res.ok = true;
    res.sample_rate = fs_t;
    res.n_fft = n_long;
    res.oversample = over;
    res.t0_ms = -static_cast<double>(n_pre) * 1000.0 / fs_t;
    res.dt_ms = static_cast<double>(stride) * 1000.0 / fs_t;
    res.steady_state = spec[0];
    res.peak_impulse = h_win[static_cast<size_t>(peak_idx)];
    res.peak_time_ms = static_cast<double>(peak_idx - n_pre) * 1000.0 / fs_t;
'''),
        (r'''            const double ti = static_cast<double>(i - n_pre) * 1000.0 / fs;
''',
         r'''            const double ti = static_cast<double>(i - n_pre) * 1000.0 / fs_t;
'''),
        (r'''                const double t0 = static_cast<double>(i - 1 - n_pre) * 1000.0 / fs;
''',
         r'''                const double t0 = static_cast<double>(i - 1 - n_pre) * 1000.0 / fs_t;
'''),
        (r'''
namespace {

// ln(coth(x/2)) = ln((1 + e^-x) / (1 - e^-x)), accurate across (0, +inf) without overflow or cancellation.
''',
         r'''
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
'''),
    ],
    F: [
        (r'''            jset_num(d, o, "sample_rate", tr.sample_rate);
            jset_int(d, o, "n_fft", tr.n_fft);
            jset_num(d, o, "t0_ms", tr.t0_ms);
''',
         r'''            jset_num(d, o, "sample_rate", tr.sample_rate);
            jset_int(d, o, "n_fft", tr.n_fft);
            jset_int(d, o, "oversample", tr.oversample);
            jset_num(d, o, "t0_ms", tr.t0_ms);
'''),
        (r'''        // Default: mode == "ifft" from a measured frequency response.
''',
         r'''        // mode == "measured": the newest impulse's samples, padded four times as finely (framework_plan.md, Section
        // 180.3, way (a)), for the Time response panel; the run must be the one whose impulse the gateway keeps.
        if (mode == "measured") {
            int64_t req_run = -1;
            const bool have_run = parse_int_arg(mget(m, "run"), &req_run);
            FraTimeMeasuredRequest mq;
            yyjson_val* apv = mget(m, "at_peak");
            mq.at_peak = apv != nullptr && yyjson_is_true(apv);
            mq.pre_ms = mnum(m, "pre_ms", 5.0);
            mq.post_ms = mnum(m, "post_ms", 50.0);
            mq.ratio = mnum(m, "ratio", 1.0);
            FraTimeResult tr;
            if (!g_has_impulse || !have_run || static_cast<uint64_t>(req_run) != g_impulse.run) {
                tr.error = "The impulse response is no longer available.";
            } else {
                const FraImpulse imp_copy = g_impulse;  // copied under the lock, as for the gate
                gw_unlock();
                tr = fra_time_from_impulse(imp_copy, mq);
                gw_lock();
            }
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            yyjson_mut_val* o = yyjson_mut_obj(d);
            jset_str(d, o, "type", "fra_time");
            jset_str(d, o, "mode", "measured");
            if (req_id) jset_val(d, o, "id", jcopy_imm(d, req_id));
            else jset_null(d, o, "id");
            jset_bool(d, o, "ok", tr.ok);
            if (!tr.ok) {
                jset_str(d, o, "error", tr.error);
            } else {
                jset_num(d, o, "sample_rate", tr.sample_rate);
                jset_int(d, o, "n_fft", tr.n_fft);
                jset_int(d, o, "oversample", tr.oversample);
                jset_num(d, o, "t0_ms", tr.t0_ms);
                jset_num(d, o, "dt_ms", tr.dt_ms);
                jset_val(d, o, "impulse", push_num_arr(d, tr.impulse));
                jset_val(d, o, "step", push_num_arr(d, tr.step));
                jset_num(d, o, "steady_state", tr.steady_state);
            }
            emit_page(m->page, json_text(d, o));
            yyjson_mut_doc_free(d);
            return true;
        }

        // Default: mode == "ifft" from a measured frequency response.
'''),
    ],
    JS: [
        (r'''let loadingImpulse = null;
async function loadImpulse(data) {
''',
         r'''let loadingImpulse = null;
let impulseNo = 0;  // counts the impulses shown, so that the Time response asks again for a later one of the same run
async function loadImpulse(data) {
'''),
        (r'''    loadingImpulse = null;
    impulse = data;
    impulseSamples = samples;
''',
         r'''    loadingImpulse = null;
    impulse = data;
    impulseSamples = samples;
    ++impulseNo;
'''),
        (r'''// ---- Time response panel (step & impulse from stepped-sine IFFT, measured impulse, and pole-zero fits) --------------
function onTimeReply(m) {
''',
         r'''// ---- Time response panel (step & impulse from stepped-sine IFFT, measured impulse, and pole-zero fits) --------------
// A curve fit's model at four times the 1000 points the page asked for before, the factor the user named for the panel
// (framework_plan.md, Section 180.4); the gateway takes up to 4096 (fra.cpp) and pz_time_response up to 16 384.
const TIME_FIT_POINTS = 4000;
function onTimeReply(m) {
'''),
        (r'''function timeDirectFromImpulse(imp, samples, atPeak, preMs, postMs, ratio) {
    const fs = imp.sample_rate;
    const origin = atPeak ? imp.peak_frame : 0;
    const nPre = Math.max(0, Math.round(preMs * fs / 1000));
    const nPost = Math.max(1, Math.round(postMs * fs / 1000));
    const first = origin - nPre, last = origin + nPost;
    const total = last - first + 1;
    const stride = total > 4096 ? Math.ceil(total / 4096) : 1;
    const impulseOut = [], stepOut = [], tMs = [];
    let acc = 0;
    for (let i = 0; i < total; ++i) {
        const idx = first + i - imp.first_frame;
        const h = (idx >= 0 && idx < samples.length) ? samples[idx] * ratio : 0;
        acc += h;
        if (i % stride === 0) {
            tMs.push((first + i - origin) * 1000 / fs);
            impulseOut.push(h * fs);
            stepOut.push(acc);
        }
    }
    return {ok: true, mode: "measured", t_ms: tMs, impulse: impulseOut, step: stepOut,
            steady_state: stepOut.length ? stepOut[stepOut.length - 1] : 0};
}

''', ""),
        (r'''            mode: "pz", gain, delay: t.delay || 0, zeros: t.zeros || [], poles: t.poles || [],
            t_start_ms: -preMs, t_end_ms: postMs, n_points: 1000,
        });
    }
    // Live measured impulse response: integrate directly without a round-trip.
    if (!rel && r.method === "impulse" && impulse && impulseSamples && r.run === impulse.run) {
        return timeDirectFromImpulse(impulse, impulseSamples, !!r.at_peak, preMs, postMs, sc.ratio);
    }
''',
         r'''            mode: "pz", gain, delay: t.delay || 0, zeros: t.zeros || [], poles: t.poles || [],
            t_start_ms: -preMs, t_end_ms: postMs, n_points: TIME_FIT_POINTS,
        });
    }
    // The newest impulse: its measured samples padded four times as finely by the gateway, which keeps the impulse, as
    // the stepped sine's inverse transform is padded (framework_plan.md, Section 180.3, way (a), the user's choice). This
    // panel only: the Impulse response panel draws the samples as measured. impulseNo tells a later partial average of
    // the same run from the earlier one, whose curve the cache holds.
    if (!rel && r.method === "impulse" && impulse && impulseSamples && r.run === impulse.run) {
        const atPeak = !!r.at_peak;
        const sig = `meas:${impulse.run}:${impulseNo}:${atPeak ? 1 : 0}:${preMs}:${postMs}:${sc.ratio}`;
        return requestTimeCalc(sig, {
            mode: "measured", run: impulse.run, at_peak: atPeak, pre_ms: preMs, post_ms: postMs, ratio: sc.ratio,
        });
    }
'''),
        (r'''    return requestTimeCalc(sig, {
        mode: "pz", gain, delay: t.delay || 0, zeros: t.zeros || [], poles: t.poles || [],
        t_start_ms: -preMs, t_end_ms: postMs, n_points: 1000,
    });
''',
         r'''    return requestTimeCalc(sig, {
        mode: "pz", gain, delay: t.delay || 0, zeros: t.zeros || [], poles: t.poles || [],
        t_start_ms: -preMs, t_end_ms: postMs, n_points: TIME_FIT_POINTS,
    });
'''),
    ],
    HTML: [
        ('''<span class="info-item">• Stepped-sine measurements: direct inverse FFT after interpolating log-magnitude against log frequency and unwrapped phase against frequency onto a uniform grid, with a smooth high-frequency roll-off taper above the top measured point.</span>''',
         '''<span class="info-item">• Stepped-sine measurements, impulse measurements other than the newest, and curves relative to the reference: direct inverse FFT after interpolating log-magnitude against log frequency and unwrapped phase against frequency onto a uniform grid, with a smooth high-frequency roll-off taper above the top measured point. The spectrum is padded with zeros to four times its length, so the curve has four times as many points: the same response, interpolated between the samples.</span>'''),
        ('''<span class="info-item">• Impulse-response measurements: computed directly from the measured impulse (scaled by the sample rate for 1/s, integrated for the step response).</span>''',
         '''<span class="info-item">• The newest impulse measurement: from the measured impulse (scaled by the sample rate for 1/s, integrated for the step response), interpolated four times as finely in the same way, the gateway padding its spectrum with zeros. The Impulse response panel above shows the samples as measured.</span>'''),
        ('''exact continuous-time analytical response from the fitted poles, zeros, gain and delay.''',
         '''exact continuous-time analytical response from the fitted poles, zeros, gain and delay, at 4000 points across the span.'''),
    ],
    CHK: [
        (r'''    // time_response action via fra_handle (both mode=ifft and mode=pz).
''',
         r'''    // Section 180.2, Eq. 579: the spectrum padded with zeros to four times its length gives the same band-limited
    // response four times as finely. An RC low-pass (fc = 500 Hz) measured from 10 Hz to 10 kHz: every fourth sample of
    // the padded transform (oversample 4, the default) equals the unpadded one's (oversample 1); and since the taper
    // ends at 1.25 f_hi = 12.5 kHz, below half of either rate, the padded transform at 48 kHz holds the same half
    // spectrum on the same grid as the unpadded one at 192 kHz (N scales with the rate), so the two agree sample for
    // sample.
    {
        FraTimeRequest trq;
        const double fc = 500.0;
        for (int i = 0; i < 120; ++i) {
            const double f = 10.0 * std::pow(1000.0, static_cast<double>(i) / 119.0);
            const std::complex<double> h = 1.0 / std::complex<double>(1.0, f / fc);
            trq.freq_hz.push_back(f);
            trq.mag_db.push_back(20.0 * std::log10(std::abs(h)));
            trq.phase_deg.push_back(std::arg(h) * 180.0 / 3.14159265358979323846);
        }
        trq.sample_rate = 48000.0;
        trq.pre_ms = 2.0;
        trq.post_ms = 10.0;
        trq.oversample = 1;
        const FraTimeResult t1 = fra_time_from_response(trq);
        trq.oversample = 4;
        const FraTimeResult t4 = fra_time_from_response(trq);
        trq.sample_rate = 192000.0;
        trq.oversample = 1;
        const FraTimeResult t192 = fra_time_from_response(trq);
        check_bool("Eq. 579: the three transforms ok", t1.ok && t4.ok && t192.ok, true);
        check_num("Eq. 579: oversample reported", t4.oversample, 4.0, 0.0);
        check_num("Eq. 579: the samples' rate, 4 x 48 kHz", t4.sample_rate, 192000.0, 0.0);
        check_num("Eq. 579: the padded transform's length, 4 N", t4.n_fft, 4.0 * t1.n_fft, 0.0);
        check_num("Eq. 579: spacing a quarter of the unpadded (ms)", t4.dt_ms, t1.dt_ms / 4.0, 1e-15);
        check_num("Eq. 579: points 4 (n - 1) + 1", static_cast<double>(t4.impulse.size()),
                  4.0 * static_cast<double>(t1.impulse.size() - 1) + 1.0, 0.0);
        check_num("Eq. 579: as many points as unpadded at 192 kHz", static_cast<double>(t4.impulse.size()),
                  static_cast<double>(t192.impulse.size()), 0.0);
        double peak = 0.0, err4 = 0.0, err192 = 0.0;
        for (double v : t1.impulse) peak = std::max(peak, std::fabs(v));
        for (size_t n = 0; n < t1.impulse.size() && 4 * n < t4.impulse.size(); ++n)
            err4 = std::max(err4, std::fabs(t4.impulse[4 * n] - t1.impulse[n]));
        for (size_t m = 0; m < t4.impulse.size() && m < t192.impulse.size(); ++m)
            err192 = std::max(err192, std::fabs(t4.impulse[m] - t192.impulse[m]));
        check_num("Eq. 579: every 4th padded sample is the unpadded one (of the peak)", err4 / peak, 0.0, 1e-12);
        check_num("Eq. 579: padded at 48 kHz is unpadded at 192 kHz (of the peak)", err192 / peak, 0.0, 1e-12);
        check_num("Eq. 579: steady state unchanged", t4.steady_state, t1.steady_state, 1e-15);
    }

    // Section 180.3, way (a): the newest impulse padded four times as finely on the gateway. A Gaussian pulse of sigma
    // = 4 samples about frame 100, whose spectrum, exp(-(pi f sigma / fs)^2) of its peak, is e^-39.5 at half the rate, so
    // that the pulse is band-limited to rounding, sampled at 48 kHz as floats in a record from frame -4800 on: every
    // fourth point is a measured sample, the points between follow the pulse to its float rounding, the units' ratio
    // scales impulse and step, and the step ends at the pulse's sum, sigma sqrt(pi) per unit height, times the ratio.
    {
        FraImpulse gp = {};
        gp.run = 99;
        gp.sample_rate = 48000;
        gp.first_frame = -4800;
        gp.peak_frame = 100;
        gp.samples.resize(48000);
        gp.end_frame = gp.first_frame + static_cast<int64_t>(gp.samples.size());
        const double sigma = 4.0;
        auto pulse = [&](double frame) { return std::exp(-std::pow((frame - 100.0) / sigma, 2.0)); };
        for (size_t i = 0; i < gp.samples.size(); ++i)
            gp.samples[i] = static_cast<float>(pulse(static_cast<double>(gp.first_frame + static_cast<int64_t>(i))));
        FraTimeMeasuredRequest mq;
        mq.at_peak = true;
        mq.pre_ms = 1.0;
        mq.post_ms = 2.0;
        mq.ratio = 2.0;
        const FraTimeResult tm = fra_time_from_impulse(gp, mq);
        check_bool("measured, padded: ok", tm.ok, true);
        check_num("measured, padded: oversample", tm.oversample, 4.0, 0.0);
        check_num("measured, padded: t0, 48 samples before the peak (ms)", tm.t0_ms, -1.0, 1e-12);
        check_num("measured, padded: spacing, a quarter of a sample (ms)", tm.dt_ms, 1000.0 / (4.0 * 48000.0), 1e-15);
        check_num("measured, padded: points 4 x 144 + 1", static_cast<double>(tm.impulse.size()), 577.0, 0.0);
        double e_at = 0.0, e_between = 0.0;
        for (size_t m = 0; m < tm.impulse.size(); ++m) {
            const double frame = 100.0 - 48.0 + static_cast<double>(m) / 4.0;  // origin 100 (the peak), 48 before it
            const double v = tm.impulse[m] / (48000.0 * 2.0);                     // the measured scale, ratio out
            if (m % 4 == 0) {
                const size_t idx = static_cast<size_t>(static_cast<int64_t>(frame) - gp.first_frame);
                e_at = std::max(e_at, std::fabs(v - static_cast<double>(gp.samples[idx])));
            } else {
                e_between = std::max(e_between, std::fabs(v - pulse(frame)));
            }
        }
        check_num("measured, padded: every 4th point is a measured sample", e_at, 0.0, 1e-12);
        check_num("measured, padded: points between follow the pulse (float samples)", e_between, 0.0, 1e-6);
        check_num("measured, padded: steady state, the pulse's sum times the ratio", tm.steady_state,
                  2.0 * sigma * std::sqrt(3.14159265358979323846), 1e-5);
        mq.oversample = 1;
        const FraTimeResult t1m = fra_time_from_impulse(gp, mq);
        check_num("measured, oversample 1: the window's 145 samples", static_cast<double>(t1m.impulse.size()), 145.0,
                  0.0);
        double e1 = 0.0;
        for (size_t i = 0; i < t1m.impulse.size() && 4 * i < tm.impulse.size(); ++i)
            e1 = std::max(e1, std::fabs(t1m.impulse[i] - tm.impulse[4 * i]));
        check_num("measured, oversample 1: every 4th padded point (of the scale)", e1 / (48000.0 * 2.0), 0.0, 1e-12);
    }

    // time_response action via fra_handle (both mode=ifft and mode=pz).
'''),
        (r'''        check_bool("fra_handle time_response pz ok",
                   !g_sent.empty() && g_sent.back().second.find("\"type\":\"fra_time\"") != std::string::npos &&
                       g_sent.back().second.find("\"ok\":true") != std::string::npos &&
                       g_sent.back().second.find("\"id\":\"t2\"") != std::string::npos,
                   true);
    }
''',
         r'''        check_bool("fra_handle time_response pz ok",
                   !g_sent.empty() && g_sent.back().second.find("\"type\":\"fra_time\"") != std::string::npos &&
                       g_sent.back().second.find("\"ok\":true") != std::string::npos &&
                       g_sent.back().second.find("\"id\":\"t2\"") != std::string::npos,
                   true);

        // mode=measured (Section 180.3, way (a)): the impulse of run 7, which the gateway keeps; another run refused
        g_sent.clear();
        handle_json(R"({"type":"fra","action":"time_response","id":"t3","mode":"measured","run":7,"at_peak":true,"pre_ms":1,"post_ms":10,"ratio":1})");
        check_bool("fra_handle time_response measured ok, padded four times",
                   !g_sent.empty() && g_sent.back().second.find("\"mode\":\"measured\"") != std::string::npos &&
                       g_sent.back().second.find("\"ok\":true") != std::string::npos &&
                       g_sent.back().second.find("\"id\":\"t3\"") != std::string::npos &&
                       g_sent.back().second.find("\"oversample\":4") != std::string::npos,
                   true);
        g_sent.clear();
        handle_json(R"({"type":"fra","action":"time_response","id":"t4","mode":"measured","run":999,"pre_ms":1,"post_ms":10})");
        check_bool("fra_handle time_response measured of another run refused",
                   !g_sent.empty() && g_sent.back().second.find("\"ok\":false") != std::string::npos &&
                       g_sent.back().second.find("no longer available") != std::string::npos,
                   true);
    }
'''),
        (r'''        check_bool("fra_handle time_response ifft ok",
                   !g_sent.empty() && g_sent.back().second.find("\"type\":\"fra_time\"") != std::string::npos &&
                       g_sent.back().second.find("\"ok\":true") != std::string::npos &&
                       g_sent.back().second.find("\"id\":\"t1\"") != std::string::npos,
                   true);
''',
         r'''        check_bool("fra_handle time_response ifft ok",
                   !g_sent.empty() && g_sent.back().second.find("\"type\":\"fra_time\"") != std::string::npos &&
                       g_sent.back().second.find("\"ok\":true") != std::string::npos &&
                       g_sent.back().second.find("\"id\":\"t1\"") != std::string::npos,
                   true);
        check_bool("fra_handle time_response ifft padded four times (Section 180.2)",
                   !g_sent.empty() && g_sent.back().second.find("\"oversample\":4") != std::string::npos, true);
'''),
    ],
}


def git(root, *args):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], capture_output=True)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def with_hunks(text, path):
    """The text with this script's hunks for the path, or None when an anchor is not there exactly once."""
    for old, new in EDITS[path]:
        if text.count(old) != 1:
            print(f"   {path}: anchor found {text.count(old)} times: {old[:80]!r}")
            return None
        text = text.replace(old, new)
    return text


def main():
    root = Path(sys.argv[1]).resolve()
    write = "--write" in sys.argv[2:]
    for path in EDITS:
        old = git(root, "show", "HEAD:" + path).decode("utf-8")
        new = with_hunks(old, path)
        if new is None:
            raise SystemExit(f"{path}: HEAD's text has an anchor not there once; nothing written")
        if not write:
            print(f"{path}: HEAD's text with the hunks, {new.count(chr(10)) - old.count(chr(10))} lines added")
            continue
        target = root / path
        raw = target.read_bytes()
        crlf = b"\r\n" in raw
        text = raw.decode("utf-8").replace("\r\n", "\n")
        if text == new:
            print(f"{path}: holds the result already")
            continue
        result = new if text == old else with_hunks(text, path)
        if result is None:
            print(f"{path}: LEFT ALONE: it holds other changes and an anchor is not there once")
            continue
        target.write_bytes((result.replace("\n", "\r\n") if crlf else result).encode("utf-8"))
        print(f"{path}: written{'' if text == old else ', keeping the other changes it held'}")


if __name__ == "__main__":
    main()
