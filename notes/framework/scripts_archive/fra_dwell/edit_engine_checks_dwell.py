"""The engine's checks of the dwell per step (framework_plan.md, Section 90), and the one pure function they check:
- fra_run.h: fra_step_dwell_s, Eq. 335, which prepare_steps in fra_run.cpp now uses;
- core_checks.cpp: a stepped sine with a dwell per step (gen_add_stepped_sine_dwells): each step's start and window
  from the lengths before it, its amplitude and phase over its own window, silence in its gap, gen_step_at at the
  steps' edges, and the end index;
- dsp_checks.cpp: Eq. 335 at a frequency under, at and above 16 / T_min.
Usage: python edit_engine_checks_dwell.py <repository root>"""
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
        assert n == 1, f"{rel}: {n} matches for: {old[:90]!r}"
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel} edited;", "CRLF" if crlf else "LF")


edit("engine/src/fra_run.h", [
    ("""#include <array>
#include <atomic>""",
     """#include <algorithm>
#include <array>
#include <atomic>"""),
    ("""enum FraRunState : uint32_t {""",
     """// The dwell of a stepped sine's step at f_hz, in seconds (framework_plan.md, Section 90, Eq. 335): the longer of the
// minimum dwell and 16 periods of the step's own frequency.
inline double fra_step_dwell_s(double min_dwell_s, double f_hz) { return std::max(min_dwell_s, 16.0 / f_hz); }

enum FraRunState : uint32_t {"""),
])

edit("engine/src/fra_run.cpp", [
    ("""    const auto dwell_of = [&cfg](double f) { return std::max(cfg.dwell_s, 16.0 / f); };""",
     """    const auto dwell_of = [&cfg](double f) { return fra_step_dwell_s(cfg.dwell_s, f); };"""),
])

edit("engine/diagnostics/core_checks.cpp", [
    ("""        check("stepped sine: silence in the gaps (largest value)", gap_peak, 0, 0);
        check("stepped sine: nothing on the channel outside its mask", ch0_peak, 0, 0);
        gen_free(&g);
    }
""",
     """        check("stepped sine: silence in the gaps (largest value)", gap_peak, 0, 0);
        check("stepped sine: nothing on the channel outside its mask", ch0_peak, 0, 0);
        gen_free(&g);
    }
    {
        // a dwell per step (framework_plan.md, Section 90): 0.2 s, 0.05 s and 0.1 s, so that each step starts where
        // the lengths before it end and is measured over its own window
        Generator g;
        gen_init(&g, 1, fs);
        const double freqs[] = {100.0, 1000.0, 5000.0};
        const uint64_t dwells[] = {9600, 2400, 4800};
        const uint64_t settle = 2400, ramp = 240, gap = 480, start = 1000;
        int s = gen_add_stepped_sine_dwells(&g, 1, freqs, dwells, 3, 0.3, settle, ramp, gap, start);
        check("stepped sine, a dwell per step: added (1 = yes)", s >= 0 ? 1 : 0, 1, 0);
        const uint64_t end = gen_end_index(&g);
        std::vector<float> x(static_cast<size_t>(end));
        for (uint64_t at = 0; at < end; at += 4800) {
            uint32_t n = static_cast<uint32_t>(std::min<uint64_t>(4800, end - at));
            gen_render(&g, at, n, x.data() + at);
        }
        uint64_t expect_start = start;  // the prelude is 0 here
        double worst_start = 0, worst_window = 0, worst_amp = 0, worst_phase = 0, gap_peak = 0;
        for (uint32_t k = 0; k < 3; ++k) {
            double f;
            uint64_t step, st, ws, wl;
            gen_step_info(&g, s, k, &f, &step, &st, &ws, &wl);
            worst_start = std::max(worst_start, std::fabs(static_cast<double>(st) - static_cast<double>(expect_start)));
            worst_window = std::max(worst_window, std::fabs(static_cast<double>(wl) - static_cast<double>(dwells[k])));
            DemodRef ref = {st, 0, step, 0.0};
            Demod d;
            demod_reset(&d);
            demod_add(&d, x.data(), 1, 0, end, &ref, ws, wl);
            double a, ph;
            demod_result(&d, &a, &ph);
            worst_amp = std::max(worst_amp, std::fabs(a - 0.3));
            worst_phase = std::max(worst_phase, std::fabs(ph));
            const uint64_t gap0 = st + settle + dwells[k] + ramp;
            for (uint64_t n = gap0; n < gap0 + gap; ++n) gap_peak = std::max(gap_peak, double{std::fabs(x[n])});
            expect_start += settle + dwells[k] + ramp + gap;
        }
        check("stepped sine, a dwell per step: each step's start from the lengths before it (frames, largest error)",
              worst_start, 0, 0);
        check("stepped sine, a dwell per step: each window as long as its own dwell (frames, largest error)",
              worst_window, 0, 0);
        check("stepped sine, a dwell per step: amplitude in each window (largest error)", worst_amp, 0, 1e-5);
        check("stepped sine, a dwell per step: phase against the step's reference (rad, largest)", worst_phase, 0, 1e-5);
        check("stepped sine, a dwell per step: silence in the gaps (largest value)", gap_peak, 0, 0);
        check("stepped sine, a dwell per step: the end index after the last gap (frames)",
              static_cast<double>(end), static_cast<double>(expect_start), 0);
        const StepSchedule* sc = g.src[s].steps;
        const uint64_t b1 = sc->begin[1], b3 = sc->begin[3];
        check("gen_step_at: the last frame of step 1 is in step 1", gen_step_at(sc, b1 - 1), 0, 0);
        check("gen_step_at: the first frame of step 2 is in step 2", gen_step_at(sc, b1), 1, 0);
        check("gen_step_at: the frame after the last step is past it (3 of 3)", gen_step_at(sc, b3), 3, 0);
        gen_free(&g);
    }
"""),
])

edit("engine/diagnostics/dsp_checks.cpp", [
    ("""    c = stepped; c.dwell_s = 0.0; add("dwell 0 s", c, "Minimum dwell: above 0 ms.");""",
     """    c = stepped; c.dwell_s = 0.0; add("dwell 0 s", c, "Minimum dwell: above 0 ms.");
    // Each step's dwell (framework_plan.md, Section 90, Eq. 335): 16 periods under 16 / 0.24 s = 66.7 Hz, the minimum
    // dwell above it.
    check("Eq. 335: a step at 10 Hz with a minimum of 0.24 s dwells 16 periods (s)", fra_step_dwell_s(0.24, 10.0), 1.6,
          1e-12);
    check("Eq. 335: a step at 66.67 Hz dwells the minimum, 16 periods there (s)", fra_step_dwell_s(0.24, 16.0 / 0.24),
          0.24, 1e-12);
    check("Eq. 335: a step at 10 kHz dwells the minimum (s)", fra_step_dwell_s(0.24, 10000.0), 0.24, 0);"""),
])
