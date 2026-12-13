"""Gateway part of the low-hanging analyser features (framework_plan.md, Section 51): the cross row's correlation forms
in the spectrum's settings and the delay read from the correlation's peak in the readout; the rejection of clipped
segments as a setting, bit 17 of the spectrum command, and its count in the readout; the scope's pulse measurements
(state levels, rise and fall time, overshoot, width, duty cycle); the spectrum CSV without a correlation row and a
"correlation" trace of its own. Each replacement must match once; prints each file changed.
Run from the repository root:  python gateway_correlation_pulse.py
"""
from pathlib import Path


def edit(path, pairs):
    p = Path(path)
    t = p.read_text(encoding="utf-8")
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{path}: expected one of {old[:70]!r}, found {n}")
        t = t.replace(old, new)
    p.write_text(t, encoding="utf-8", newline="")
    print("changed", path)


def edit_all(path, old, new, count):
    p = Path(path)
    t = p.read_text(encoding="utf-8")
    n = t.count(old)
    if n != count:
        raise SystemExit(f"{path}: expected {count} of {old!r}, found {n}")
    p.write_text(t.replace(old, new), encoding="utf-8", newline="")
    print("changed", path, f"({count} places)")


edit("gateway/src/processing.cpp", [
    ('const char* const kCrossKinds[3] = {"off", "magnitude", "real"};',
     '// the cross row\'s forms; the two correlations are the engine\'s only (Section 51): the gateway\'s own spectrum, for an\n'
     '// engine without a results mapping, treats them as off\n'
     'const char* const kCrossKinds[5] = {"off", "magnitude", "real", "correlation", "correlation_phat"};'),
])
edit("gateway/src/processing.h", [
    ("extern const char* const kCrossKinds[3];    // off, magnitude, real",
     "extern const char* const kCrossKinds[5];    // off, magnitude, real, correlation, correlation_phat"),
])
edit_all("gateway/src/main_page.cpp", "kCrossKinds, 3,", "kCrossKinds, 5,", 2)
edit_all("gateway/src/main_page.cpp", "kCrossKinds, 3)", "kCrossKinds, 5)", 1)
edit("gateway/src/main_page.cpp", [
    ("""    const int64_t avg = std::max(0, index_of(kAverageModes, 4, jstr(c, "average", "none"))) |
                        (jbool(c, "triggered", false) ? (1 << 16) : 0);""",
     """    const int64_t avg = std::max(0, index_of(kAverageModes, 4, jstr(c, "average", "none"))) |
                        (jbool(c, "triggered", false) ? (1 << 16) : 0) |
                        (jbool(c, "reject_overload", false) ? (1 << 17) : 0);  // Section 51"""),
    ("""                       jnum(c, "seconds", 1.0), index_of(kCrossKinds, 5, jstr(c, "cross", "off")), has_pair, pa, pb,""",
     """                       jnum(c, "seconds", 1.0), std::min(index_of(kCrossKinds, 5, jstr(c, "cross", "off")), 2), has_pair, pa, pb,"""),
    ("""    jset_str(d, c, "cross", kCrossKinds[sp->cross]);""",
     """    // the engine's correlation forms stay as set; the gateway's own spectrum computes no correlation (Section 51)
    if (index_of(kCrossKinds, 5, jstr(c, "cross", "off")) < 3) jset_str(d, c, "cross", kCrossKinds[sp->cross]);"""),
    ("""    bool triggered;
};""", """    bool triggered;
    bool reject_overload;
};"""),
    ("""    k.triggered = jbool(c, "triggered", false);
    return k;""", """    k.triggered = jbool(c, "triggered", false);
    k.reject_overload = jbool(c, "reject_overload", false);
    return k;"""),
    ("""    if (mhas(m, "triggered")) jset_bool(d, c, "triggered", mbool(m, "triggered", false));""",
     """    if (mhas(m, "triggered")) jset_bool(d, c, "triggered", mbool(m, "triggered", false));
    if (mhas(m, "reject_overload")) jset_bool(d, c, "reject_overload", mbool(m, "reject_overload", false));"""),
    ("""now.pair_a != before.pair_a || now.pair_b != before.pair_b || now.triggered != before.triggered;""",
     """now.pair_a != before.pair_a || now.pair_b != before.pair_b || now.triggered != before.triggered ||
                         now.reject_overload != before.reject_overload;"""),
    ("""        jset_num(d, o, "equivalent_segments", h.equivalent_segments);
        // the hold as the page set it""",
     """        jset_num(d, o, "equivalent_segments", h.equivalent_segments);
        jset_int(d, o, "rejected", static_cast<int64_t>(h.rejected_segments));  // clipped segments left out (Section 51)
        // the correlation form's delay: the peak's lag to a fraction of a frame, its height (Section 51)
        if ((h.flags & RESF_CROSS) && (h.cross_form == 3 || h.cross_form == 4) && h.channels >= 1) {
            const MeasCorrelation mc = meas_correlation_peak(g_spec_res.f32() + static_cast<size_t>(h.channels - 1) * h.points,
                                                             h.points, h.nfft / 4, h.sample_rate);
            yyjson_mut_val* co = yyjson_mut_obj(d);
            jset_str(d, co, "form", kCrossKinds[h.cross_form]);
            jset_num_or_null(d, co, "lag_frames", mc.valid ? mc.lag_frames : kNaN);
            jset_num_or_null(d, co, "delay_s", mc.valid ? mc.delay_s : kNaN);
            jset_num_or_null(d, co, "peak", mc.valid ? mc.peak : kNaN);
            jset_int(d, co, "a", h.cross_a);
            jset_int(d, co, "b", h.cross_b);
            jset_val(d, o, "correlation", co);
        }
        // the hold as the page set it"""),
])
p = Path("gateway/src/state_defaults.inc")
t = p.read_text(encoding="utf-8")
old = '"seconds":1.0,"triggered":false,"window":"flattop"}'
if t.count(old) != 1:
    raise SystemExit("state_defaults: the spectrum's defaults not found once")
