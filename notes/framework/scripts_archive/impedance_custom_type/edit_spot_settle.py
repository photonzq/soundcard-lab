"""Spot readings before the lock-in has settled are discarded (impedance_plan.md, Section 9.4; the user's request and
choices: the lock-in's own settled point, 99 % of a step, which for the spot's 4 poles is 10.0 time constants; the
mean left out of them in the engine, for every demodulator).

- engine/src/lockin.cpp: an output enters the statistics window (the mean and the standard deviation) only when it is
  settled, and for a ratio when its divisor is settled too, the rule Auto phase already follows;
- frontend/web/lockin.js: the statistics table shows "-" for a demodulator that is still settling (it has no settled
  outputs yet, and the engine's mean of none is 0);
- gateway/src/impedance.cpp: the capture indices of each spot run before its first settled reading are kept, and the
  spot CSV from the lock-in history leaves those frames out; impedance.h gains impedance_spot_frame_kept for the check;
- frontend/web/impedance.js: a spot reading that is not settled enters neither the strip chart nor the page's CSV, and
  the table shows "-" while the reading settles;
- checks: engine/diagnostics/dsp_checks.cpp (the statistics from settled outputs only), gateway/checks/impedance_check.cpp
  (the frames kept and left out), frontend/checks/impedance_page_check.js (strip and table while settling).
Each replacement must find its text exactly once; refuses to run twice. Run from the repository root.
"""
from pathlib import Path

EDITS = []


def edit(path, old, new):
    EDITS.append((path, old, new))


edit("engine/src/lockin.cpp",
     "            if (d->hist && whole[j]) {  // an output without a value stays out of the statistics\n",
     "            // an output without a value stays out of the statistics, and so does one before the filter has settled\n"
     "            // (for a ratio, its divisor too): the mean and the spread start at the settled point, 99 % of a step\n"
     "            // (kSettle99; impedance_plan.md, Section 9.4, the user's choice)\n"
     "            if (d->hist && whole[j] && settled_at(k, d, idx) &&\n"
     "                (d->cfg.ratio_to < 0 || settled_at(k, &k->d[d->cfg.ratio_to], idx))) {\n")

edit("engine/diagnostics/dsp_checks.cpp",
     "static void check_lockin_stats() {\n",
     "// The statistics take only settled outputs (impedance_plan.md, Section 9.4): a tone switched on at once into a demodulator\n"
     "// just set (4 poles, tau 50 ms: settled after 10.045 tau = 0.502 s), at 100 outputs per second. Before the settled\n"
     "// point no output is held; 0.8 s after the start about 30 are, and their mean is within 1 % of A / sqrt 2, where the\n"
     "// mean of every output since the start would lie far below it.\n"
     "static void check_lockin_stats_settled() {\n"
     "    std::printf(\"lock-in: statistics from settled outputs only\\n\");\n"
     "    const double fs = kFs, f = 1000.0, A = 0.2;\n"
     "    LockinBank k;\n"
     "    lockin_init(&k, fs, 1);\n"
     "    DemodConfig c = demod_defaults();  // 4 poles, tau 50 ms, window 1 s\n"
     "    c.ref = REF_OSCILLATOR;\n"
     "    c.freq = f;\n"
     "    lockin_set_demod(&k, 0, &c, nullptr, nullptr);\n"
     "    lockin_set_rate(&k, 100.0);\n"
     "    uint64_t next = 0;\n"
     "    auto feed = [&](double seconds) {\n"
     "        const uint64_t n = static_cast<uint64_t>(seconds * fs);\n"
     "        std::vector<float> x(n);\n"
     "        for (uint64_t i = 0; i < n; ++i)\n"
     "            x[i] = static_cast<float>(A * std::sin(2.0 * kPiD * f * static_cast<double>(next + i) / fs));\n"
     "        std::vector<LockinOutput> o(n / k.D + 16);\n"
     "        for (uint64_t i = 0; i < n; i += 480)\n"
     "            lockin_feed(&k, x.data() + i, next + i, std::min<uint64_t>(480, n - i), o.data(), static_cast<uint32_t>(o.size()));\n"
     "        next += n;\n"
     "    };\n"
     "    double mx, my;\n"
     "    feed(0.4);\n"
     "    check(\"0.4 s after the start, before the settled point: settled (0 = no)\", lockin_settled(&k, 0), 0, 0);\n"
     "    check(\"0.4 s after the start: no output held in the statistics\", k.d[0].hcount, 0, 0);\n"
     "    feed(0.4);\n"
     "    lockin_stats(&k, 0, &mx, &my, nullptr, nullptr);\n"
     "    check(\"0.8 s after the start: settled (1 = yes)\", lockin_settled(&k, 0), 1, 0);\n"
     "    check(\"0.8 s: the outputs held, those after the settled point at 0.502 s (28 to 30)\", k.d[0].hcount, 29, 2);\n"
     "    check(\"0.8 s: their mean X within 1 % of A / sqrt 2 (relative)\", mx / (A / std::sqrt(2.0)) - 1.0, 0.0, 0.01);\n"
     "    lockin_free(&k);\n"
     "}\n\n"
     "static void check_lockin_stats() {\n")
