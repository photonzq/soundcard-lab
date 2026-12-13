"""The stepped sine without a point limit (plan Section 56): the engine keeps the run's table in growing vectors and
publishes it in windows of up to kFraWindowColumns columns, each with its first column, the table's columns so far and
the 1 kHz value it is normalized by (H1 travels un-normalized, so a column never changes once sent); the gateway asks,
through the FRA status command, for the columns it lacks. The generator's step schedule is allocated to the run's
length instead of a fixed 1024 steps. Run once from the repository's root; refuses if an anchor is missing."""

import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")


def patch(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(a)} times: {a[:70]!r}")
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("patched", rel)


patch("engine/src/results_layout.h", [
    ("""// Section 45. Version 5 added slot 9 (the scope's triggered average at full rate) after the others, plan Section 52.
constexpr uint32_t kResultsLayoutVersion = 5;""",
     """// Section 45. Version 5 added slot 9 (the scope's triggered average at full rate) after the others, plan Section 52.
// Version 6 carries the stepped-sine table in windows (FraResultInfo's first_column, columns and norm), so that a run
// may have any number of points, plan Section 56.
constexpr uint32_t kResultsLayoutVersion = 6;"""),
    ("""constexpr uint32_t kFraMaxPoints = 128;
constexpr uint32_t kFraRows = 11;  // f, H1 dB, H1 deg, H2 dB, H2 deg, coh, THD dBc, H2 dBc, H3 dBc, H4 dBc, SNR dB""",
     """// RES_RESPONSE (slot 3): a window of the stepped-sine table, at most kFraWindowColumns of its columns (points) from
// FraResultInfo::first_column; the table itself has no limit (plan Section 56).
constexpr uint32_t kFraWindowColumns = 128;
constexpr uint32_t kFraRows = 11;  // f, H1 dB, H1 deg, H2 dB, H2 deg, coh, THD dBc, H2 dBc, H3 dBc, H4 dBc, SNR dB"""),
    ("""    int32_t reference_channel;  // -1 uses the generated sine
    uint32_t normalized;        // single-channel complex result divided by the measured value at 1 kHz
};
static_assert(sizeof(FraResultInfo) == 56);""",
     """    int32_t reference_channel;  // -1 uses the generated sine
    uint32_t normalized;        // 1: H1 is to be divided by the measured value at 1 kHz, norm_db and norm_deg below
    uint32_t first_column;      // the window's first column of the run's table
    uint32_t columns;           // the table's columns so far (all of them in a complete result)
    double norm_db, norm_deg;   // the 1 kHz value: H1's rows travel un-normalized, the reader subtracts these
};
static_assert(sizeof(FraResultInfo) == 80);  // within the 104 bytes from byte 152 of the buffer header"""),
])

patch("engine/src/live.h", [
    ("""    out[kFraResultSlot] = {RES_RESPONSE, stream_slot, kFraRows, kFraMaxPoints, "fra"};""",
     """    out[kFraResultSlot] = {RES_RESPONSE, stream_slot, kFraRows, kFraWindowColumns, "fra"};"""),
])

patch("engine/src/generator.h", [
    ("""constexpr uint32_t kMaxSources = 16;
constexpr uint32_t kMaxSteps = 1024;
""",
     """constexpr uint32_t kMaxSources = 16;
"""),
    ("""    uint32_t n;
    double freq[kMaxSteps];
    uint64_t step[kMaxSteps];  // 64-bit phase steps""",
     """    uint32_t n;
    double* freq;              // n frequencies and n 64-bit phase steps, in the schedule's own allocation (one free)
    uint64_t* step;"""),
])