p.write_text(t.replace(old, '"reject_overload":false,"seconds":1.0,"triggered":false,"window":"flattop"}'),
             encoding="utf-8", newline="")
print("changed gateway/src/state_defaults.inc")

edit("gateway/src/measure.h", [
    ("""struct MeasWaveform {
    double mean, rms, ac_rms, max, min, pp, crest, rms_dbfs, freq_hz;
};""", """struct MeasWaveform {
    double mean, rms, ac_rms, max, min, pp, crest, rms_dbfs, freq_hz;
    // pulse measurements (Section 51; IEEE 181's state levels): the low and high levels, the first rising and falling
    // edges' 10 to 90 % times (s), the overshoot above the high level (% of the step), the width at 50 % of the step
    // from the first rising crossing to the next falling one (s), and that width over the period from freq_hz (%); NaN
    // where the trace holds no such edge
    double low, high, rise_s, fall_s, overshoot_pct, width_s, duty_pct;
};

// The peak of a correlation against lag (values r[0 .. n-1], value i at lag i - center frames): its lag to a fraction
// of a frame by a parabola through the largest value and its neighbours, the delay lag / fs, and the parabola's height
// (Section 51).
struct MeasCorrelation {
    bool valid;
    double lag_frames, delay_s, peak;
};
MeasCorrelation meas_correlation_peak(const float* r, uint32_t n, uint32_t center, double fs);"""),
])
edit("gateway/src/measure.cpp", [
    ("""        w.freq_hz = meas_crossing_frequency(y.data(), frames, fs, hint);
    }
    return out;
}""", """        w.freq_hz = meas_crossing_frequency(y.data(), frames, fs, hint);
        meas_pulse(y.data(), frames, fs, &w);
    }
    return out;
}

MeasCorrelation meas_correlation_peak(const float* r, uint32_t n, uint32_t center, double fs) {
    MeasCorrelation m = {false, kNaN, kNaN, kNaN};
    if (r == nullptr || n < 3 || !(fs > 0)) return m;
    uint32_t i = 0;
    for (uint32_t k = 1; k < n; ++k)
        if (r[k] > r[i]) i = k;
    if (!(r[i] > 0.0f)) return m;
    double delta = 0.0, peak = r[i];
    if (i > 0 && i + 1 < n) {
        const double a = r[i - 1], b = r[i], c = r[i + 1], den = a - 2.0 * b + c;
        if (den < 0.0) {
            delta = 0.5 * (a - c) / den;
            peak = b - 0.25 * (a - c) * delta;
        }
    }
    m.valid = true;
    m.lag_frames = static_cast<double>(i) - static_cast<double>(center) + delta;
    m.delay_s = m.lag_frames / fs;
    m.peak = peak;
    return m;
}"""),
    ("""std::vector<MeasWaveform> meas_waveform(const float* x, uint64_t frames, uint32_t channels, double fs,
                                        const double* hints, uint32_t n_hints) {""",
     """// The pulse measurements of one channel's trace y (Section 51), written into w (freq_hz already set). The state
// levels are IEEE 181's: the modes of the lower and upper halves of a 100-bin histogram of the trace. The edges are the
// first rising crossing of 10 % of the step followed by 90 %, and the first falling one of 90 % followed by 10 %, each
// interpolated between frames; the width runs from the first rising crossing of 50 % to the next falling one.
static void meas_pulse(const double* y, uint64_t n, double fs, MeasWaveform* w) {
    w->low = w->high = w->rise_s = w->fall_s = w->overshoot_pct = w->width_s = w->duty_pct = kNaN;
    if (n < 8 || !(w->pp > 0.0) || !(fs > 0)) return;
    const int bins = 100;
    std::vector<uint64_t> hist(bins, 0);
    for (uint64_t i = 0; i < n; ++i) {
        int b = static_cast<int>((y[i] - w->min) / w->pp * bins);
        hist[static_cast<size_t>(std::min(std::max(b, 0), bins - 1))]++;
    }
    int lo = 0, hi = bins / 2;
    for (int b = 0; b < bins / 2; ++b) if (hist[b] > hist[lo]) lo = b;
    for (int b = bins / 2; b < bins; ++b) if (hist[b] > hist[hi]) hi = b;
    const double low = w->min + (lo + 0.5) * w->pp / bins, high = w->min + (hi + 0.5) * w->pp / bins;
    w->low = low;
    w->high = high;
    const double step = high - low;
    if (!(step > 0.1 * w->pp)) return;  // no two states: not a pulse
    const auto level = [&](double frac) { return low + frac * step; };
    // the time (frames, fractional) of the first crossing of level v in direction up (or down) at or after frame from
    const auto cross = [&](double v, bool up, double from) -> double {
        for (uint64_t i = static_cast<uint64_t>(std::max(from, 0.0)); i + 1 < n; ++i) {
            const bool hit = up ? (y[i] < v && y[i + 1] >= v) : (y[i] > v && y[i + 1] <= v);
            if (hit) return static_cast<double>(i) + (v - y[i]) / (y[i + 1] - y[i]);
        }
        return -1.0;
    };
    const double r10 = cross(level(0.1), true, 0.0);
    const double r90 = r10 >= 0 ? cross(level(0.9), true, r10) : -1.0;
    if (r90 >= 0) w->rise_s = (r90 - r10) / fs;
    const double f90 = cross(level(0.9), false, 0.0);
    const double f10 = f90 >= 0 ? cross(level(0.1), false, f90) : -1.0;
    if (f10 >= 0) w->fall_s = (f10 - f90) / fs;
    w->overshoot_pct = std::max(0.0, (w->max - high) / step * 100.0);
    const double up50 = cross(level(0.5), true, 0.0);
    const double down50 = up50 >= 0 ? cross(level(0.5), false, up50) : -1.0;
    if (down50 >= 0) {
        w->width_s = (down50 - up50) / fs;
        if (w->freq_hz > 0.0) w->duty_pct = w->width_s * w->freq_hz * 100.0;
    }
}

std::vector<MeasWaveform> meas_waveform(const float* x, uint64_t frames, uint32_t channels, double fs,
                                        const double* hints, uint32_t n_hints) {"""),
    ("""    jset_num_or_null(d, o, "freq_hz", m->freq_hz);
    return o;
}""", """    jset_num_or_null(d, o, "freq_hz", m->freq_hz);
    jset_num_or_null(d, o, "low", m->low);
    jset_num_or_null(d, o, "high", m->high);
    jset_num_or_null(d, o, "rise_s", m->rise_s);
    jset_num_or_null(d, o, "fall_s", m->fall_s);
    jset_num_or_null(d, o, "overshoot_pct", m->overshoot_pct);
    jset_num_or_null(d, o, "width_s", m->width_s);
    jset_num_or_null(d, o, "duty_pct", m->duty_pct);
    return o;
}"""),
])

