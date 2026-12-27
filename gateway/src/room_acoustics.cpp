// Room-acoustic parameters from a measured impulse response (room_acoustics.h; interfaces.md, Section 13.4;
// framework_plan.md, Section 47).
#include "room_acoustics.h"

#include <algorithm>
#include <cmath>
#include <complex>
#include <limits>

#include "filter_design.h"

namespace {

const double kPi = 3.14159265358979323846;
const double kNaN = std::numeric_limits<double>::quiet_NaN();
const double kDecayStepMs = 5.0;
// Zeros placed before the start: the backward band-pass moves each sample's band energy ahead of it, so the direct
// sound's band energy lands in them; it is counted at the start (framework_plan.md, Section 109, Eq. 445, the
// user's choices). 0.3 s leaves under 1e-9 of the energy of every octave band-pass of order 3; the slowest, 63 Hz,
// after 208 ms.
const double kZerosBeforeStartS = 0.3;
const char* kLabels[] = {"63", "125", "250", "500", "1k", "2k", "4k", "8k"};

// A 3rd-order Butterworth octave band-pass (six poles) from f1 to f2, its edges prewarped for the bilinear transform.
std::vector<Biquad> octave_sos(double f1, double f2, double fs) {
    const double w1 = 2.0 * fs * std::tan(kPi * f1 / fs), w2 = 2.0 * fs * std::tan(kPi * f2 / fs);
    return zpk2sos(bilinear_zpk(lp2bp_zpk(buttap(3), std::sqrt(w1 * w2), w2 - w1), fs));
}

struct Line {
    double a = kNaN, b = kNaN, r = kNaN;  // y = a + b t; correlation coefficient
};

Line fit(const std::vector<double>& t, const std::vector<double>& y, size_t i0, size_t i1) {
    Line l;
    const size_t n = i1 > i0 ? i1 - i0 : 0;
    if (n < 3) return l;
    double st = 0, sy = 0;
    for (size_t i = i0; i < i1; ++i) {
        st += t[i];
        sy += y[i];
    }
    const double mt = st / n, my = sy / n;
    double stt = 0, sty = 0, syy = 0;
    for (size_t i = i0; i < i1; ++i) {
        stt += (t[i] - mt) * (t[i] - mt);
        sty += (t[i] - mt) * (y[i] - my);
        syy += (y[i] - my) * (y[i] - my);
    }
    if (!(stt > 0)) return l;
    l.b = sty / stt;
    l.a = my - l.b * mt;
    l.r = syy > 0 ? sty / std::sqrt(stt * syy) : kNaN;
    return l;
}

// The squared response averaged over intervals of `len` samples: levels (dB) at the intervals' centres (s).
void envelope(const std::vector<double>& e, size_t len, double fs, std::vector<double>* t, std::vector<double>* db) {
    t->clear();
    db->clear();
    for (size_t i = 0; i + len <= e.size(); i += len) {
        double s = 0.0;
        for (size_t j = i; j < i + len; ++j) s += e[j];
        t->push_back((static_cast<double>(i) + 0.5 * static_cast<double>(len)) / fs);
        db->push_back(10.0 * std::log10(std::max(s / static_cast<double>(len), 1e-300)));
    }
}

double mean_from(const std::vector<double>& e, size_t from) {
    if (from >= e.size()) return kNaN;
    double s = 0.0;
    for (size_t i = from; i < e.size(); ++i) s += e[i];
    return s / static_cast<double>(e.size() - from);
}

struct Lundeby {
    size_t crossing = 0;      // the truncation point (samples from the start)
    double compensation = 0;  // the energy past it, from the late decay's line (sum of e)
    double moment = 0;        // its first moment (sum of t e, t in s)
    double noise_db = kNaN;   // the noise's mean square (dB)
    double start_db = kNaN;   // the envelope's highest level (dB)
    bool reached = false;     // the decay reached the noise inside the response
};

// Lundeby noise-floor and truncation-point estimator (A. Lundeby, T. E. Vigran, H. Bietz & M. Vorlander,
// "Uncertainties of Measurements in Room Acoustics", Acustica 81(4), 344-355, 1995; framework_plan.md, Section 47):
// estimates the background noise floor from the tail's last tenth, fits a decay line from the peak down to 10 dB above
// the noise to locate the initial crossing, then refines up to 5 times using averaging windows of 1/5 the time to fall
// 10 dB, noise averaged starting 10 dB below the crossing (at least the last tenth), and late decay fitted over
// 5..25 dB above the noise until the crossing shifts by less than one window. Beyond the crossing, the truncated tail
// energy and its first time moment are compensated analytically from the fitted exponential decay.
// Open-source counterpart: pyrato `intersection_time_lundeby`
// (https://github.com/pyfar/pyrato/blob/main/pyrato/edc.py), the same steps with other settings: a first window of
// 30 ms (or 800/f + 10 ms per band) against 10 ms here, the first fit ending at the last block above the noise + 10 dB
// (here the first block below it), the late fit from 30 to 10 dB above the noise (here 25 to 5 dB), and a stop when
// the crossing moves by less than 10 ms, after at most 30 passes (here less than one window, at most 5 passes).
Lundeby lundeby(const std::vector<double>& e, double fs, double bandwidth_hz) {
    Lundeby L;
    const size_t n = e.size();
    L.crossing = n;
    if (n < 64) return L;
    std::vector<double> t, db;
    size_t len = std::max<size_t>(1, static_cast<size_t>(std::llround(0.010 * fs)));
    envelope(e, len, fs, &t, &db);
    if (db.size() < 4) return L;
    const size_t kmax = static_cast<size_t>(std::max_element(db.begin(), db.end()) - db.begin());
    L.start_db = db[kmax];
    double noise = mean_from(e, n - std::max<size_t>(len, n / 10));
    double ndb = 10.0 * std::log10(std::max(noise, 1e-300));
    size_t kend = kmax;
    while (kend < db.size() && db[kend] > ndb + 10.0) ++kend;
    Line line = fit(t, db, kmax, kend);
    if (!(line.b < 0)) {
        L.noise_db = ndb;
        return L;
    }
    double tc = (ndb - line.a) / line.b;
    for (int it = 0; it < 5; ++it) {
        len = std::max<size_t>(1, static_cast<size_t>(std::llround(fs * (10.0 / -line.b) / 5.0)));
        envelope(e, len, fs, &t, &db);
        if (db.size() < 4) break;
        const double t_noise = (ndb - 10.0 - line.a) / line.b;  // the line 10 dB below the noise
        size_t from = static_cast<size_t>(std::max(0.0, t_noise * fs));
        from = std::min(from, n - std::max<size_t>(len, n / 10));
        noise = mean_from(e, from);
        ndb = 10.0 * std::log10(std::max(noise, 1e-300));
        const size_t kpk = static_cast<size_t>(std::max_element(db.begin(), db.end()) - db.begin());
        size_t k0 = kpk, k1;
        while (k0 < db.size() && db[k0] > ndb + 25.0) ++k0;
        k1 = k0;
        while (k1 < db.size() && db[k1] > ndb + 5.0) ++k1;
        const Line late = fit(t, db, k0, k1);
        if (!(late.b < 0)) break;
        line = late;
        const double tc_new = (ndb - line.a) / line.b;
        const bool settled = std::fabs(tc_new - tc) * fs < static_cast<double>(len);
        tc = tc_new;
        if (settled) break;
    }
    L.noise_db = ndb;
    if (tc * fs < static_cast<double>(n) && tc > 0) {
        L.crossing = static_cast<size_t>(tc * fs);
        L.reached = true;
    }
    // A record that ends while the response still decays gives a "noise" that is the decay itself: then the last
    // tenth's first half stands above its second by more than 1 dB and by more than three standard deviations of the
    // difference of the two halves' mean squares. A mean of squared noise of bandwidth B over a time T_h scatters by
    // 4.34 / sqrt(B T_h) dB (B at most fs/2), the difference of two by sqrt(2) times that (Section 47). Only a note:
    // the truncation and the compensation stay as found.
    {
        const size_t from = n - std::max<size_t>(2, n / 10), mid = from + (n - from) / 2;
        double first = 0, second = 0;
        for (size_t i = from; i < mid; ++i) first += e[i];
        for (size_t i = mid; i < n; ++i) second += e[i];
        first /= static_cast<double>(std::max<size_t>(1, mid - from));
        second /= static_cast<double>(std::max<size_t>(1, n - mid));
        const double half_s = static_cast<double>(n - from) / 2.0 / fs;
        const double bt = std::max(1.0, std::min(bandwidth_hz, fs / 2.0) * half_s);
        const double drop = second > 0 && first > 0 ? 10.0 * std::log10(first / second) : 0.0;
        if (drop > std::max(1.0, 3.0 * std::sqrt(2.0) * 4.34 / std::sqrt(bt))) L.reached = false;
    }
    // the exponential past the crossing: e(t) = 10^((a + b t)/10), k = -b ln 10 / 10 per second
    const double k = -line.b * std::log(10.0) / 10.0;
    if (k > 0) {
        const double tcs = static_cast<double>(L.crossing) / fs;
        const double ec = std::pow(10.0, (line.a + line.b * tcs) / 10.0);
        L.compensation = fs * ec / k;
        L.moment = L.compensation * (tcs + 1.0 / k);
    }
    return L;
}

// A fit to the decay curve between `top` and `bottom` dB (ISO 3382-1: EDT 0 to -10, T20 -5 to -25, T30 -5 to -35):
// the time to fall 60 dB, NaN if the curve does not reach `bottom` before the truncation.
double decay_time(const std::vector<double>& t, const std::vector<double>& d, double top, double bottom, double* r) {
    size_t i0 = 0;
    while (i0 < d.size() && d[i0] > top) ++i0;
    size_t i1 = i0;
    while (i1 < d.size() && d[i1] > bottom) ++i1;
    *r = kNaN;
    if (i1 >= d.size()) return kNaN;
    const Line l = fit(t, d, i0, i1 + 1);
    *r = l.r;
    return l.b < 0 ? -60.0 / l.b : kNaN;
}

std::string join_note(const std::string& a, const std::string& b) { return a.empty() ? b : a + "; " + b; }

}  // namespace