edit("engine/diagnostics/dsp_checks.cpp",
     "    check_lockin_stats();\n",
     "    check_lockin_stats();\n    check_lockin_stats_settled();\n")

# check_stats_kept's tone lengthened: its filter settles only after 4.6 s (the reference changed with the behaviour)
edit("engine/diagnostics/dsp_checks.cpp",
     '    std::printf("lock-in: statistics kept while the output rate stays\\n");\n    const double fs = kFs;\n    std::vector<float> x(kFs);\n    for (uint32_t i = 0; i < kFs; ++i) x[i] = static_cast<float>(0.3 * std::sin(2.0 * kPiD * 1000.0 * i / fs));\n',
     '    std::printf("lock-in: statistics kept while the output rate stays\\n");\n    const double fs = kFs;\n    // 6 s of the tone: one pole of 1 s settles to 99 % in 4.6 s, and the statistics take only settled outputs\n    // (impedance_plan.md, Section 9.4), so the window of 1 s is full of them\n    std::vector<float> x(6 * kFs);\n    for (uint32_t i = 0; i < 6 * kFs; ++i) x[i] = static_cast<float>(0.3 * std::sin(2.0 * kPiD * 1000.0 * i / fs));\n')
edit("engine/diagnostics/dsp_checks.cpp",
     '    check("demodulator 1: outputs in its statistics after 1 s at 100 Hz", before, 100.0, 1.0);\n',
     '    check("demodulator 1: outputs in its statistics after 6 s at 100 Hz (the 1 s window)", before, 100.0, 1.0);\n')

edit("frontend/web/lockin.js",
     "        // no data: the row stays, its values \"-\" (LCK-7)\n"
     "        const val = t => (staleSince ? \"-\" : t);\n",
     "        // no data: the row stays, its values \"-\" (LCK-7); and while it settles, since the statistics take only\n"
     "        // settled outputs (impedance_plan.md, Section 9.4) and the mean of none reads 0\n"
     "        const val = t => (staleSince || !d.settled ? \"-\" : t);\n")

S = "gateway/src/impedance.cpp"
edit(S,
     "static bool g_spot_on, g_spot_tone_was_on;\n",
     "static bool g_spot_on, g_spot_tone_was_on;\n"
     "// The spot runs' readings before they settled, as capture indices [from, to) of the lock-in's outputs, which the spot\n"
     "// CSV from the history leaves out (impedance_plan.md, Section 9.4): a run's span starts after the newest index of\n"
     "// the run before it and ends at its first settled reading (or its last reading, when it stopped before settling).\n"
     "static std::vector<std::pair<int64_t, int64_t>> g_spot_unsettled;\n"
     "static int64_t g_spot_from = INT64_MIN, g_spot_newest = INT64_MIN;\n"
     "static bool g_spot_settled_seen = true;\n")
