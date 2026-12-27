"""Finding 4 of fra_impulse_review.md: fra_gate_divide removed the input filter's response from a gated result by
subtracting the principal value of the filter's phase from the unwrapped row too, which put a whole turn into the
corrected trace wherever the filter's phase crossed +-180 degrees (and a staircase of turns for a long FIR). The
unwrapped row now has the filter's continuous phase subtracted: the FIR parts' delays are taken out analytically, as a
phase linear in frequency, and what is left is followed through intermediate frequencies at most 2 Hz apart, so that a
fast change between two points of the reduced grid is not taken for a short one; the row then keeps its convention, its
first finite point within half a turn of its wrapped value. fra_check: a unity device whose whole measured phase is an
8th-order low-pass and a 201-tap FIR, on the filtered response and on the reference.
Usage: python fix_finding4_filter_phase.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: {n} matches for {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, len(pairs), "edits")


edit("gateway/src/fra_calc.cpp", [
    ("void fra_gate_divide(FraGateResult* res, const FilterRatio& ratio) {\n"
     "    if (res == nullptr || !res->ok || res->freq_hz.empty()) return;\n"
     "    const size_t n = res->freq_hz.size();\n"
     "    std::vector<std::complex<double>> h(n);\n"
     "    filter_ratio_eval(ratio, res->freq_hz.data(), n, h.data());\n"
     "    for (size_t i = 0; i < n; ++i) {\n"
     "        const double db = 20.0 * std::log10(std::max(std::abs(h[i]), 1e-300));\n"
     "        const double deg = std::arg(h[i]) * (180.0 / kPi);\n"
     "        res->mag_db[i] -= db;\n"
     "        if (std::isfinite(res->phase_deg[i])) res->phase_deg[i] = wrap_deg(res->phase_deg[i] - deg);\n"
     "        // deg is the principal angle. If the filter crosses its branch cut, this subtraction\n"
     "        // can insert a full turn in the unwrapped trace (see cal_gate_correct for continuous phase).\n"
     "        if (std::isfinite(res->unwrapped_phase_deg[i])) res->unwrapped_phase_deg[i] -= deg;\n"
     "    }\n"
     "    res->filter_corrected = true;\n"
     "}\n",
     "// The continuous phase in degrees of the filter ratio at the ascending frequencies f, for the unwrapped row: its\n"
     "// principal value would put a whole turn into the corrected trace wherever the filter's phase crosses +-180 degrees\n"
     "// (fra_impulse_review.md, finding 4). The FIR parts' delays, (taps - 1) / 2 frames each, are taken out analytically as\n"
     "// a phase linear in f; what is left, the sections' phase and the FIR's residual, is followed through intermediate\n"
     "// frequencies at most kStepHz apart, so that a fast change between two points of the reduced grid, a resonance's for\n"
     "// example, is not taken for a short one. The first point keeps the principal value of what is left.\n"
     "static std::vector<double> filter_ratio_phase_continuous(const FilterRatio& ratio, const std::vector<double>& f) {\n"
     "    const size_t n = f.size();\n"
     "    std::vector<double> out(n, kNaN);\n"
     "    if (n == 0 || !(ratio.fs > 0.0)) return out;\n"
     "    const auto fir_delay = [](const std::shared_ptr<const FilterDesign>& d) {\n"
     "        const size_t taps = d ? filter_fir_taps(*d).size() : 0;\n"
     "        return taps > 1 ? 0.5 * static_cast<double>(taps - 1) : 0.0;\n"
     "    };\n"
     "    const double delay = fir_delay(ratio.response) - fir_delay(ratio.reference);  // frames, as the ratio has them\n"
     "    constexpr double kStepHz = 2.0;\n"
     "    constexpr size_t kMaxSteps = 4096;  // within one interval of the reduced grid\n"
     "    std::vector<double> grid;          // f[0], the frequencies between it and f[1], f[1], ...\n"
     "    std::vector<size_t> at(n);         // where each f[i] lies in grid\n"
     "    grid.reserve(2 * n);\n"
     "    for (size_t i = 0; i < n; ++i) {\n"
     "        if (i > 0 && f[i] > f[i - 1]) {\n"
     "            const double span = f[i] - f[i - 1];\n"
     "            const size_t steps = std::min(kMaxSteps, static_cast<size_t>(std::ceil(span / kStepHz)));\n"
     "            for (size_t s = 1; s < steps; ++s) grid.push_back(f[i - 1] + span * static_cast<double>(s) / steps);\n"
     "        }\n"
     "        at[i] = grid.size();\n"
     "        grid.push_back(f[i]);\n"
     "    }\n"
     "    std::vector<std::complex<double>> h(grid.size());\n"
     "    filter_ratio_eval(ratio, grid.data(), grid.size(), h.data());\n"
     "    bool started = false;\n"
     "    double acc = 0.0, prev = 0.0;  // radians: the residual's continuous phase, and its principal value last seen\n"
     "    size_t next = 0;\n"
     "    for (size_t j = 0; j < grid.size(); ++j) {\n"
     "        const double linear = 2.0 * kPi * grid[j] * delay / ratio.fs;  // the delay's phase is -linear\n"
     "        const double residual = std::arg(h[j] * std::polar(1.0, linear));\n"
     "        if (std::isfinite(residual)) {\n"
     "            if (started) {\n"
     "                double d = residual - prev;\n"
     "                d -= 2.0 * kPi * std::rint(d / (2.0 * kPi));\n"
     "                acc += d;\n"
     "            } else {\n"
     "                acc = residual;\n"
     "                started = true;\n"
     "            }\n"
     "            prev = residual;\n"
     "        }\n"
     "        if (next < n && at[next] == j) {\n"
     "            out[next] = std::isfinite(residual) ? (acc - linear) * (180.0 / kPi) : kNaN;\n"
     "            ++next;\n"
     "        }\n"
     "    }\n"
     "    return out;\n"
     "}\n\n"
     "void fra_gate_divide(FraGateResult* res, const FilterRatio& ratio) {\n"
     "    if (res == nullptr || !res->ok || res->freq_hz.empty()) return;\n"
     "    const size_t n = res->freq_hz.size();\n"
     "    std::vector<std::complex<double>> h(n);\n"
     "    filter_ratio_eval(ratio, res->freq_hz.data(), n, h.data());\n"
     "    const std::vector<double> continuous = filter_ratio_phase_continuous(ratio, res->freq_hz);\n"
     "    for (size_t i = 0; i < n; ++i) {\n"
     "        const double db = 20.0 * std::log10(std::max(std::abs(h[i]), 1e-300));\n"
     "        const double deg = std::arg(h[i]) * (180.0 / kPi);\n"
     "        res->mag_db[i] -= db;\n"
     "        if (std::isfinite(res->phase_deg[i])) res->phase_deg[i] = wrap_deg(res->phase_deg[i] - deg);\n"
     "        // the unwrapped row loses the filter's continuous phase, not its principal value (finding 4)\n"
     "        if (std::isfinite(res->unwrapped_phase_deg[i])) res->unwrapped_phase_deg[i] -= continuous[i];\n"
     "    }\n"
     "    // the row's convention (fra_impulse_gate): its first finite point within half a turn of its wrapped value\n"
     "    for (size_t i = 0; i < n; ++i) {\n"
     "        if (!std::isfinite(res->unwrapped_phase_deg[i]) || !std::isfinite(res->phase_deg[i])) continue;\n"
     "        const double turns = std::rint((res->unwrapped_phase_deg[i] - res->phase_deg[i]) / 360.0);\n"
     "        if (turns != 0.0)\n"
     "            for (double& v : res->unwrapped_phase_deg)\n"
     "                if (std::isfinite(v)) v -= 360.0 * turns;\n"
     "        break;\n"
     "    }\n"
     "    res->filter_corrected = true;\n"
     "}\n"),
])

CHECK = r'''
    // fra_impulse_review.md, finding 4: a unity device measured through an 8th-order low-pass at 2 kHz and a 201-tap FIR
    // (a delay of 100 frames), whose whole measured phase is the filter's. The corrected unwrapped row stays flat: the
    // filter's principal phase would put a whole turn wherever it crosses +-180 degrees, some twenty below 10 kHz.
    {
        const double fs = 48000.0, pi = 3.14159265358979323846;
        FilterCfg cfg = filter_default_cfg();
        cfg.highpass.on = false;
        cfg.lowpass.on = true;
        cfg.lowpass.type = "butterworth";
        cfg.lowpass.order = 8;
        cfg.lowpass.corner_hz = 2000.0;
        FilterDesign d = filter_design(cfg, fs);
        d.taps.assign(201, 0.0);  // a Hamming-windowed sinc low-pass at 15 kHz, its sum 1
        double sum = 0.0;
        for (int k = 0; k < 201; ++k) {
            const double x = k - 100.0, wc = 15000.0 / fs;
            d.taps[k] = (x == 0.0 ? 2.0 * wc : std::sin(2.0 * pi * wc * x) / (pi * x)) *
                        (0.54 - 0.46 * std::cos(2.0 * pi * k / 200.0));
            sum += d.taps[k];
        }
        for (double& t : d.taps) t /= sum;
        const auto des = std::make_shared<FilterDesign>(d);
        // the gateway's grid (fra_impulse_gate): 1800 log-spaced bins of a 32768-point FFT, here 20 Hz to 10 kHz
        const double df = fs / 32768.0;
        const int lo = static_cast<int>(std::ceil(20.0 / df)), hi = static_cast<int>(std::floor(10000.0 / df));
        std::vector<double> grid;
        for (int k = 0, last = -1; k < 1800; ++k) {
            const int b = static_cast<int>(std::lround(std::pow(10.0, std::log10(lo) +
                                                                          (std::log10(hi) - std::log10(lo)) * k / 1799.0)));
            if (b != last) grid.push_back(df * b);
            last = b;
        }
        for (const bool on_reference : {false, true}) {
            const FilterRatio fr = on_reference ? FilterRatio{nullptr, des, fs} : FilterRatio{des, nullptr, fs};
            // the measured phase: the ratio's own, followed on a 0.25 Hz grid (independently of the code under test)
            FraGateResult g = {};
            g.ok = true;
            g.freq_hz = grid;
            double acc = 0.0, prev = 0.0;
            for (size_t i = 0; i < grid.size(); ++i) {
                const double from = i ? grid[i - 1] : grid[0];
                const int steps = i ? std::max(1, static_cast<int>(std::ceil((grid[i] - from) / 0.25))) : 1;
                for (int s = 1; s <= steps; ++s) {
                    const double f = i ? from + (grid[i] - from) * s / steps : grid[0];
                    std::complex<double> h;
                    filter_ratio_eval(fr, &f, 1, &h);
                    const double a = std::arg(h);
                    if (i == 0) acc = a;
                    else acc += a - prev - 2.0 * pi * std::rint((a - prev) / (2.0 * pi));
                    prev = a;
                }
                std::complex<double> h;
                filter_ratio_eval(fr, &grid[i], 1, &h);
                g.mag_db.push_back(20.0 * std::log10(std::abs(h)));
                g.phase_deg.push_back(std::arg(h) * 180.0 / pi);
                g.unwrapped_phase_deg.push_back(acc * 180.0 / pi);
            }
            const double span = g.unwrapped_phase_deg.front() - g.unwrapped_phase_deg.back();
            fra_gate_divide(&g, fr);
            double worst = 0.0, worst_wrapped = 0.0;
            for (size_t i = 0; i < grid.size(); ++i) {
                worst = std::max(worst, std::fabs(g.unwrapped_phase_deg[i]));
                worst_wrapped = std::max(worst_wrapped, std::fabs(g.phase_deg[i]));
            }
            const std::string side = on_reference ? "on the reference" : "on the response";
            check_num("finding 4, filter " + side + ": the measured phase spans many turns (degrees, more than 3600)",
                      std::fabs(span) > 3600.0 ? 1.0 : 0.0, 1.0, 0.0);
            check_num("finding 4, filter " + side + ": the corrected unwrapped row stays at 0 (largest |degrees|)", worst,
                      0.0, 1e-6);
            check_num("finding 4, filter " + side + ": and the wrapped row (largest |degrees|)", worst_wrapped, 0.0, 1e-6);
        }
    }
'''

edit("gateway/checks/fra_check.cpp", [
    ("        check_gate_against(\"gate_divide\", gd, yyjson_obj_get(yyjson_obj_get(root, \"gate_divide\"), \"result\"));\n"
     "    }\n",
     "        check_gate_against(\"gate_divide\", gd, yyjson_obj_get(yyjson_obj_get(root, \"gate_divide\"), \"result\"));\n"
     "    }\n" + CHECK),
])