edit("gateway/src/files.cpp", [
    ("""                                         "cross", "pair", "hold", "triggered"}, "");""",
     """                                         "cross", "pair", "hold", "triggered", "reject_overload"}, "");"""),
    ("""    const bool cross = (h.flags & RESF_CROSS) != 0;
    *t = trace_new(TRACE_FREQUENCY);""",
     """    // a correlation row is against lag, not frequency: it is a trace of its own (trace_correlation, Section 51)
    const bool correlation = (h.flags & RESF_CROSS) != 0 && (h.cross_form == 3 || h.cross_form == 4);
    const bool cross = (h.flags & RESF_CROSS) != 0 && !correlation;
    *t = trace_new(TRACE_FREQUENCY);"""),
    ("""    t->values.assign(h.channels, std::vector<double>(n));
    for (uint32_t c = 0; c < h.channels; ++c)
        for (size_t i = 0; i < n && c * n + i < have; ++i) t->values[c][i] = r->f32()[c * n + i];
    const uint32_t plain = h.channels > (cross ? 1u : 0u) ? h.channels - (cross ? 1u : 0u) : 0u;""",
     """    const uint32_t rows = correlation ? h.channels - 1 : h.channels;
    t->values.assign(rows, std::vector<double>(n));
    for (uint32_t c = 0; c < rows; ++c)
        for (size_t i = 0; i < n && c * n + i < have; ++i) t->values[c][i] = r->f32()[c * n + i];
    const uint32_t plain = rows > (cross ? 1u : 0u) ? rows - (cross ? 1u : 0u) : 0u;"""),
    ("""                                 {"pp", "peak to peak", "FS"}, {"crest", "crest factor", ""},
                                 {"freq_hz", "frequency", "Hz"}};""",
     """                                 {"pp", "peak to peak", "FS"}, {"crest", "crest factor", ""},
                                 {"freq_hz", "frequency", "Hz"}, {"low", "low level", "FS"},
                                 {"high", "high level", "FS"}, {"rise_s", "rise time, 10 to 90 %", "s"},
                                 {"fall_s", "fall time, 90 to 10 %", "s"}, {"overshoot_pct", "overshoot", "%"},
                                 {"width_s", "pulse width at 50 %", "s"}, {"duty_pct", "duty cycle", "%"}};"""),
])