RoomBand room_band(const std::vector<double>& e, double fs, double bandwidth_hz, double decay_step_ms) {
    RoomBand b;
    b.edt_s = b.t20_s = b.t30_s = b.r_edt = b.r_t20 = b.r_t30 = b.curvature_pct = kNaN;
    b.c50_db = b.c80_db = b.d50 = b.ts_ms = b.inr_db = b.crossing_ms = kNaN;
    if (e.size() < 64 || !(fs > 0)) {
        b.note = "too short to analyse";
        return b;
    }
    const Lundeby L = lundeby(e, fs, bandwidth_hz);
    b.inr_db = L.start_db - L.noise_db;
    b.crossing_ms = 1000.0 * static_cast<double>(L.crossing) / fs;
    if (!L.reached) b.note = "the decay does not reach the noise inside the record";
    // Schroeder's backward energy integration (M. R. Schroeder, "New Method of Measuring Reverberation Time",
    // J. Acoust. Soc. Am. 37(3), 409-412, 1965, doi:10.1121/1.1909343; ISO 3382-1:2009):
    // E(t) = int_t^{t_cross} h^2(u) du + E_tail_comp, where E_tail_comp is Lundeby's analytical tail integral.
    // Open-source counterparts (https://github.com/pyfar/pyrato/blob/main/pyrato/edc.py): this compensated curve is
    // pyrato's `energy_decay_curve_lundeby`, whose correction p_i^2 T_late fs / (6 ln 10) is L.compensation, the line
    // meeting the noise at the crossing; pyrato's `energy_decay_curve_truncation` truncates at the crossing without the
    // compensation. pyroomacoustics `measure_rt60`
    // (https://github.com/LCAV/pyroomacoustics/blob/master/pyroomacoustics/experimental/rt60.py) integrates the whole
    // record, with neither truncation nor compensation.
    const size_t nc = std::max<size_t>(1, std::min(L.crossing, e.size()));
    std::vector<double> E(nc);
    double acc = L.compensation;
    for (size_t i = nc; i-- > 0;) {
        acc += e[i];
        E[i] = acc;
    }
    const double e0 = E[0];
    if (!(e0 > 0)) {
        b.note = "no energy";
        return b;
    }
    std::vector<double> t(nc), d(nc);
    for (size_t i = 0; i < nc; ++i) {
        t[i] = static_cast<double>(i) / fs;
        d[i] = 10.0 * std::log10(std::max(E[i] / e0, 1e-300));
    }
    // dynamic range: the bottom of each evaluation range at least 10 dB above the noise (Section 47)
    double r;
    const double edt = decay_time(t, d, 0.0, -10.0, &r);
    if (b.inr_db >= 20.0) { b.edt_s = edt; b.r_edt = r; } else b.note = join_note(b.note, "INR under 20 dB: no EDT");
    const double t20 = decay_time(t, d, -5.0, -25.0, &r);
    if (b.inr_db >= 35.0) { b.t20_s = t20; b.r_t20 = r; } else b.note = join_note(b.note, "INR under 35 dB: no T20");
    const double t30 = decay_time(t, d, -5.0, -35.0, &r);
    if (b.inr_db >= 45.0) { b.t30_s = t30; b.r_t30 = r; } else b.note = join_note(b.note, "INR under 45 dB: no T30");
    if (std::isfinite(b.t20_s) && std::isfinite(b.t30_s)) b.curvature_pct = 100.0 * (b.t30_s / b.t20_s - 1.0);
    // clarity, definition and centre time from the energy, the compensation included
    const size_t n50 = std::min(nc, static_cast<size_t>(std::llround(0.050 * fs)));
    const size_t n80 = std::min(nc, static_cast<size_t>(std::llround(0.080 * fs)));
    double total = L.compensation, early50 = 0, early80 = 0, moment = L.moment;
    for (size_t i = 0; i < nc; ++i) {
        total += e[i];
        moment += t[i] * e[i];
        if (i < n50) early50 += e[i];
        if (i < n80) early80 += e[i];
    }
    if (total > 0.0) {
        if (early50 > 0.0 && total > early50) b.c50_db = 10.0 * std::log10(early50 / (total - early50));
        if (early80 > 0.0 && total > early80) b.c80_db = 10.0 * std::log10(early80 / (total - early80));
        b.d50 = early50 / total;
        b.ts_ms = 1000.0 * moment / total;
    }
    const double step = std::max(1.0, decay_step_ms * fs / 1000.0);
    for (double x = 0.0; x < static_cast<double>(nc); x += step) b.decay_db.push_back(d[static_cast<size_t>(x)]);
    return b;
}