edit(S,
     "static void spot_stop(bool quiet) {\n",
     "static void spot_unsettled_add(int64_t from, int64_t to) {\n"
     "    if (to <= from) return;\n"
     "    g_spot_unsettled.emplace_back(from, to);\n"
     "    if (g_spot_unsettled.size() > 4096) g_spot_unsettled.erase(g_spot_unsettled.begin());\n"
     "}\n\n"
     "// a spot run begins: its unsettled span starts after the newest index of the run before it\n"
     "static void spot_run_begin() {\n"
     "    g_spot_from = g_spot_newest == INT64_MIN ? INT64_MIN : g_spot_newest + 1;\n"
     "    g_spot_settled_seen = false;\n"
     "}\n\n"
     "bool impedance_spot_frame_kept(int64_t index) {\n"
     "    for (const auto& s : g_spot_unsettled)\n"
     "        if (index >= s.first && index < s.second) return false;\n"
     "    return true;\n"
     "}\n\n"
     "static void spot_stop(bool quiet) {\n"
     "    // a run stopped before it settled: every reading it gave is left out\n"
     "    if (g_spot_on && !g_spot_settled_seen && g_spot_newest != INT64_MIN) spot_unsettled_add(g_spot_from, g_spot_newest + 1);\n"
     "    g_spot_settled_seen = true;\n")
edit(S,
     "        g_spot_on = true;\n        g_spot_last.clear();\n",
     "        spot_run_begin();\n"
     "        g_spot_on = true;\n        g_spot_last.clear();\n")
edit(S,
     "    if (d == nullptr || !mtruth(jget(d, \"enabled\"))) return;\n"
     "    double f = jnum(d, \"ref_hz\", kNaN);\n",
     "    if (d == nullptr || !mtruth(jget(d, \"enabled\"))) return;\n"
     "    // the run's readings until its first settled one are marked for the history's spot CSV (Section 9.4)\n"
     "    const int64_t index = jint(d, \"index\", -1);\n"
     "    const bool settled = mtruth(jget(d, \"settled\"));\n"
     "    if (index >= 0) {\n"
     "        if (!g_spot_settled_seen && settled) {\n"
     "            spot_unsettled_add(g_spot_from, index);\n"
     "            g_spot_settled_seen = true;\n"
     "        }\n"
     "        g_spot_newest = index;\n"
     "    }\n"
     "    double f = jnum(d, \"ref_hz\", kNaN);\n")
edit(S,
     "    std::string input_type, mode, set_name, used_text;\n"
     "    double input_ohm = 0.0;\n"
     "    double f = 0.0, t0 = std::nan(\"\");\n",
     "    std::string input_type, mode, set_name, used_text;\n"
     "    double input_ohm = 0.0;\n"
     "    double f = 0.0, t0 = std::nan(\"\");\n"
     "    std::vector<std::pair<int64_t, int64_t>> unsettled;  // the spot runs' readings before they settled (9.4)\n")
edit(S,
     "        input_type = g_cfg.input_type;\n"
     "        input_ohm = g_cfg.input_ohm;\n",
     "        input_type = g_cfg.input_type;\n"
     "        input_ohm = g_cfg.input_ohm;\n"
     "        unsettled = g_spot_unsettled;\n")
edit(S,
     "                      \"# no settled, overload, mean or flags columns: the recording holds the ratio only\\r\\n\" +\n",
     "                      \"# no settled, overload, mean or flags columns: the recording holds the ratio only; the frames of \"\n"
     "                      \"each spot measurement before the lock-in settled (99 % of a step, 10 time constants of its 4 \"\n"
     "                      \"poles) are left out\\r\\n\" +\n")
edit(S,
     "    lkd_each_frame(view, kSpotDemods[0], [&](int64_t i, float x, float y) {\n"
     "        idx.push_back(i);\n",
     "    lkd_each_frame(view, kSpotDemods[0], [&](int64_t i, float x, float y) {\n"
     "        for (const auto& s : unsettled)\n"
     "            if (i >= s.first && i < s.second) return true;  // before that spot run settled (Section 9.4)\n"
     "        idx.push_back(i);\n")