patch("engine/src/generator.cpp", [
    ("""    if (n == 0 || n > kMaxSteps || settle < ramp) return -1;
    Source* s = new_source(g, SRC_STEPPED_SINE, channel_mask, amplitude, start_index, UINT64_MAX, 0);
    if (!s) return -1;
    s->steps = static_cast<StepSchedule*>(std::calloc(1, sizeof(StepSchedule)));
    if (!s->steps) return -1;
    StepSchedule* st = s->steps;
    st->n = n;""",
     """    if (n == 0 || settle < ramp) return -1;
    Source* s = new_source(g, SRC_STEPPED_SINE, channel_mask, amplitude, start_index, UINT64_MAX, 0);
    if (!s) return -1;
    // any number of steps: the frequencies and phase steps follow the schedule in one allocation, freed with it
    const size_t bytes = sizeof(StepSchedule) + static_cast<size_t>(n) * (sizeof(double) + sizeof(uint64_t));
    s->steps = static_cast<StepSchedule*>(std::calloc(1, bytes));
    if (!s->steps) return -1;
    StepSchedule* st = s->steps;
    st->freq = reinterpret_cast<double*>(st + 1);
    st->step = reinterpret_cast<uint64_t*>(st->freq + n);
    st->n = n;"""),
])

patch("engine/src/fra_run.h", [
    ("""    uint64_t first = 0, end = 0;
    uint32_t rate = 0, points = 0;
    std::array<std::array<float, kFraMaxPoints>, kFraRows> rows = {};
};""",
     """    uint64_t first = 0, end = 0;
    uint32_t rate = 0;
    // The stepped table, one column of kFraRows values per point, H1 un-normalized (plan Section 56). Only the worker
    // appends while it measures; the command thread reads it after joining the worker.
    std::vector<std::array<float, kFraRows>> table;
    // The first column the gateway lacks (the FRA status command's iargs[0] - 1), -1 for none: the worker's next
    // window, or after the run the command thread's, starts there.
    std::atomic<int64_t> want_from{-1};
};"""),
    ("""void fra_poll(FraRun& run, GenCommandQueue* queue, void* results);""",
     """void fra_poll(FraRun& run, GenCommandQueue* queue, void* results);
// The gateway's request from the FRA status command: `from` the first column of the stepped table it lacks, or -1.
// While the run measures, the worker's next window starts there; after it, the command thread publishes that window
// now (complete, or partial for a cancelled or failed run). Call after fra_poll.
void fra_want(FraRun& run, int64_t from, void* results);"""),
])