RoomResult room_acoustics(const FraImpulse& imp) {
    RoomResult R;
    if (imp.partial || imp.samples.empty() || imp.sample_rate <= 0) return R;
    const double fs = static_cast<double>(imp.sample_rate);
    R.ok = true;
    R.run = imp.run;
    R.sample_rate = imp.sample_rate;
    R.decay_step_ms = kDecayStepMs;
    // the start (ISO 3382-1): the first sample within 0.1 s before the peak that reaches 20 dB below it
    const int64_t end_avail = imp.first_frame + static_cast<int64_t>(imp.samples.size());
    const auto at = [&](int64_t f) { return static_cast<double>(imp.samples[static_cast<size_t>(f - imp.first_frame)]); };
    int64_t peak_frame = imp.peak_frame;
    if (peak_frame < imp.first_frame || peak_frame >= end_avail) {
        peak_frame = imp.first_frame;
        double best = 0.0;
        for (int64_t f = imp.first_frame; f < end_avail; ++f) {
            const double v = std::fabs(at(f));
            if (v > best) {
                best = v;
                peak_frame = f;
            }
        }
    }
    const double peak = std::fabs(at(peak_frame));
    if (!(peak > 0.0)) {
        R.message = "No room parameters: the impulse response is zero.";
        return R;
    }
    int64_t start = peak_frame;
    const int64_t look = std::max<int64_t>(imp.first_frame, peak_frame - static_cast<int64_t>(0.1 * fs));
    for (int64_t f = look; f <= peak_frame; ++f)
        if (std::fabs(at(f)) >= 0.1 * peak) {
            start = f;
            break;
        }
    // the end: a sweep's response is covered at every frequency up to the tail's end after the origin (Section 46)
    int64_t end = std::min(imp.end_frame, end_avail);
    if ((imp.excitation == 0 || imp.excitation == 1) && imp.tail_s > 0)
        end = std::min(end, static_cast<int64_t>(std::llround(imp.tail_s * fs)));
    R.start_ms = 1000.0 * static_cast<double>(start) / fs;
    R.end_ms = 1000.0 * static_cast<double>(end) / fs;
    if (end - start < static_cast<int64_t>(0.05 * fs)) {
        R.message = "No room parameters: less than 50 ms of response after its start.";
        return R;
    }
    const size_t n = static_cast<size_t>(end - start);
    std::vector<double> x(n);
    for (size_t i = 0; i < n; ++i) x[i] = at(start + static_cast<int64_t>(i));
    // the band measured; an external trigger states none
    double lo = imp.low_hz, hi = imp.high_hz;
    if (!(lo > 0) || !(hi > lo)) {
        lo = 20.0;
        hi = 0.45 * fs;
    }
    hi = std::min(hi, 0.45 * fs);
    std::vector<double> e(n);
    for (size_t i = 0; i < n; ++i) e[i] = x[i] * x[i];
    RoomBand bb = room_band(e, fs, hi - lo, kDecayStepMs);
    bb.label = "broadband";
    bb.low_hz = lo;
    bb.high_hz = hi;
    R.bands.push_back(bb);
    // octave bands with base-10 midbands 1000 x 10^(0.3 m), edges at 10^(+-0.15), inside the band measured, each
    // filtered on the time-reversed response so that the filter's own decay falls before the start; rev[n .. np) stay
    // zero, the silence before the start, and the band energy the filter moves into it is the direct sound's, added to
    // the start's sample (Section 109)
    const size_t np = n + static_cast<size_t>(std::ceil(kZerosBeforeStartS * fs));
    std::vector<double> rev(np, 0.0), y(np);
    for (int m = -4; m <= 3; ++m) {
        const double fm = 1000.0 * std::pow(10.0, 0.3 * m);
        const double f1 = fm * std::pow(10.0, -0.15), f2 = fm * std::pow(10.0, 0.15);
        if (f1 < lo || f2 > hi) continue;
        const std::vector<Biquad> sos = octave_sos(f1, f2, fs);
        for (size_t i = 0; i < n; ++i) rev[i] = x[n - 1 - i];
        sosfilt(sos, rev.data(), np, y.data(), nullptr);
        for (size_t i = 0; i < n; ++i) e[i] = y[n - 1 - i] * y[n - 1 - i];
        double before = 0.0;
        for (size_t i = n; i < np; ++i) before += y[i] * y[i];
        e[0] += before;
        RoomBand b = room_band(e, fs, f2 - f1, kDecayStepMs);
        b.label = kLabels[m + 4];
        b.centre_hz = fm;
        b.low_hz = f1;
        b.high_hz = f2;
        // ISO 3382-2 (time-reversed filtering): the band's width times the reverberation time at least 4 (Section 47)
        const double T = std::isfinite(b.t20_s) ? b.t20_s : b.edt_s;
        if (std::isfinite(T) && (f2 - f1) * T < 4.0)
            b.note = join_note(b.note, "bandwidth times T under 4: the filter shortens the decay");
        R.bands.push_back(std::move(b));
    }
    if (R.bands.size() == 1) R.message = "No octave band lies inside the band measured; widen the sweep's band.";
    return R;
}

