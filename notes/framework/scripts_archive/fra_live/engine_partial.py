"""The FRA's result while it measures (the user's request; choices: the stepped sine and the periodic excitations,
a cancelled run keeps what it showed, and a stepped run's live curve not normalized until its 1 kHz point is
measured): the engine publishes a partial result into the run's slot as it goes, flagged RESF_PARTIAL.

- results_layout.h: RESF_PARTIAL.
- fra_run.h: FraRun::results, the mapping the worker publishes into.
- fra_run.cpp: publish_result (the run's table or impulse into its slot, with the flags given), used by fra_poll for the
  complete result and by the worker for partial ones; the stepped sine's table built by one routine (pack) after each
  point, normalized by the 1 kHz point once that is measured (the partial result's `normalized` says whether), and at
  the end as before; the periodic excitations' impulse from the average of the periods so far after each period but
  the last, by the deconvolution the end uses (impulse_of), with `periods` the count averaged.
- engine_main.cpp: the run's results mapping and its filtered flag set before the worker starts.

Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def patch(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        if s.count(old) != 1:
            sys.exit(f"{rel}: not found once: {old[:90]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", rel)


patch("engine/src/results_layout.h", [
    ("""    RESF_FILTERED = 1u << 7,    // scope, spectrum, meters, FRA: computed from the filtered input (input_filter.h)""",
     """    RESF_FILTERED = 1u << 7,    // scope, spectrum, meters, FRA: computed from the filtered input (input_filter.h)
    RESF_PARTIAL = 1u << 8,     // FRA, impulse: a run's result while it measures (and after it was cancelled or failed):
                                // the stepped points measured so far, or the impulse of the periods averaged so far"""),
])

patch("engine/src/fra_run.h", [
    ("""    bool filtered_input = false;  // measured on the filtered input stream (input_filter.h): the result is flagged""",
     """    bool filtered_input = false;  // measured on the filtered input stream (input_filter.h): the result is flagged
    void* results = nullptr;      // the results mapping: the worker publishes partial results into the run's slot,
                                  // the command thread the complete one after joining it (never both at once)"""),
])

