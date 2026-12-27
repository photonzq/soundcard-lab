"""Finding 1 of fra_impulse_review.md, options B and D, the gateway's part (the engine's is fix_finding1_engine_bd.py).

B: the start sends the margins below and above the analysis band in command 73's iargs[0] (bits 17 to 26 and 27 to 36,
hundredths of an octave; a margin outside 0 to 10.23 octaves goes as 10.23, which the engine refuses by name, so that
one message names the limit); iargs[0] of command 73 is no longer held to 32 bits. The FRA settings keep
excite_below_oct and excite_above_oct (defaults 0), and the presets save and load them. The impulse result's band played
is read and sent with fra_impulse; the harmonics of a synchronised sweep take their rate, the highest harmonic and each
harmonic's range from the band played, the frequencies they are read at from the analysis band.

D: the impulse result's unity channel (RESF_UNITY) is read; fra_impulse_gate puts the unity path, delayed to the
impulse's peak, through the same gate with its phase origin at the peak, and its gain and phase go with the gated curve
as gate_error_db and gate_error_deg (none when the gate leaves out the peak or there is no unity channel).

Checks: fra_check (the margins' packing, the unity channel and the band read, the gate error for a unity path without a
band limit and one of 1 + 0.5 z^-1, none without the peak or the channel, the message's fields); sweep_harmonics_check
(a sweep played beyond the analysis band read with the right rate and levels); preset_check (the settings keep the
margins).
Usage: python fix_finding1_gateway_bd.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
staged = {}  # every file's new text, written only once every edit of every file has matched


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: {n} matches for {old[:70]!r}; nothing written")
        s = s.replace(old, new)
    staged[p] = (s.replace("\n", "\r\n") if crlf else s).encode("utf-8")
    print(rel, len(pairs), "edits staged")


# --- fra_calc.h -------------------------------------------------------------------------------------------------------
edit("gateway/src/fra_calc.h", [
    ("    std::vector<float> noise;  // the noise impulse on the same frames (the slot's second channel), or empty (plan 43)\n"
     "};\n",
     "    std::vector<float> noise;  // the noise impulse on the same frames (the slot's second channel), or empty (plan 43)\n"
     "    // The unity path's impulse on the same frames (the slot's last channel, flagged RESF_UNITY), or empty: what the\n"
     "    // engine's division gives for its reference divided by itself, which the gate cuts as it cuts the impulse to give\n"
     "    // the gate's own error (fra_impulse_review.md, finding 1, option D).\n"
     "    std::vector<float> unity;\n"
     "    // The band the excitation played and the division regularised over (layout version 16): low_hz to high_hz, the\n"
     "    // analysis band, widened by the margins asked for (option B). A synchronised sweep's rate follows from it.\n"
     "    double excite_low_hz = 0.0, excite_high_hz = 0.0;\n"
     "};\n"),
    ("    // +-1/12 octave (at least the bin and its two neighbours); empty when the impulse has no noise impulse.\n"
     "    std::vector<double> snr_db;\n"
     "};\n",
     "    // +-1/12 octave (at least the bin and its two neighbours); empty when the impulse has no noise impulse.\n"
     "    std::vector<double> snr_db;\n"
     "    // The gate's own error at each point (fra_impulse_review.md, finding 1, option D): the gain in dB and the phase in\n"
     "    // degrees of the impulse's unity path, delayed to the impulse's peak, through the same gate with its phase origin\n"
     "    // at the peak; empty when the impulse has no unity path or the gate leaves out the peak.\n"
     "    std::vector<double> gate_error_db, gate_error_deg;\n"
     "};\n"),
])

# --- fra_calc.cpp -----------------------------------------------------------------------------------------------------
edit("gateway/src/fra_calc.cpp", [
    ("        std::memcpy(out->noise.data(), r.f32() + r.h.points, static_cast<size_t>(r.h.points) * sizeof(float));\n"
     "    }\n",
     "        std::memcpy(out->noise.data(), r.f32() + r.h.points, static_cast<size_t>(r.h.points) * sizeof(float));\n"
     "    }\n"
     "    // the unity path's impulse, the last channel with RESF_UNITY (fra_impulse_review.md, finding 1)\n"
     "    out->unity.clear();\n"
     "    if (unity_rows && r.h.channels >= 2 &&\n"
     "        r.values.size() >= static_cast<size_t>(r.h.channels) * r.h.points * sizeof(float)) {\n"
     "        out->unity.resize(r.h.points);\n"
     "        std::memcpy(out->unity.data(), r.f32() + static_cast<size_t>(r.h.channels - 1) * r.h.points,\n"
     "                    static_cast<size_t>(r.h.points) * sizeof(float));\n"
     "    }\n"
     "    // the band played (layout version 16), the analysis band where it is 0\n"
     "    out->excite_low_hz = info.excite_low_hz > 0.0f ? info.excite_low_hz : info.low_hz;\n"
     "    out->excite_high_hz = info.excite_high_hz > 0.0f ? info.excite_high_hz : info.high_hz;\n"),
    ("    jset_num(d, o, \"high_hz\", imp.high_hz);\n"
     "    jset_num(d, o, \"sweep_s\", imp.sweep_s);\n",
     "    jset_num(d, o, \"high_hz\", imp.high_hz);\n"
     "    // the band the excitation played, beyond the analysis band with margins (fra_impulse_review.md, finding 1)\n"
     "    if (imp.excite_low_hz > 0.0 && imp.excite_high_hz > 0.0) {\n"
     "        jset_num(d, o, \"excite_low_hz\", imp.excite_low_hz);\n"
     "        jset_num(d, o, \"excite_high_hz\", imp.excite_high_hz);\n"
     "    }\n"
     "    jset_num(d, o, \"sweep_s\", imp.sweep_s);\n"),
    ("            res.snr_db[k] = mean > 0.0 && signal > 0.0 ? 10.0 * std::log10(signal / mean) : kNaN;\n"
     "        }\n"
     "    }\n"
     "    return res;\n"
     "}\n",
     "            res.snr_db[k] = mean > 0.0 && signal > 0.0 ? 10.0 * std::log10(signal / mean) : kNaN;\n"
     "        }\n"
     "    }\n"
     "    // The gate's own error (fra_impulse_review.md, finding 1, option D). The unity path's impulse is even about lag 0;\n"
     "    // delayed to the impulse's peak it is what a device that is a pure delay there would give, and through the same\n"
     "    // gate, with its phase origin at that peak whatever the measurement's origin, its gain and phase are what the gate\n"
     "    // alone makes of the band-limited impulse. None when the gate leaves out the peak: an echo gated alone has no\n"
     "    // such reference.\n"
     "    if (imp.unity.size() == imp.samples.size() && start <= imp.peak_frame && imp.peak_frame < end) {\n"
     "        FraImpulse u = {};\n"
     "        u.low_hz = imp.low_hz;\n"
     "        u.high_hz = imp.high_hz;\n"
     "        u.sample_rate = imp.sample_rate;\n"
     "        u.first_frame = imp.first_frame;\n"
     "        u.end_frame = imp.end_frame;\n"
     "        u.peak_frame = imp.peak_frame;\n"
     "        const auto count = static_cast<int64_t>(imp.samples.size());\n"
     "        const int64_t d = imp.peak_frame;  // u at frame t holds the unity path's value at frame t - d\n"
     "        u.samples.assign(imp.samples.size(), 0.0f);\n"
     "        for (int64_t t = std::max<int64_t>(0, d); t < std::min<int64_t>(count, count + d); ++t)\n"
     "            u.samples[static_cast<size_t>(t)] = imp.unity[static_cast<size_t>(t - d)];\n"
     "        const FraGateResult ug = fra_impulse_gate(u, start_ms, end_ms, taper_ms, true);\n"
     "        if (ug.ok && ug.freq_hz.size() == res.freq_hz.size()) {\n"
     "            res.gate_error_db = ug.mag_db;\n"
     "            res.gate_error_deg = ug.unwrapped_phase_deg;\n"
     "        }\n"
     "    }\n"
     "    return res;\n"
     "}\n"),
    ("    if (!g.snr_db.empty()) jset_val(d, o, \"snr_db\", push_row(g.snr_db));  // plan Section 45.6\n",
     "    if (!g.snr_db.empty()) jset_val(d, o, \"snr_db\", push_row(g.snr_db));  // plan Section 45.6\n"
     "    if (!g.gate_error_db.empty()) {  // the gate's own error (fra_impulse_review.md, finding 1, option D)\n"
     "        jset_val(d, o, \"gate_error_db\", push_row(g.gate_error_db));\n"
     "        jset_val(d, o, \"gate_error_deg\", push_row(g.gate_error_deg));\n"
     "    }\n"),
])

# --- fra.cpp: the margins in command 73 -------------------------------------------------------------------------------
edit("gateway/src/fra.cpp", [
    ("            if (ok_args && mstr_is(m, \"level\", \"rms\")) a0 |= int64_t{1} << 16;\n",
     "            if (ok_args && mstr_is(m, \"level\", \"rms\")) a0 |= int64_t{1} << 16;\n"
     "            // bits 17 to 26 and 27 to 36: the excitation's margins below and above the analysis band in hundredths of\n"
     "            // an octave (fra_impulse_review.md, finding 1, option B); absent, none. A margin outside 0 to 10.23\n"
     "            // octaves goes as 10.23, which the engine refuses by name, as it does any margin above 4 octaves.\n"
     "            const auto margin = [m](const char* key) -> int64_t {\n"
     "                const double v = mnum(m, key, 0.0);\n"
     "                return v >= 0.0 && v <= 10.23 ? static_cast<int64_t>(std::llround(v * 100.0)) : 1023;\n"
     "            };\n"
     "            a0 |= margin(\"excite_below_oct\") << 17 | margin(\"excite_above_oct\") << 27;\n"),
    ("        ok_args = ok_args && in_i32(a0) && in_i32(out_ch) && in_i32(resp_ch) && in_i32(ref_ch);\n",
     "        // command 73's iargs[0] is built here from checked parts, the margins above bit 31\n"
     "        ok_args = ok_args && (swept || in_i32(a0)) && in_i32(out_ch) && in_i32(resp_ch) && in_i32(ref_ch);\n"),
])

# --- sweep_harmonics.cpp: the sweep's own band --------------------------------------------------------------------------
edit("gateway/src/sweep_harmonics.cpp", [
    ("    const double f1 = imp.low_hz, f2 = imp.high_hz, fs = static_cast<double>(imp.sample_rate);\n"
     "    const double L = sweep_rate_constant(f1, f2, imp.sweep_s);\n",
     "    const double f1 = imp.low_hz, f2 = imp.high_hz, fs = static_cast<double>(imp.sample_rate);\n"
     "    // The sweep's own band s1 to s2 sets its rate and where each harmonic is excited; with margins it reaches beyond\n"
     "    // the analysis band f1 to f2, at whose frequencies the levels are read (fra_impulse_review.md, finding 1, B).\n"
     "    const double s1 = imp.excite_low_hz > 0.0 ? imp.excite_low_hz : f1;\n"
     "    const double s2 = imp.excite_high_hz > 0.0 ? imp.excite_high_hz : f2;\n"
     "    const double L = sweep_rate_constant(s1, s2, imp.sweep_s);\n"),
    ("    const double ratio = f2 / f1;\n"
     "    const int K = ratio >= 6.0 ? 5 : static_cast<int>(std::floor(ratio));\n",
     "    const double ratio = f2 / f1;\n"
     "    // the highest harmonic the sweep excites while its fundamental lies in the analysis band: s2 / f1\n"
     "    const double reach = s2 / f1;\n"
     "    const int K = reach >= 6.0 ? 5 : static_cast<int>(std::floor(reach));\n"),
    ("    const double f_lo = std::max(f1 * std::exp(kFadeS / L), f1 + 5.0 / (w + p));\n",
     "    const double f_lo = std::max(s1 * std::exp(kFadeS / L), s1 + 5.0 / (w + p));\n"),
    ("        hk.high_hz = f2 * std::exp(-kFadeS / L) / k;\n",
     "        hk.high_hz = s2 * std::exp(-kFadeS / L) / k;\n"),
])

# --- the FRA settings' defaults and the presets ---------------------------------------------------------------------------
edit("gateway/src/state_defaults.inc", [
    ("        R\"json(\"dwell_ms\":240.0,\"sweep_s\":2.0,\"order\":15,\"repeats\":4,\"timeout_s\":10.0,\"trigger_level\":0.05,)json\"\n",
     "        R\"json(\"dwell_ms\":240.0,\"sweep_s\":2.0,\"order\":15,\"repeats\":4,\"timeout_s\":10.0,\"trigger_level\":0.05,)json\"\n"
     "        R\"json(\"excite_below_oct\":0.0,\"excite_above_oct\":0.0,)json\"\n"),
])
edit("gateway/src/preset.cpp", [
    ("    keys(d, s, f, {\"normalize\", \"low_hz\", \"high_hz\", \"points\", \"level_dbfs\", \"level\", \"settle_ms\", \"dwell_ms\", \"sweep_s\",\n"
     "                   \"order\", \"repeats\", \"trigger_level\", \"timeout_s\", \"tail_s\", \"align_s\", \"filtered\", \"gate\", \"refine\",\n"
     "                   \"auto_level\", \"fit\"});\n",
     "    keys(d, s, f, {\"normalize\", \"low_hz\", \"high_hz\", \"points\", \"level_dbfs\", \"level\", \"settle_ms\", \"dwell_ms\", \"sweep_s\",\n"
     "                   \"order\", \"repeats\", \"trigger_level\", \"timeout_s\", \"tail_s\", \"excite_below_oct\", \"excite_above_oct\",\n"
     "                   \"align_s\", \"filtered\", \"gate\", \"refine\", \"auto_level\", \"fit\"});\n"),
    ("                           \"points\", \"level_dbfs\", \"level\", \"settle_ms\", \"dwell_ms\", \"sweep_s\", \"order\", \"repeats\",\n"
     "                           \"trigger_level\", \"timeout_s\", \"tail_s\", \"align_s\", \"filtered\", \"gate\", \"sti\", \"refine\",\n"
     "                           \"auto_level\", \"fit\"});\n",
     "                           \"points\", \"level_dbfs\", \"level\", \"settle_ms\", \"dwell_ms\", \"sweep_s\", \"order\", \"repeats\",\n"
     "                           \"trigger_level\", \"timeout_s\", \"tail_s\", \"excite_below_oct\", \"excite_above_oct\", \"align_s\",\n"
     "                           \"filtered\", \"gate\", \"sti\", \"refine\", \"auto_level\", \"fit\"});\n"),
    ("        keys(o.d, st, x, {\"method\", \"normalize\", \"low_hz\", \"high_hz\", \"points\", \"level_dbfs\", \"level\", \"settle_ms\",\n"
     "                          \"dwell_ms\", \"sweep_s\", \"order\", \"repeats\", \"trigger_level\", \"timeout_s\", \"tail_s\", \"align_s\",\n"
     "                          \"filtered\", \"gate\", \"refine\", \"auto_level\", \"fit\"});\n",
     "        keys(o.d, st, x, {\"method\", \"normalize\", \"low_hz\", \"high_hz\", \"points\", \"level_dbfs\", \"level\", \"settle_ms\",\n"
     "                          \"dwell_ms\", \"sweep_s\", \"order\", \"repeats\", \"trigger_level\", \"timeout_s\", \"tail_s\",\n"
     "                          \"excite_below_oct\", \"excite_above_oct\", \"align_s\", \"filtered\", \"gate\", \"refine\",\n"
     "                          \"auto_level\", \"fit\"});\n"),
])

# --- fra_check.cpp ----------------------------------------------------------------------------------------------------
edit("gateway/checks/fra_check.cpp", [
    ("    ImpulseResultInfo iinfo = {7, -12.0, 20.0, 20000.0, 2.0, 0.5, imp.first_frame, imp.peak_frame, 0, 0, -1, 3,\n"
     "                               -0.5, 6, 1};\n",
     "    ImpulseResultInfo iinfo = {7, -12.0, 20.0, 20000.0, 2.0, 0.5, imp.first_frame, imp.peak_frame, 0, 0, -1, 3,\n"
     "                               -0.5, 6, 1, 20.0f, 20000.0f};\n"),
    ("    // Cancel sends CMD_FRA_CANCEL.\n",
     "    // The excitation's margins beyond the analysis band (fra_impulse_review.md, finding 1, option B): iargs[0] bits 17\n"
     "    // to 26 below, 27 to 36 above, in hundredths of an octave; a margin outside 0 to 10.23 octaves goes as 10.23, which\n"
     "    // the engine refuses by name.\n"
     "    {\n"
     "        const std::string head = R\"({\"type\":\"fra\",\"action\":\"start\",\"method\":\"impulse\",\"low_hz\":100,\"high_hz\":10000,\"dbfs\":-18,\"sweep_s\":2.0,\"tail_s\":1.0,\"trigger_level\":0.1,\"excitation\":0,\"order\":15,\"repeats\":3,\"output\":0,\"outputs\":1,\"response\":0,\"reference\":-1,)\";\n"
     "        g_cmds.clear();\n"
     "        g_sent.clear();\n"
     "        handle_json(head + R\"(\"excite_below_oct\":1,\"excite_above_oct\":0.5})\");\n"
     "        check_num(\"swept start, margins of 1 and 0.5 octaves: iargs[0] = 3 + 100 x 2^17 + 50 x 2^27\",\n"
     "                  g_cmds.empty() ? -1.0 : static_cast<double>(g_cmds[0].iargs[0]),\n"
     "                  3.0 + 100.0 * 131072.0 + 50.0 * 134217728.0, 0.0);\n"
     "        g_cmds.clear();\n"
     "        g_sent.clear();\n"
     "        handle_json(head + R\"(\"excite_below_oct\":-1,\"excite_above_oct\":12})\");\n"
     "        const int64_t a = g_cmds.empty() ? 0 : g_cmds[0].iargs[0];\n"
     "        check_num(\"swept start, margins of -1 and 12 octaves: both sent as 1023 hundredths (below + 1024 x above)\",\n"
     "                  g_cmds.empty() ? -1.0 : static_cast<double>(((a >> 17) & 0x3FF) + 1024 * ((a >> 27) & 0x3FF)),\n"
     "                  1023.0 + 1024.0 * 1023.0, 0.0);\n"
     "    }\n"
     "\n"
     "    // Cancel sends CMD_FRA_CANCEL.\n"),
    ("    gw_unlock();\n"
     "    yyjson_doc_free(doc);\n"
     "    std::printf(\"%d checks, %d failed\\n\", g_count, g_failed);\n",
     "    // The impulse result's unity channel (RESF_UNITY, layout version 16; fra_impulse_review.md, finding 1) and the band\n"
     "    // played: rows of 1 (the impulse), 2 and 3, read with and without the flag.\n"
     "    {\n"
     "        const uint32_t n = 64;\n"
     "        std::vector<float> rows(3 * n);\n"
     "        for (uint32_t i = 0; i < n; ++i) {\n"
     "            rows[i] = 1.0f;\n"
     "            rows[n + i] = 2.0f;\n"
     "            rows[2 * n + i] = 3.0f;\n"
     "        }\n"
     "        Result r = {};\n"
     "        r.number = 1;\n"
     "        r.h.points = n;\n"
     "        r.h.sample_rate = 48000.0;\n"
     "        const ImpulseResultInfo info = {5, -12.0, 100.0, 10000.0, 2.0, 0.5, -8, 0, 0, 0, -1, 0, -15.0, 0, 0, 50.0f,\n"
     "                                        14142.0f};\n"
     "        std::memcpy(r.raw_header + 152, &info, sizeof(info));\n"
     "        const auto read = [&](uint32_t channels, uint32_t flags, FraImpulse* out) {\n"
     "            r.h.channels = channels;\n"
     "            r.h.flags = flags;\n"
     "            r.values.resize(static_cast<size_t>(channels) * n * sizeof(float));\n"
     "            std::memcpy(r.values.data(), rows.data(), r.values.size());\n"
     "            return fra_impulse_from_result(r, out);\n"
     "        };\n"
     "        FraImpulse a = {}, b = {}, c = {};\n"
     "        const bool ok = read(2, RESF_UNITY, &a) && read(3, RESF_UNITY, &b) && read(2, 0, &c);\n"
     "        check_bool(\"unity channel: the three results read\", ok, true);\n"
     "        check_num(\"two channels with RESF_UNITY: no noise\", static_cast<double>(a.noise.size()), 0.0, 0.0);\n"
     "        check_num(\"two channels with RESF_UNITY: the unity path from the second (value)\",\n"
     "                  a.unity.size() == n ? a.unity[0] : -1.0, 2.0, 0.0);\n"
     "        check_num(\"three channels with RESF_UNITY: the noise from the second (value)\",\n"
     "                  b.noise.size() == n ? b.noise[0] : -1.0, 2.0, 0.0);\n"
     "        check_num(\"three channels with RESF_UNITY: the unity path from the third (value)\",\n"
     "                  b.unity.size() == n ? b.unity[0] : -1.0, 3.0, 0.0);\n"
     "        check_num(\"two channels without the flag: the noise from the second (value)\",\n"
     "                  c.noise.size() == n ? c.noise[0] : -1.0, 2.0, 0.0);\n"
     "        check_num(\"two channels without the flag: no unity path\", static_cast<double>(c.unity.size()), 0.0, 0.0);\n"
     "        check_num(\"the band played, its low end (Hz)\", a.excite_low_hz, 50.0, 0.0);\n"
     "        check_num(\"the band played, its high end (Hz)\", a.excite_high_hz, 14142.0, 0.0);\n"
     "        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);\n"
     "        const std::string j = json_text(d, fra_impulse_json(d, a));\n"
     "        yyjson_mut_doc_free(d);\n"
     "        check_bool(\"fra_impulse carries the band played\",\n"
     "                   j.find(\"\\\"excite_low_hz\\\":50\") != std::string::npos &&\n"
     "                       j.find(\"\\\"excite_high_hz\\\":14142\") != std::string::npos, true);\n"
     "    }\n"
     "\n"
     "    // The gate's own error (fra_impulse_review.md, finding 1, option D): the unity path delayed to the impulse's peak\n"
     "    // (frame 137) through the same gate, 5 ms before and 50 ms after the peak with tapers of 1 ms. A unity path without a\n"
     "    // band limit gives 0 dB and 0 degrees, with the measurement's phase origin at the peak or at frame 0; one of\n"
     "    // 1 + 0.5 z^-1 gives that response, which it would not if the path were delayed the wrong way or its origin taken\n"
     "    // elsewhere; a gate without the peak, or an impulse without the channel, gives none.\n"
     "    {\n"
     "        const double pi = 3.14159265358979323846, scale = 48.0;\n"
     "        FraImpulse u = {};\n"
     "        u.run = 9;\n"
     "        u.low_hz = 100.0;\n"
     "        u.high_hz = 10000.0;\n"
     "        u.sample_rate = 48000;\n"
     "        u.first_frame = -4800;\n"
     "        u.peak_frame = 137;\n"
     "        const size_t n = 4800 + 9600;\n"
     "        u.end_frame = u.first_frame + static_cast<int64_t>(n);\n"
     "        u.samples.assign(n, 0.0f);\n"
     "        u.samples[4800 + 137] = 1.0f;\n"
     "        u.unity.assign(n, 0.0f);\n"
     "        u.unity[4800] = 1.0f;\n"
     "        const double g0 = (137 - 240) / scale, g1 = (137 + 2400) / scale;\n"
     "        const auto largest = [](const std::vector<double>& v) {\n"
     "            double w = v.empty() ? 1e9 : 0.0;\n"
     "            for (double x : v) w = std::max(w, std::isfinite(x) ? std::fabs(x) : 1e9);\n"
     "            return w;\n"
     "        };\n"
     "        const FraGateResult a = fra_impulse_gate(u, g0, g1, 1.0, true);\n"
     "        check_num(\"gate error, a unity path without a band limit: one value per point\",\n"
     "                  static_cast<double>(a.gate_error_db.size()), static_cast<double>(a.freq_hz.size()), 0.0);\n"
     "        check_num(\"gate error, a unity path without a band limit: largest |gain| (dB)\", largest(a.gate_error_db), 0.0,\n"
     "                  1e-9);\n"
     "        check_num(\"gate error, a unity path without a band limit: largest |phase| (degrees)\",\n"
     "                  largest(a.gate_error_deg), 0.0, 1e-9);\n"
     "        const FraGateResult a0 = fra_impulse_gate(u, g0, g1, 1.0, false);\n"
     "        check_num(\"gate error with the measurement's origin at frame 0: still 0 degrees (largest |phase|)\",\n"
     "                  largest(a0.gate_error_deg), 0.0, 1e-9);\n"
     "        u.unity[4801] = 0.5f;\n"
     "        const FraGateResult b = fra_impulse_gate(u, g0, g1, 1.0, true);\n"
     "        double eb = b.gate_error_db.empty() ? 1e9 : 0.0, ed = eb;\n"
     "        for (size_t k = 0; k < b.gate_error_db.size(); ++k) {\n"
     "            const std::complex<double> h = 1.0 + 0.5 * std::polar(1.0, -2.0 * pi * b.freq_hz[k] / 48000.0);\n"
     "            eb = std::max(eb, std::fabs(b.gate_error_db[k] - 20.0 * std::log10(std::abs(h))));\n"
     "            ed = std::max(ed, std::fabs(b.gate_error_deg[k] - std::arg(h) * 180.0 / pi));\n"
     "        }\n"
     "        check_num(\"gate error, a unity path 1 + 0.5 z^-1: largest |gain - 20 log10 |1 + 0.5 e^(-i w)|| (dB)\", eb, 0.0,\n"
     "                  1e-9);\n"
     "        check_num(\"gate error, a unity path 1 + 0.5 z^-1: largest |phase - arg(1 + 0.5 e^(-i w))| (degrees)\", ed, 0.0,\n"
     "                  1e-9);\n"
     "        const FraGateResult c = fra_impulse_gate(u, (137 + 480) / scale, g1, 1.0, true);\n"
     "        check_num(\"gate error: none for a gate from 10 ms after the peak\", static_cast<double>(c.gate_error_db.size()),\n"
     "                  0.0, 0.0);\n"
     "        FraImpulse plain = u;\n"
     "        plain.unity.clear();\n"
     "        check_num(\"gate error: none without a unity path\",\n"
     "                  static_cast<double>(fra_impulse_gate(plain, g0, g1, 1.0, true).gate_error_db.size()), 0.0, 0.0);\n"
     "        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);\n"
     "        const std::string j = json_text(d, fra_gate_json(d, u, b, nullptr));\n"
     "        yyjson_mut_doc_free(d);\n"
     "        check_bool(\"gate error: fra_gate carries gate_error_db and gate_error_deg\",\n"
     "                   j.find(\"\\\"gate_error_db\\\":[\") != std::string::npos &&\n"
     "                       j.find(\"\\\"gate_error_deg\\\":[\") != std::string::npos, true);\n"
     "    }\n"
     "\n"
     "    gw_unlock();\n"
     "    yyjson_doc_free(doc);\n"
     "    std::printf(\"%d checks, %d failed\\n\", g_count, g_failed);\n"),
])

# --- sweep_harmonics_check.cpp: a sweep played beyond the analysis band -------------------------------------------------
edit("gateway/checks/sweep_harmonics_check.cpp", [
    ("    std::printf(\"the response kept too short for the 5th harmonic\\n\");\n",
     "    // The same sweep, 20 Hz to 20 kHz, as the band played around an analysis band of 40 Hz to 14.1 kHz (margins of 1\n"
     "    // and 0.5 octaves; fra_impulse_review.md, finding 1, option B): the rate comes from the band played, the levels\n"
     "    // are read at the analysis band's frequencies, and each harmonic's range follows the band played.\n"
     "    std::printf(\"a sweep played beyond the analysis band (finding 1, option B)\\n\");\n"
     "    {\n"
     "        FraImpulse wide = imp;\n"
     "        wide.excite_low_hz = kF1;\n"
     "        wide.excite_high_hz = kF2;\n"
     "        wide.low_hz = 2.0 * kF1;\n"
     "        wide.high_hz = kF2 / std::sqrt(2.0);\n"
     "        const SweepHarmonics hw = sweep_harmonics(wide, nullptr);\n"
     "        check(\"the rate from the band played (s)\", hw.rate_constant_s, L, 1e-15);\n"
     "        check(\"the first frequency, the analysis band's start (Hz)\", hw.freq_hz.empty() ? kNaN : hw.freq_hz[0], 40,\n"
     "              1e-12);\n"
     "        check(\"K = min(5, floor(f2 played / f1 analysed))\", hw.highest, 5, 0);\n"
     "        for (const SweepHarmonic& hk : hw.harmonics) {\n"
     "            const std::string k = std::to_string(hk.k);\n"
     "            check(\"harmonic \" + k + \": its high end from the band played, f2 e^(-tau/L)/k (Hz)\", hk.high_hz,\n"
     "                  kF2 * std::exp(-kFade / L) / hk.k, 1e-9);\n"
     "            int read = 0;\n"
     "            const double worst = worst_error(hw, hk, &read);\n"
     "            check(\"harmonic \" + k + \": read somewhere (1 = yes)\", read > 0 ? 1 : 0, 1, 0);\n"
     "            check(\"harmonic \" + k + \": largest |level - exact| (dB)\", worst, 0, 0.2);\n"
     "        }\n"
     "    }\n"
     "\n"
     "    std::printf(\"the response kept too short for the 5th harmonic\\n\");\n"),
])

# --- preset_check.cpp: the settings keep the margins ----------------------------------------------------------------------
edit("gateway/checks/preset_check.cpp", [
    ("    send(R\"({\"type\":\"fra\",\"action\":\"settings\",\"settings\":{\"gate\":{\"taper_ms\":null}}})\");\n",
     "    // the excitation's margins beyond the band (fra_impulse_review.md, finding 1, option B)\n"
     "    send(R\"({\"type\":\"fra\",\"action\":\"settings\",\"settings\":{\"excite_below_oct\":1,\"excite_above_oct\":0.5}})\");\n"
     "    check_text(\"  the margins below and above the band set\",\n"
     "               field(\"/fra_settings/excite_below_oct\") + \" \" + field(\"/fra_settings/excite_above_oct\"), \"1.0 0.5\");\n"
     "    send(R\"({\"type\":\"fra\",\"action\":\"settings\",\"settings\":{\"excite_below_oct\":0,\"excite_above_oct\":0}})\");\n"
     "    send(R\"({\"type\":\"fra\",\"action\":\"settings\",\"settings\":{\"gate\":{\"taper_ms\":null}}})\");\n"),
])

for path, data in staged.items():
    path.write_bytes(data)
print(len(staged), "files written")
