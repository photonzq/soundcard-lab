r"""gateway/src/sweep_harmonics.{h,cpp}, after the live run showed the levels read through the built-in speaker and
microphone to be the measurement's noise floor (framework_plan.md, Section 43): the window w capped at 0.1 s, so that a
longer sweep lowers the floor instead of buying resolution alone; each harmonic's noise floor read from a window of the
same length at the end of the decay tail, sqrt(Pn(k f) / P1(f)), with the input filter's correction as the level's; the
THD's floor from the same harmonics; `noise_dbc` per harmonic, `thd_noise_dbc` and `noise_from_ms` in the message.
Each replacement must occur exactly once. Argument: the repository root.

    python sweepharm_noise.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: not found once: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


H = [
    ("""    std::vector<double> dbc;  // its level at each frequency (dB re the fundamental), NaN outside its range
""",
     """    std::vector<double> dbc;  // its level at each frequency (dB re the fundamental), NaN outside its range
    std::vector<double> noise_dbc;  // the noise floor of that reading (Eq. 151), NaN outside its range or without one
"""),
    ("""    std::vector<double> thd_dbc;                        // Eq. (149), NaN where no harmonic is read
""",
     """    std::vector<double> thd_dbc;                        // Eq. (149), NaN where no harmonic is read
    std::vector<double> thd_noise_dbc;                  // the THD's floor, from the same harmonics' floors
    double noise_from_ms = 0.0;                         // where the noise window starts (ms from the origin), NaN: none
"""),
]

CPP = [
    ("""const int kPointsPerOctave = 24;   // Eq. (147)
""",
     """const int kPointsPerOctave = 24;   // Eq. (147)
const double kMaxWindowS = 0.1;    // the cap on w (Eq. 146), so that a longer sweep lowers the noise floor (Eq. 151)
"""),
    ("""    // Eq. (146): one window for every response, from t_k - p to t_k + w, half-Hann tapers of p at both ends.
    const double w = 0.8 * L * std::log(static_cast<double>(K) / (K - 1)), p = w / 5.0;""",
     """    // Eq. (146): one window for every response, from t_k - p to t_k + w, half-Hann tapers of p at both ends; w at
    // most 0.1 s, since the noise in a window grows with its length while the response's energy does not (Eq. 151).
    const double w = std::min(0.8 * L * std::log(static_cast<double>(K) / (K - 1)), kMaxWindowS), p = w / 5.0;"""),
    ("""        for (size_t b = 0; b < pw.size(); ++b) pw[b] = spec[2 * b] * spec[2 * b] + spec[2 * b + 1] * spec[2 * b + 1];
    }
    fft_reald_destroy(plan);
""",
     """        for (size_t b = 0; b < pw.size(); ++b) pw[b] = spec[2 * b] * spec[2 * b] + spec[2 * b + 1] * spec[2 * b + 1];
    }
    // The noise window (Eq. 151): the last n frames of the impulse result, the end of the decay tail, where neither
    // the response nor a harmonic lies; none when it would reach back into the linear response's window.
    std::vector<double> noise;
    h.noise_from_ms = kNaN;
    const int64_t noise_start = imp.end_frame - n;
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
"""),
    ("""    std::vector<double> sum(m, 0.0);
    std::vector<int> count(m, 0);""",
     """    std::vector<double> sum(m, 0.0), noise_sum(m, 0.0);
    std::vector<int> count(m, 0);"""),
    ("""        hk.dbc.assign(m, kNaN);
        const bool present""",
     """        hk.dbc.assign(m, kNaN);
        hk.noise_dbc.assign(m, kNaN);
        const bool present"""),
    ("""            double hd = std::sqrt(pk / p1[i]);
            if (unfilter != nullptr) {
                const double a = std::abs(F1[i]), b = std::abs(Fk[i]);
                hd = b > 0.0 ? hd * a / b : kNaN;
            }
            if (!std::isfinite(hd) || !(hd > 0.0)) continue;
            hk.dbc[i] = 20.0 * std::log10(hd);
            sum[i] += hd * hd;
            ++count[i];
            any = true;""",
     """            double hd = std::sqrt(pk / p1[i]);
            double fl = noise.empty() ? kNaN : std::sqrt(band_power(noise, df, k * f) / p1[i]);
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
            any = true;"""),
    ("""    h.thd_dbc.assign(m, kNaN);
    for (size_t i = 0; i < m; ++i)
        if (count[i] > 0) h.thd_dbc[i] = 10.0 * std::log10(sum[i]);""",
     """    h.thd_dbc.assign(m, kNaN);
    h.thd_noise_dbc.assign(m, kNaN);
    for (size_t i = 0; i < m; ++i) {
        if (count[i] > 0) h.thd_dbc[i] = 10.0 * std::log10(sum[i]);
        if (count[i] > 0 && noise_sum[i] > 0.0) h.thd_noise_dbc[i] = 10.0 * std::log10(noise_sum[i]);
    }"""),
    ("""    jset_val(d, o, "thd_dbc", numbers(h.thd_dbc));""",
     """    jset_val(d, o, "thd_dbc", numbers(h.thd_dbc));
    jset_val(d, o, "thd_noise_dbc", numbers(h.thd_noise_dbc));
    jset_num_or_null(d, o, "noise_from_ms", h.noise_from_ms);"""),
    ("""        jset_val(d, e, "dbc", numbers(hk.dbc));""",
     """        jset_val(d, e, "dbc", numbers(hk.dbc));
        jset_val(d, e, "noise_dbc", numbers(hk.noise_dbc));"""),
]

if __name__ == "__main__":
    edit("gateway/src/sweep_harmonics.h", H)
    edit("gateway/src/sweep_harmonics.cpp", CPP)