edit(S,
     "void impedance_set_spot_on(bool on) { g_spot_on = on; }\n",
     "void impedance_set_spot_on(bool on) {\n"
     "    if (on && !g_spot_on) spot_run_begin();  // a run begins for the stand-in too (Section 9.4)\n"
     "    g_spot_on = on;\n"
     "}\n")
edit("gateway/src/impedance.h",
     "bool impedance_has_result();\n",
     "bool impedance_has_result();\n"
     "// Whether the spot CSV from the lock-in history keeps the frame at capture index `index`: not when it lies within a spot\n"
     "// run before that run's first settled reading (impedance_plan.md, Section 9.4).\n"
     "bool impedance_spot_frame_kept(int64_t index);\n")

edit("frontend/web/impedance.js",
     "function showSpot(m) {\n"
     "    spot = m;\n"
     "    spotAt = Date.now();\n"
     "    strip.push([m.time, m]);\n"
     "    while (strip.length && strip[0][0] < m.time - KEEP_S) strip.shift();\n"
     "    spotTable(m, false);\n",
     "function showSpot(m) {\n"
     "    spot = m;\n"
     "    spotAt = Date.now();\n"
     "    // a reading before the lock-in settled (99 % of a step, 10 time constants of its 4 poles) is discarded: not in\n"
     "    // the strip chart nor the CSV, and the table shows \"-\" while it settles (impedance_plan.md, Section 9.4)\n"
     "    if (m.settled) strip.push([m.time, m]);\n"
     "    while (strip.length && strip[0][0] < m.time - KEEP_S) strip.shift();\n"
     "    spotTable(m, !m.settled);\n")
edit("frontend/web/impedance.js",
     "    spotTable(spot, !stopped);\n",
     "    spotTable(spot, !stopped || !spot.settled);  // a reading that never settled is not shown (Section 9.4)\n")

K = "gateway/checks/impedance_check.cpp"
edit(K,
     "    send(R\"({\"type\":\"impedance\",\"action\":\"settings\",\"input_type\":\"line\"})\");\n"
     "}\n",
     "    send(R\"({\"type\":\"impedance\",\"action\":\"settings\",\"input_type\":\"line\"})\");\n"
     "}\n\n"
     "// A lock-in snapshot of the spot's demodulators (7 and 8 of the lock-in) at capture index `index`, settled or not.\n"
     "static void spot_snapshot(int64_t index, bool settled) {\n"
     "    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);\n"
     "    yyjson_mut_val* snap = yyjson_mut_obj(d);\n"
     "    yyjson_mut_val* ds = yyjson_mut_arr(d);\n"
     "    for (int j = 0; j < 8; ++j) {\n"
     "        yyjson_mut_val* o = yyjson_mut_obj(d);\n"
     "        jset_bool(d, o, \"enabled\", j >= 6);\n"
     "        jset_bool(d, o, \"settled\", settled);\n"
     "        jset_num(d, o, \"ref_hz\", 1000.0);\n"
     "        jset_num(d, o, \"x\", 0.5);\n"
     "        jset_num(d, o, \"y\", 0.0);\n"
     "        jset_num(d, o, \"mean_x\", 0.5);\n"
     "        jset_num(d, o, \"mean_y\", 0.0);\n"
     "        jset_num(d, o, \"std_x\", 0.0);\n"
     "        jset_num(d, o, \"std_y\", 0.0);\n"
     "        jset_int(d, o, \"index\", index);\n"
     "        yyjson_mut_arr_append(ds, o);\n"
     "    }\n"
     "    jset_val(d, snap, \"demods\", ds);\n"
     "    impedance_on_lockin(snap);\n"
     "    yyjson_mut_doc_free(d);\n"
     "}\n\n"
     "// The spot's readings before it settled are left out of the history's spot CSV (impedance_plan.md, Section 9.4): with\n"
     "// the spot mode on (stood in), snapshots unsettled at 1000 and 2000 and settled from 3000 mark the run's span before\n"
     "// 3000; a second run that stops at 6000 before it settles marks its whole span after the first run's newest index.\n"
     "static void spot_settling() {\n"
     "    std::printf(\"--- 6. Spot readings before the lock-in settled\\n\");\n"
     "    auto send = [](const std::string& body) {\n"
     "        Msg m;\n"
     "        if (msg_parse(body.data(), body.size(), &m)) {\n"
     "            m.page = 1;\n"
     "            gw_handle(\"impedance\", &m);\n"
     "            msg_free(&m);\n"
     "        }\n"
     "    };\n"
     "    impedance_set_spot_on(true);  // a run begins, without the tone and the lock-in\n"
     "    spot_snapshot(1000, false);\n"
     "    spot_snapshot(2000, false);\n"
     "    spot_snapshot(3000, true);\n"
     "    spot_snapshot(4000, true);\n"
     "    check_int(\"first run: a frame at 1500, before it settled, left out (0 = left out)\",\n"
     "              impedance_spot_frame_kept(1500) ? 1 : 0, 0);\n"
     "    check_int(\"first run: a frame at 3000, its first settled reading, kept (1 = kept)\", impedance_spot_frame_kept(3000) ? 1 : 0, 1);\n"
     "    check_int(\"first run: a frame at 3500 kept (1 = kept)\", impedance_spot_frame_kept(3500) ? 1 : 0, 1);\n"
     "    send(R\"({\"type\":\"impedance\",\"action\":\"spot_stop\"})\");\n"
     "    impedance_set_spot_on(true);  // the second run, stopped before it settles\n"
     "    spot_snapshot(5000, false);\n"
     "    spot_snapshot(6000, false);\n"
     "    send(R\"({\"type\":\"impedance\",\"action\":\"spot_stop\"})\");\n"
     "    check_int(\"second run, stopped unsettled: a frame at 4500, after the first run, left out (0 = left out)\",\n"
     "              impedance_spot_frame_kept(4500) ? 1 : 0, 0);\n"
     "    check_int(\"second run: a frame at 6000, its last reading, left out (0 = left out)\",\n"
     "              impedance_spot_frame_kept(6000) ? 1 : 0, 0);\n"
     "    check_int(\"the first run's settled frame at 4000 still kept (1 = kept)\", impedance_spot_frame_kept(4000) ? 1 : 0, 1);\n"
     "}\n")