patch("engine/src/fra_run.cpp", [
    # the publishing, shared by the complete result and the partial ones
    ("""void run_steps(FraRun& run, const StepPlan& plan, const GenCommandQueue& queue,""",
     """// The run's result into its slot (interfaces.md, Section 13.2): the stepped table (run.rows, run.points columns, with
// `info`) or the impulse (run.impulse, with run.impulse_info), flagged RESF_COMPLETE by the command thread after the
// run, or RESF_PARTIAL by the worker while it measures.
void publish_result(FraRun& run, bool impulse, uint32_t flags, const FraResultInfo& info) {
    if (!run.results) return;
    const uint32_t slot = impulse ? kImpulseSlot : kFraResultSlot;
    ResultBuffer* b = results_begin(run.results, slot);
    b->kind = impulse ? RES_IMPULSE : RES_RESPONSE;
    b->channels = impulse ? 1u : kFraRows;
    b->points = impulse ? static_cast<uint32_t>(run.impulse.size()) : run.points;
    b->flags = flags | (run.filtered_input ? static_cast<uint32_t>(RESF_FILTERED) : 0u);
    b->first_index = run.first;
    b->end_index = run.end;
    b->sample_rate = run.rate;
    if (impulse) {
        std::memcpy(b->pad, &run.impulse_info, sizeof(run.impulse_info));
        std::memcpy(results_values(b), run.impulse.data(), sizeof(float) * run.impulse.size());
    } else {
        std::memcpy(b->pad, &info, sizeof(info));
        for (uint32_t row = 0; row < kFraRows; ++row)
            std::memcpy(results_values(b) + row * run.points, run.rows[row].data(), sizeof(float) * run.points);
    }
    results_publish(run.results, slot, b);
}

void run_steps(FraRun& run, const StepPlan& plan, const GenCommandQueue& queue,"""),
    # the table of the points measured so far, one routine for the partial and the complete result
    ("""    std::array<bool, kFraMaxPoints + 1> valid{};
    run.first = pilot_index + s.prelude + s.settle;
    for (uint32_t k = 0; k < s.n; ++k) {""",
     """    std::array<bool, kFraMaxPoints + 1> valid{};
    run.first = pilot_index + s.prelude + s.settle;
    // The table of the first `measured` points into run.rows, divided by `norm`; returns how many are usable. A hidden
    // 1 kHz point (outside the range) is not a column.
    const auto db = [](std::complex<double> h) { return static_cast<float>(20.0 * std::log10(std::abs(h))); };
    const auto deg = [](std::complex<double> h) { return static_cast<float>(std::arg(h) * 180.0 / kPi); };
    const auto pack = [&](uint32_t measured, std::complex<double> norm) {
        run.points = 0;
        uint32_t usable = 0;
        for (uint32_t k = 0; k < measured; ++k) {
            if (plan.hide_anchor && static_cast<int>(k) == plan.anchor) continue;
            const size_t col = run.points++;
            const bool pair = info.reference_channel >= 0 && valid[k];
            const auto h = valid[k] ? h1[k] / norm : std::complex<double>{};
            run.rows[0][col] = static_cast<float>(s.freq[k]);
            run.rows[1][col] = valid[k] ? db(h) : kMissing;
            run.rows[2][col] = valid[k] ? deg(h) : kMissing;
            run.rows[3][col] = pair ? db(h2[k]) : kMissing;
            run.rows[4][col] = pair ? deg(h2[k]) : kMissing;
            run.rows[5][col] = pair ? static_cast<float>(coherence[k]) : kMissing;
            run.rows[6][col] = valid[k] ? static_cast<float>(thd_dbc[k]) : kMissing;
            run.rows[7][col] = valid[k] ? static_cast<float>(h2_dbc[k]) : kMissing;
            run.rows[8][col] = valid[k] ? static_cast<float>(h3_dbc[k]) : kMissing;
            run.rows[9][col] = valid[k] ? static_cast<float>(h4_dbc[k]) : kMissing;
            usable += valid[k] ? 1u : 0u;
        }
        return usable;
    };
    for (uint32_t k = 0; k < s.n; ++k) {"""),
    ("""        run.end = window + s.dwell;
        run.done.store(k + 1, std::memory_order_relaxed);
    }""",
     """        run.end = window + s.dwell;
        run.done.store(k + 1, std::memory_order_relaxed);
        // The points so far as a partial result (the user's choice: not normalized until the 1 kHz point is measured;
        // the result's `normalized` says which).
        if (run.results) {
            const bool have_anchor = plan.anchor >= 0 && static_cast<uint32_t>(plan.anchor) <= k && valid[plan.anchor];
            pack(k + 1, have_anchor ? h1[plan.anchor] : std::complex<double>(1.0, 0.0));
            FraResultInfo partial = run.info;
            partial.normalized = have_anchor ? 1u : 0u;
            publish_result(run, false, RESF_PARTIAL, partial);
        }
    }"""),
    ("""    const auto norm = plan.anchor >= 0 ? h1[plan.anchor] : std::complex<double>(1.0, 0.0);
    const auto db = [](std::complex<double> h) { return static_cast<float>(20.0 * std::log10(std::abs(h))); };
    const auto deg = [](std::complex<double> h) { return static_cast<float>(std::arg(h) * 180.0 / kPi); };
    uint32_t usable = 0;
    for (uint32_t k = 0; k < s.n; ++k) {
        if (plan.hide_anchor && static_cast<int>(k) == plan.anchor) continue;
        const size_t col = run.points++;
        const bool pair = info.reference_channel >= 0 && valid[k];
        const auto h = valid[k] ? h1[k] / norm : std::complex<double>{};
        run.rows[0][col] = static_cast<float>(s.freq[k]);
        run.rows[1][col] = valid[k] ? db(h) : kMissing;
        run.rows[2][col] = valid[k] ? deg(h) : kMissing;
        run.rows[3][col] = pair ? db(h2[k]) : kMissing;
        run.rows[4][col] = pair ? deg(h2[k]) : kMissing;
        run.rows[5][col] = pair ? static_cast<float>(coherence[k]) : kMissing;
        run.rows[6][col] = valid[k] ? static_cast<float>(thd_dbc[k]) : kMissing;
        run.rows[7][col] = valid[k] ? static_cast<float>(h2_dbc[k]) : kMissing;
        run.rows[8][col] = valid[k] ? static_cast<float>(h3_dbc[k]) : kMissing;
        run.rows[9][col] = valid[k] ? static_cast<float>(h4_dbc[k]) : kMissing;
        usable += valid[k] ? 1u : 0u;
    }
    if (usable == 0) {""",
     """    const auto norm = plan.anchor >= 0 ? h1[plan.anchor] : std::complex<double>(1.0, 0.0);
    const uint32_t usable = pack(s.n, norm);
    if (usable == 0) {"""),
    # the periodic excitations: the impulse of the average so far after each period but the last
    ("""    const auto origin = static_cast<uint64_t>(origin_signed);
    run.state.store(FRA_MEASURING, std::memory_order_release);

    std::vector<double> x(N, 0.0), y(N, 0.0);
    for (uint32_t p = 1; p <= P; ++p) {""",
     """    const auto origin = static_cast<uint64_t>(origin_signed);
    run.state.store(FRA_MEASURING, std::memory_order_release);

    // The impulse of one period from the mean reference xm and response ym into run.impulse, peak_frame and first_frame
    // set; null, or why it could not be had. The partial results and the complete one use it alike.
    const auto before = static_cast<int64_t>(plan.before);
    const auto n = static_cast<int64_t>(N);
    std::vector<double> circular(N);
    const auto impulse_of = [&](const std::vector<double>& xm, const std::vector<double>& ym) -> const char* {
        if (!fra_periodic_deconvolve(xm.data(), ym.data(), static_cast<uint32_t>(N), run.rate, info.low_hz,
                                     info.high_hz, circular.data(),
                                     [](void* context) { return stopped(*static_cast<FraRun*>(context)); }, &run))
            return "Could not deconvolve a period.";
        // The whole period, from `before` frames ahead of the origin: delay j (modulo N) is shown at frame j, or at
        // j - N for the last `before` frames of the period.
        run.impulse.resize(static_cast<size_t>(N));
        double peak = 0.0;
        for (int64_t frame = -before; frame < n - before; ++frame) {
            const double sample = circular[static_cast<size_t>((frame + n) % n)];
            run.impulse[static_cast<size_t>(frame + before)] = static_cast<float>(sample);
            if (std::abs(sample) > peak) {
                run.impulse_info.peak_frame = frame;
                peak = std::abs(sample);
            }
        }
        if (!(peak > 0.0)) return "No finite impulse response.";
        run.impulse_info.first_frame = -before;
        return nullptr;
    };
    const auto silent = [](const std::vector<double>& v) {
        return std::none_of(v.begin(), v.end(), [](double value) { return std::abs(value) > 1e-6; });
    };

    std::vector<double> x(N, 0.0), y(N, 0.0), xm, ym;
    for (uint32_t p = 1; p <= P; ++p) {"""),
    ("""        if (recorded)
            for (uint64_t i = 0; i < N; ++i) x[i] += captured[i * in_ch + info.reference_channel];
        run.done.store(p, std::memory_order_relaxed);
    }""",
     """        if (recorded)
            for (uint64_t i = 0; i < N; ++i) x[i] += captured[i * in_ch + info.reference_channel];
        run.done.store(p, std::memory_order_relaxed);
        // The impulse of the average so far as a partial result, after every period but the last (whose result is the
        // complete one below); a period whose average cannot be deconvolved yet is skipped.
        if (run.results && p < P) {
            xm.resize(N);
            ym.resize(N);
            for (uint64_t i = 0; i < N; ++i) {
                xm[i] = unfiltered ? run.excitation[N + i] : x[i] / p;
                ym[i] = y[i] / p;
            }
            if (!silent(xm) && !silent(ym) && impulse_of(xm, ym) == nullptr) {
                const uint32_t periods = run.impulse_info.periods;
                run.impulse_info.periods = p;
                run.first = origin + N;
                run.end = origin + (static_cast<uint64_t>(p) + 1) * N;
                publish_result(run, true, RESF_PARTIAL, run.info);
                run.impulse_info.periods = periods;
            }
        }
    }"""),
    ("""    std::vector<float>().swap(run.excitation);  // not needed any more
    const auto silent = [](const std::vector<double>& v) {
        return std::none_of(v.begin(), v.end(), [](double value) { return std::abs(value) > 1e-6; });
    };
    if (silent(x)) {""",
     """    std::vector<float>().swap(run.excitation);  // not needed any more
    if (silent(x)) {"""),
    ("""    run.state.store(FRA_ANALYZING, std::memory_order_release);

    std::vector<double> circular(N);
    if (!fra_periodic_deconvolve(x.data(), y.data(), static_cast<uint32_t>(N), run.rate, info.low_hz, info.high_hz,
                                 circular.data(), [](void* context) { return stopped(*static_cast<FraRun*>(context)); },
                                 &run)) {
        finish(run, FRA_FAILED, "Could not deconvolve a period.");
        return;
    }
    // The whole period, from `before` frames ahead of the origin: delay j (modulo N) is shown at frame j, or at j - N
    // for the last `before` frames of the period.
    const auto before = static_cast<int64_t>(plan.before);
    const auto n = static_cast<int64_t>(N);
    run.impulse.resize(static_cast<size_t>(N));
    double peak = 0.0;
    for (int64_t frame = -before; frame < n - before; ++frame) {
        const double sample = circular[static_cast<size_t>((frame + n) % n)];
        run.impulse[static_cast<size_t>(frame + before)] = static_cast<float>(sample);
        if (std::abs(sample) > peak) {
            run.impulse_info.peak_frame = frame;
            peak = std::abs(sample);
        }
    }
    if (!(peak > 0.0)) {
        finish(run, FRA_FAILED, "No finite impulse response.");
        return;
    }
    run.impulse_info.first_frame = -before;
    run.first = origin + N;""",
     """    run.state.store(FRA_ANALYZING, std::memory_order_release);

    if (const char* why = impulse_of(x, y)) {
        finish_with(run, FRA_FAILED, fit(why));
        return;
    }
    run.first = origin + N;"""),
    # fra_poll publishes the complete result through the same function
    ("""    if (!results) return;
    const bool swept = !run.impulse.empty();
    const uint32_t slot = swept ? kImpulseSlot : kFraResultSlot;
    ResultBuffer* b = results_begin(results, slot);
    b->kind = swept ? RES_IMPULSE : RES_RESPONSE;
    b->channels = swept ? 1u : kFraRows;
    b->points = swept ? static_cast<uint32_t>(run.impulse.size()) : run.points;
    b->flags = RESF_COMPLETE | (run.filtered_input ? static_cast<uint32_t>(RESF_FILTERED) : 0u);
    b->first_index = run.first;
    b->end_index = run.end;
    b->sample_rate = run.rate;
    if (swept) {
        std::memcpy(b->pad, &run.impulse_info, sizeof(run.impulse_info));
        std::memcpy(results_values(b), run.impulse.data(), sizeof(float) * run.impulse.size());
    } else {
        std::memcpy(b->pad, &run.info, sizeof(run.info));
        for (uint32_t row = 0; row < kFraRows; ++row)
            std::memcpy(results_values(b) + row * run.points, run.rows[row].data(), sizeof(float) * run.points);
    }
    results_publish(results, slot, b);
}""",
     """    if (!results) return;
    void* const held = run.results;
    run.results = results;  // the worker has ended: the command thread writes the slot now
    publish_result(run, !run.impulse.empty(), RESF_COMPLETE, run.info);
    run.results = held;
}"""),
])

patch("engine/apps/engine_main.cpp", [
    ("""                fra.stop_generation = seen_stop;
                const char* why;
                if (external) why = fra_start_external(fra, cfg, fra_in);""",
     """                fra.stop_generation = seen_stop;
                fra.results = host.results;  // the worker publishes the result so far into the run's slot (Section 13.2)
                fra.filtered_input = use_filtered;  // before the worker starts: its partial results carry the flag
                const char* why;
                if (external) why = fra_start_external(fra, cfg, fra_in);"""),
    ("""                if (!why) fra.filtered_input = use_filtered;
                if (why) {""",
     """                if (why) {"""),
])

# fit() takes a literal (its length is checked when the engine compiles): impulse_of returns fit()'s results itself
patch("engine/src/fra_run.cpp", [
    ("""            return "Could not deconvolve a period.";""", """            return fit("Could not deconvolve a period.");"""),
    ("""        if (!(peak > 0.0)) return "No finite impulse response.";""",
     """        if (!(peak > 0.0)) return fit("No finite impulse response.");"""),
    ("""        finish_with(run, FRA_FAILED, fit(why));""", """        finish_with(run, FRA_FAILED, why);"""),
])