patch("engine/src/fra_run.cpp", [
    ("""struct StepPlan {
    StepSchedule steps;
    int anchor = -1;
    bool hide_anchor = false;
};""",
     """struct StepPlan {
    StepSchedule steps;  // its freq and step pointers are not used: the run's own copies below
    std::vector<double> freq;
    std::vector<uint64_t> step;
    int anchor = -1;
    bool hide_anchor = false;
};"""),
    # publishing: a window of the table
    ("""// The run's result into its slot (interfaces.md, Section 13.2): the stepped table (run.rows, run.points columns, with
// `info`) or the impulse (run.impulse, with run.impulse_info), flagged RESF_COMPLETE by the command thread after the
// run, or RESF_PARTIAL by the worker while it measures.
void publish_result(FraRun& run, bool impulse, uint32_t flags, const FraResultInfo& info) {
    if (!run.results) return;""",
     """// The run's result into its slot (interfaces.md, Section 13.2): a window of the stepped table (run.table, with
// `info`) or the impulse (run.impulse, with run.impulse_info), flagged RESF_COMPLETE by the command thread after the
// run, or RESF_PARTIAL by the worker while it measures. The window is the newest kFraWindowColumns columns, or those
// from the first column the gateway lacks (run.want_from) when it is behind (plan Section 56).
void publish_result(FraRun& run, bool impulse, uint32_t flags, FraResultInfo info) {
    if (!run.results) return;
    const auto columns = static_cast<uint32_t>(run.table.size());
    uint32_t first = columns > kFraWindowColumns ? columns - kFraWindowColumns : 0u;
    const int64_t want = run.want_from.load(std::memory_order_relaxed);
    if (want >= 0 && want < static_cast<int64_t>(first)) first = static_cast<uint32_t>(want);
    const uint32_t width = std::min(kFraWindowColumns, columns - first);
    info.first_column = first;
    info.columns = columns;"""),
    ("""    b->points = impulse ? static_cast<uint32_t>(run.impulse.size()) : run.points;""",
     """    b->points = impulse ? static_cast<uint32_t>(run.impulse.size()) : width;"""),
    ("""        std::memcpy(b->pad, &info, sizeof(info));
        for (uint32_t row = 0; row < kFraRows; ++row)
            std::memcpy(results_values(b) + row * run.points, run.rows[row].data(), sizeof(float) * run.points);
    }""",
     """        std::memcpy(b->pad, &info, sizeof(info));
        float* v = results_values(b);
        for (uint32_t row = 0; row < kFraRows; ++row)
            for (uint32_t c = 0; c < width; ++c) v[row * width + c] = run.table[first + c][row];
    }"""),
    # the worker's per-point arrays and table
    ("""    const StepSchedule& s = plan.steps;
    std::vector<float> captured, rendered;""",
     """    const StepSchedule& s = plan.steps;
    const std::vector<double>& freq = plan.freq;
    const std::vector<uint64_t>& step_of = plan.step;
    std::vector<float> captured, rendered;"""),
    ("""    std::array<std::complex<double>, kFraMaxPoints + 1> h1{}, h2{};
    std::array<double, kFraMaxPoints + 1> coherence{};
    std::array<double, kFraMaxPoints + 1> thd_dbc{}, h2_dbc{}, h3_dbc{}, h4_dbc{}, snr_db{};
    snr_db.fill(kMissing);
    thd_dbc.fill(kMissing);
    h2_dbc.fill(kMissing);
    h3_dbc.fill(kMissing);
    h4_dbc.fill(kMissing);
    std::array<bool, kFraMaxPoints + 1> valid{};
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
            run.rows[10][col] = valid[k] ? static_cast<float>(snr_db[k]) : kMissing;
            usable += valid[k] ? 1u : 0u;
        }
        return usable;
    };""",
     """    // one value per step, any number of steps (plan Section 56)
    std::vector<std::complex<double>> h1(s.n), h2(s.n);
    std::vector<double> coherence(s.n, 0.0);
    std::vector<double> thd_dbc(s.n, kMissing), h2_dbc(s.n, kMissing), h3_dbc(s.n, kMissing), h4_dbc(s.n, kMissing),
        snr_db(s.n, kMissing);
    std::vector<char> valid(s.n, 0);
    run.first = pilot_index + s.prelude + s.settle;
    // Point k's column appended to run.table, H1 un-normalized (the reader divides by the 1 kHz value of the result's
    // info), so that a column never changes once published. A hidden 1 kHz point (outside the range) is not a column.
    const auto db = [](std::complex<double> h) { return static_cast<float>(20.0 * std::log10(std::abs(h))); };
    const auto deg = [](std::complex<double> h) { return static_cast<float>(std::arg(h) * 180.0 / kPi); };
    uint32_t usable = 0;
    const auto add_column = [&](uint32_t k) {
        if (plan.hide_anchor && static_cast<int>(k) == plan.anchor) return;
        const bool ok = valid[k] != 0;
        const bool pair = info.reference_channel >= 0 && ok;
        std::array<float, kFraRows> c;
        c[0] = static_cast<float>(freq[k]);
        c[1] = ok ? db(h1[k]) : kMissing;
        c[2] = ok ? deg(h1[k]) : kMissing;
        c[3] = pair ? db(h2[k]) : kMissing;
        c[4] = pair ? deg(h2[k]) : kMissing;
        c[5] = pair ? static_cast<float>(coherence[k]) : kMissing;
        c[6] = ok ? static_cast<float>(thd_dbc[k]) : kMissing;
        c[7] = ok ? static_cast<float>(h2_dbc[k]) : kMissing;
        c[8] = ok ? static_cast<float>(h3_dbc[k]) : kMissing;
        c[9] = ok ? static_cast<float>(h4_dbc[k]) : kMissing;
        c[10] = ok ? static_cast<float>(snr_db[k]) : kMissing;
        run.table.push_back(c);
        usable += ok ? 1u : 0u;
    };
    // the 1 kHz value the reader normalizes H1 by, in the result's info
    const auto with_norm = [&](FraResultInfo out, bool have) {
        out.normalized = have ? 1u : 0u;
        out.norm_db = have ? 20.0 * std::log10(std::abs(h1[plan.anchor])) : 0.0;
        out.norm_deg = have ? std::arg(h1[plan.anchor]) * 180.0 / kPi : 0.0;
        return out;
    };"""),
    ("""            valid[k] = fra_stepped_pair(captured.data() + alignment_channel, y, in_ch, s.dwell, s.step[k], &point);""",
     """            valid[k] = fra_stepped_pair(captured.data() + alignment_channel, y, in_ch, s.dwell, step_of[k], &point);"""),
    ("""                                         s.step[k], amplitude, 0, s.dwell, nullptr));
                SteppedPoint dist;
                if (fra_stepped_point(nullptr, 0, y, in_ch, 0, s.dwell, 0, 0, s.step[k], amplitude, 0, s.dwell, n_harm,""",
     """                                         step_of[k], amplitude, 0, s.dwell, nullptr));
                SteppedPoint dist;
                if (fra_stepped_point(nullptr, 0, y, in_ch, 0, s.dwell, 0, 0, step_of[k], amplitude, 0, s.dwell, n_harm,"""),
    ("""            valid[k] = fra_stepped_point(nullptr, 0, y, in_ch, s.settle, s.dwell, 0, 0, s.step[k], amplitude,""",
     """            valid[k] = fra_stepped_point(nullptr, 0, y, in_ch, s.settle, s.dwell, 0, 0, step_of[k], amplitude,"""),
    ("""                        std::polar(1.0, 2.0 * kPi * s.freq[k] * residual / run.rate);""",
     """                        std::polar(1.0, 2.0 * kPi * freq[k] * residual / run.rate);"""),
    ("""                keep_snr(fra_stepped_snr(nullptr, 0, y, in_ch, s.settle, s.dwell, 0, 0, s.step[k], amplitude, s.settle,""",
     """                keep_snr(fra_stepped_snr(nullptr, 0, y, in_ch, s.settle, s.dwell, 0, 0, step_of[k], amplitude, s.settle,"""),
    ("""        run.end = window + s.dwell;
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
    }""",
     """        run.end = window + s.dwell;
        add_column(k);
        run.done.store(k + 1, std::memory_order_relaxed);
        // The points so far as a partial result (the user's choice: not normalized until the 1 kHz point is measured;
        // the result's `normalized` says which).
        if (run.results) {
            const bool have_anchor = plan.anchor >= 0 && static_cast<uint32_t>(plan.anchor) <= k && valid[plan.anchor];
            publish_result(run, false, RESF_PARTIAL, with_norm(run.info, have_anchor));
        }
    }"""),
    ("""    const auto norm = plan.anchor >= 0 ? h1[plan.anchor] : std::complex<double>(1.0, 0.0);
    const uint32_t usable = pack(s.n, norm);
    if (usable == 0) {""",
     """    run.info = with_norm(run.info, plan.anchor >= 0);
    if (usable == 0) {"""),
    # the plan: no upper limit on the points; own copies of the schedule
    ("""    if (cfg.points < 2 || cfg.points >= kFraMaxPoints) return fit("Points: 2 to 127.");""",
     """    // any number of points (plan Section 56); refused only if the frequencies stop being distinct or memory runs out
    if (cfg.points < 2) return fit("Points: at least 2.");
    if (cfg.points > static_cast<int64_t>(UINT32_MAX) - 1) return fit("Too many points for the range.");"""),
    ("""    std::vector<double> freqs;
    for (int64_t k = 0; k < cfg.points; ++k)""",
     """    std::vector<double> freqs;
    try {
        freqs.reserve(static_cast<size_t>(cfg.points) + 1);
    } catch (const std::exception&) {
        return fit("No memory for that many points.");
    }
    for (int64_t k = 0; k < cfg.points; ++k)"""),
    ("""    source.steps->pilot = pilot;
    source.steps->prelude = prelude;
    plan.steps = *source.steps;
    return nullptr;""",
     """    source.steps->pilot = pilot;
    source.steps->prelude = prelude;
    plan.steps = *source.steps;
    plan.steps.freq = nullptr;  // the schedule belongs to the source: the run keeps its own copies
    plan.steps.step = nullptr;
    try {
        plan.freq.assign(source.steps->freq, source.steps->freq + source.steps->n);
        plan.step.assign(source.steps->step, source.steps->step + source.steps->n);
    } catch (const std::exception&) {
        return fit("No memory for that many points.");
    }
    return nullptr;"""),
    ("""    run.first = run.end = 0;
    run.points = 0;
    run.rate = fs;""",
     """    run.first = run.end = 0;
    run.table.clear();
    run.want_from.store(-1, std::memory_order_relaxed);
    try {
        if (!swept) run.table.reserve(steps.steps.n);
    } catch (const std::exception&) {
        return fit("No memory for that many points.");
    }
    run.rate = fs;"""),
    ("""    publish_result(run, !run.impulse.empty(), RESF_COMPLETE, run.info);
    run.results = held;
}""",
     """    publish_result(run, !run.impulse.empty(), RESF_COMPLETE, run.info);
    run.results = held;
}

void fra_want(FraRun& run, int64_t from, void* results) {
    run.want_from.store(from, std::memory_order_relaxed);
    // after the run (the worker joined): the command thread publishes the window asked for now
    if (from < 0 || !results || run.worker.joinable() || fra_active(run) || !run.impulse.empty() ||
        from >= static_cast<int64_t>(run.table.size()))
        return;
    const bool complete = run.state.load(std::memory_order_acquire) == FRA_COMPLETE;
    void* const held = run.results;
    run.results = results;
    publish_result(run, false, complete ? RESF_COMPLETE : RESF_PARTIAL, run.info);
    run.results = held;
}"""),
])