yyjson_mut_val* room_acoustics_json(yyjson_mut_doc* d, const RoomResult& r) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "fra_room");
    jset_int(d, o, "run", static_cast<int64_t>(r.run));
    jset_int(d, o, "sample_rate", r.sample_rate);
    jset_num(d, o, "start_ms", r.start_ms);
    jset_num(d, o, "end_ms", r.end_ms);
    jset_num(d, o, "decay_step_ms", r.decay_step_ms);
    yyjson_mut_val* bands = yyjson_mut_arr(d);
    for (const RoomBand& b : r.bands) {
        yyjson_mut_val* e = yyjson_mut_obj(d);
        jset_str(d, e, "label", b.label);
        jset_num(d, e, "centre_hz", b.centre_hz);
        jset_num(d, e, "low_hz", b.low_hz);
        jset_num(d, e, "high_hz", b.high_hz);
        jset_num_or_null(d, e, "edt_s", b.edt_s);
        jset_num_or_null(d, e, "t20_s", b.t20_s);
        jset_num_or_null(d, e, "t30_s", b.t30_s);
        jset_num_or_null(d, e, "r_edt", b.r_edt);
        jset_num_or_null(d, e, "r_t20", b.r_t20);
        jset_num_or_null(d, e, "r_t30", b.r_t30);
        jset_num_or_null(d, e, "curvature_pct", b.curvature_pct);
        jset_num_or_null(d, e, "c50_db", b.c50_db);
        jset_num_or_null(d, e, "c80_db", b.c80_db);
        jset_num_or_null(d, e, "d50", b.d50);
        jset_num_or_null(d, e, "ts_ms", b.ts_ms);
        jset_num_or_null(d, e, "inr_db", b.inr_db);
        jset_num_or_null(d, e, "crossing_ms", b.crossing_ms);
        jset_str(d, e, "note", b.note);
        yyjson_mut_val* dc = yyjson_mut_arr(d);
        for (double v : b.decay_db) yyjson_mut_arr_append(dc, yyjson_mut_real(d, std::round(v * 100.0) / 100.0));
        jset_val(d, e, "decay_db", dc);
        yyjson_mut_arr_append(bands, e);
    }
    jset_val(d, o, "bands", bands);
    jset_str(d, o, "message", r.message);
    return o;
}