edit(K,
     "    custom_type();\n    gw_unlock();\n",
     "    custom_type();\n    spot_settling();\n    gw_unlock();\n")

C = "frontend/checks/impedance_page_check.js"
edit(C,
     "deliver(spot({settled: false}));\n"
     "check(`settling: shrink kept and the caution colour (\"${info.className}\"; 1 = yes)`,\n",
     "const stripBefore = vm.runInContext(\"strip.length\", sandbox);\n"
     "deliver(spot({settled: false}));\n"
     "// a reading before the lock-in settled is discarded (impedance_plan.md, Section 9.4)\n"
     "check(\"settling: the reading not added to the strip chart (readings added)\", vm.runInContext(\"strip.length\", sandbox) - stripBefore, 0, 0);\n"
     "check(\"settling: the table shows '-' for its values (1 = no number of the reading)\",\n"
     "      /<td class=\"num\">-<\\/td>/.test($(\"spot-table\").innerHTML) && !/100\\.00/.test($(\"spot-table\").innerHTML) ? 1 : 0, 1, 0);\n"
     "check(`settling: shrink kept and the caution colour (\"${info.className}\"; 1 = yes)`,\n")


def main():
    if "check_lockin_stats_settled" in Path("engine/diagnostics/dsp_checks.cpp").read_text(encoding="utf-8"):
        raise SystemExit("the change is there already: nothing written")
    texts = {}
    for path, old, new in EDITS:
        if path not in texts:
            raw = Path(path).read_bytes().decode("utf-8")
            texts[path] = [raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"]
        if texts[path][0].count(old) != 1:
            raise SystemExit(f"{path}: the text occurs {texts[path][0].count(old)} times, expected 1; nothing written:\n{old}")
        texts[path][0] = texts[path][0].replace(old, new)
    for path, (t, nl) in texts.items():
        Path(path).write_bytes(t.replace("\n", nl).encode("utf-8"))
        print(f"{path}: edited")


if __name__ == "__main__":
    main()