patch("engine/apps/engine_main.cpp", [
    ("""                FraRunState phase = fra.state.load(std::memory_order_acquire);
                if (phase != FRA_ALIGNING && phase != FRA_MEASURING && phase != FRA_ANALYZING)
                    fra_poll(fra, queue, host.results);""",
     """                FraRunState phase = fra.state.load(std::memory_order_acquire);
                if (phase != FRA_ALIGNING && phase != FRA_MEASURING && phase != FRA_ANALYZING)
                    fra_poll(fra, queue, host.results);
                // iargs[0]: 1 + the first column of the stepped table the caller lacks, 0 for none (plan Section 56)
                fra_want(fra, r->iargs[0] > 0 ? r->iargs[0] - 1 : -1, host.results);"""),
])

patch("notes/framework/scripts_archive/engine_diagnostics/loopback_probe.cpp", [
    ("""    return o->steps >= 1 && o->steps <= kMaxSteps && o->fmin > 0""",
     """    return o->steps >= 1 && o->fmin > 0"""),
])

patch("frontend/scm_client/layout.py", [
    ("""# 5 added slot 9, the scope's triggered average at full rate, after the others, plan Section 52
""",
     """# 5 added slot 9, the scope's triggered average at full rate, after the others, plan Section 52
# 6 carries the stepped-sine table in windows (FraResultInfo's first_column, columns and norm), plan Section 56
"""),
    ("RESULTS_VERSION = 5  # the results mapping", "RESULTS_VERSION = 6  # the results mapping"),
])
