"""The inline edits of the gateway during the build of the external mode (framework_plan.md, Section 176.11), first
run as heredocs in this order and kept here as they ran. Historical: each replacement matched exactly once in the file
as it stood then; every file keeps its own line endings. The x_result function, the state of the external mode and the
gateway check's block were written with the editor before these edits and are not repeated here.
"""
from pathlib import Path


def edit(path, pairs):
    p = Path(path)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        assert n == 1, (path, n, old[:80])
        t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    p.write_bytes(t.encode("utf-8"))
    print("edited", path)


# 1. x_result held back by the throttle is read again at the next poll; the checks' hook for an external result
edit("gateway/src/fra.cpp", [
    ("// corrections are applied as to a stepped run's table. While the run goes, a result is sent at most every 2.5e-4 s "
     "per\n"
     "// bin, as a large stepped table is (Table 405 of plan Section 176.9); the run's last result, `ended`, always.\n"
     "void x_result(const Result& res, bool ended) {",
     "// corrections are applied as to a stepped run's table. While the run goes, a result is sent at most every 2.5e-4 s "
     "per\n"
     "// bin, as a large stepped table is (Table 405 of plan Section 176.9); the run's last result, `ended`, always. "
     "False\n"
     "// when the throttle held it back: the caller reads the slot again at the next poll, so that a run's last result,\n"
     "// published while its status still read as measuring, is not lost.\n"
     "bool x_result(const Result& res, bool ended) {"),
    ("    if (nrows < kXRows || res.values.size() < static_cast<size_t>(nrows) * npts * sizeof(float)) return;\n",
     "    if (nrows < kXRows || res.values.size() < static_cast<size_t>(nrows) * npts * sizeof(float)) return true;\n"),
    ("    if (partial && !ended && now_s - g_x_sent_s < 2.5e-4 * static_cast<double>(npts)) return;\n",
     "    if (partial && !ended && now_s - g_x_sent_s < 2.5e-4 * static_cast<double>(npts)) return false;\n"),
    ("    g_result_json = json_text(d, o);\n    yyjson_mut_doc_free(d);\n    emit_view(g_result_json);\n}\n\n"
     "// One poll pass",
     "    g_result_json = json_text(d, o);\n    yyjson_mut_doc_free(d);\n    emit_view(g_result_json);\n"
     "    return true;\n}\n\n// One poll pass"),
    ("    if (x_res != nullptr) {\n        g_x_number = x_res->number;\n"
     "        const bool ended = phase_i == 3 || phase_i == 4 || phase_i == 5 || phase_i == 0;  // complete, cancelled, "
     "failed\n"
     "        x_result(*x_res, ended);\n    }\n",
     "    if (x_res != nullptr) {\n"
     "        // idle, complete, cancelled or failed (kFraStates): the run has ended, and its last result goes out now\n"
     "        const bool ended = phase_i == 0 || phase_i == 3 || phase_i == 4 || phase_i == 5;\n"
     "        if (x_result(*x_res, ended)) g_x_number = x_res->number;\n    }\n"),
    ("const Result* g_test_fra = nullptr;\nconst Result* g_test_imp = nullptr;\n",
     "const Result* g_test_fra = nullptr;\nconst Result* g_test_imp = nullptr;\n"
     "const Result* g_test_x = nullptr;  // an external run's result (x_result)\n"),
    ("void fra_poll_once_for_check() { poll_fra_body(); }\n",
     "void fra_set_test_xresult(const Result* x_res) {\n    g_test_mode = true;\n    g_test_x = x_res;\n}\n\n"
     "void fra_poll_once_for_check() { poll_fra_body(); }\n"),
    ("    g_test_fra = nullptr;\n    g_test_imp = nullptr;\n    g_align_dirty = true;\n",
     "    g_test_fra = nullptr;\n    g_test_imp = nullptr;\n    g_test_x = nullptr;\n    g_x_number = 0;\n"
     "    g_x_run = -1;\n    g_x_sent_s = -1e300;\n    g_align_dirty = true;\n"),
    ("void fra_results_closed() {\n    g_result_number = 0;\n",
     "void fra_results_closed() {\n    g_result_number = 0;\n"
     "    g_x_number = 0;  // the external mode's slot went with the mapping (Section 13.14)\n    g_x_run = -1;\n"),
])
edit("gateway/src/fra.h", [
    ("void fra_set_test_results(const Result* fra_res, const Result* impulse_res);\n",
     "void fra_set_test_results(const Result* fra_res, const Result* impulse_res);\n"
     "// checks only: an external run's result (slot \"xresponse\") for the next poll_fra_body, as fra_set_test_results\n"
     "void fra_set_test_xresult(const Result* x_res);\n"),
])

# 2. the start: the External trigger's hits and window, no output ticked, the outputs packed without a mask
edit("gateway/src/fra.cpp", [
    ("""            a0 |= margin("excite_below_oct") << 17 | margin("excite_above_oct") << 27;
        } else {
            ok_args = parse_int_arg(mget(m, "points"), &a0);
        }
""",
     """            a0 |= margin("excite_below_oct") << 17 | margin("excite_above_oct") << 27;
        } else {
            ok_args = parse_int_arg(mget(m, "points"), &a0);
        }
        // The External trigger (excitation 6) averaged over hits (framework_plan.md, Sections 176.3 and 176.9;
        // interfaces.md, Section 13.14): `hits`, how many hits to average, 1 (absent: the single hit and its impulse)
        // to 65535, in iargs[0] bits 37 to 52; and `tau_w_s`, the time constant in seconds of the exponential window
        // that weights the response of each hit from the trigger on (0: none), in args[7] in place of the sweep's
        // order, which the External trigger does not use.
        const bool external = swept && mnum(m, "excitation", 0.0) == 6.0;
        int64_t hits = 1;
        if (external) {
            if (yyjson_val* hv = mget(m, "hits")) ok_args = ok_args && parse_int_arg(hv, &hits);
            ok_args = ok_args && hits >= 1 && hits <= 0xFFFF;
            if (ok_args) a0 |= hits << 37;
            args[7] = mnum(m, "tau_w_s", 0.0);
        }
"""),
    ("""        mask &= 0xFFFFFFFFull;
        if (ok_args && mask == 0) ok_args = false;

        if (!ok_args) {
            reply.status = -1;
            reply.result_code = -1;
            std::snprintf(reply.reply, sizeof(reply.reply), "Invalid measurement settings.");
        } else if (!refine_ok) {""",
     """        mask &= 0xFFFFFFFFull;
        // No output ticked (framework_plan.md, Sections 176.8 to 176.10): the Stepped sine runs free, averaging the two
        // inputs, with `delay_s`, the response's lag behind the reference in seconds, in args[6]; the External trigger
        // plays nothing anyway; the other impulse methods would have nothing to play on.
        const bool no_output = mask == 0;
        const bool free_run = !swept && no_output;
        if (free_run) args.push_back(mnum(m, "delay_s", 0.0));
        // the runs whose results come from the slot "xresponse" (x_result)
        const bool x_start = free_run || (external && hits >= 2);

        if (!ok_args) {
            reply.status = -1;
            reply.result_code = -1;
            std::snprintf(reply.reply, sizeof(reply.reply), "Invalid measurement settings.");
        } else if (swept && no_output && !external) {
            reply.status = -1;
            reply.result_code = -1;
            std::snprintf(reply.reply, sizeof(reply.reply), "No output is ticked: use the Stepped sine or External trigger.");
        } else if (!refine_ok) {"""),
    ("""            uint32_t lowest = 0;
            uint64_t tmp = mask;
            while ((tmp & 1ull) == 0) {
                tmp >>= 1;
                ++lowest;
            }
            uint64_t packed = (mask << 32) | static_cast<uint64_t>(lowest);
""",
     """            // the outputs in bits 32 to 63 and the lowest of them in bits 0 to 7; none for a run that plays nothing,
            // the free run marked by kFraFreeRunBit
            uint64_t packed = 0;
            if (mask != 0) {
                uint32_t lowest = 0;
                while ((mask >> lowest & 1ull) == 0) ++lowest;
                packed = (mask << 32) | static_cast<uint64_t>(lowest);
            }
            if (free_run) packed |= kFraFreeRunBit;
"""),
])

# 3. no automatic level or refinement sent for a free run; the external run's id kept for its status
edit("gateway/src/fra.cpp", [
    ("            if (!swept && autolevel.on) {", "            if (!swept && !free_run && autolevel.on) {"),
    ("            if (before_ok && !swept && refine.on) {", "            if (before_ok && !swept && !free_run && refine.on) {"),
    ("            if (before_ok) reply = gw_cmd_v(swept ? CMD_FRA_SWEEP_START : CMD_FRA_START, 0, args, iargs, \"\", 2.0);\n",
     "            if (before_ok) reply = gw_cmd_v(swept ? CMD_FRA_SWEEP_START : CMD_FRA_START, 0, args, iargs, \"\", 2.0);\n"
     "            // an external run's status and results are the slot \"xresponse\"'s (x_result), its status not an "
     "alignment's\n"
     "            if (before_ok && x_start && cmd_ok(&reply)) g_x_run = static_cast<int64_t>(reply.results[0]);\n"),
])

# 4. an empty FRA output mask kept by the fra_outputs message and by presets (the generator's section)
edit("gateway/src/generator.cpp", [(
    """    } else if (std::strcmp(kind, "fra_outputs") == 0) {  // from the generator page's wiring or the FRA page's boxes
        double v = std::trunc(mnum(m, "mask", 0));
        double r = std::fmod(v, 4294967296.0);
        if (r < 0) r += 4294967296.0;
        uint32_t mask = static_cast<uint32_t>(r);
        if (mask) {
            g_fra_outputs = mask;
            G->state_dirty = true;
        }
""",
    """    } else if (std::strcmp(kind, "fra_outputs") == 0) {  // from the generator page's wiring or the FRA page's boxes
        double v = std::trunc(mnum(m, "mask", 0));
        double r = std::fmod(v, 4294967296.0);
        if (r < 0) r += 4294967296.0;
        // 0, no output ticked, is the FRA's external mode (framework_plan.md, Sections 176.8 to 176.10; interfaces.md,
        // Section 13.14): the Stepped sine then runs free and plays nothing. A message without a mask changes nothing.
        if (mhas(m, "mask")) {
            g_fra_outputs = static_cast<uint32_t>(r);
            G->state_dirty = true;
        }
""")])
edit("gateway/src/preset.cpp", [
    ("""    jset_val(d, s, "fra_outputs", outputs_list(d, inum(st("/fra_out/outputs"), 1)));
""",
     """    // the FRA's outputs; an empty list when none is ticked, the FRA's external mode (framework_plan.md, Section 176.8),
    // which outputs_list would write as "all", its meaning for a tone's mask 0
    const int64_t fra_out = inum(st("/fra_out/outputs"), 1);
    jset_val(d, s, "fra_outputs", fra_out == 0 ? yyjson_mut_arr(d) : outputs_list(d, fra_out));
"""),
    ("""    void load_fra_outputs(yyjson_val* fo, const char* sec, int* set) {
        int64_t mask = 0;
        std::string why;
        if (!outputs_mask(fo, &mask, &why) || mask == 0) {
""",
     """    void load_fra_outputs(yyjson_val* fo, const char* sec, int* set) {
        int64_t mask = 0;
        std::string why;
        // an empty list: no output ticked, the FRA's external mode (framework_plan.md, Section 176.8)
        const bool none = fo != nullptr && yyjson_is_arr(fo) && yyjson_arr_size(fo) == 0;
        if (!none && (!outputs_mask(fo, &mask, &why) || mask == 0)) {
"""),
])

# 5. lines over 120 characters wrapped
edit("gateway/checks/fra_check.cpp", [
    ("""    // The FRA's external mode (framework_plan.md, Sections 176.8 to 176.10; interfaces.md, Section 13.14). With no output
    // ticked, the shared mask 0 (a fra_outputs message now takes it): the Stepped sine runs free (code 70, iargs[1] bit
    // 17 and no outputs, args[6] the delay); the External trigger takes the hits in iargs[0] bits 37 to 52 and the
    // window's time constant in args[7]; another impulse method is refused by name, no command sent. A result of the
    // slot "xresponse" goes to the pages as a two-input stepped result of fifteen rows, the SNR in row 10 and the run's
    // counts under "external", and a free run's status, `total` 0, reads as external, not as an alignment's.""",
     """    // The FRA's external mode (framework_plan.md, Sections 176.8 to 176.10; interfaces.md, Section 13.14). With no
    // output ticked, the shared mask 0 (a fra_outputs message now takes it): the Stepped sine runs free (code 70,
    // iargs[1] bit 17 and no outputs, args[6] the delay); the External trigger takes the hits in iargs[0] bits 37 to 52
    // and the window's time constant in args[7]; another impulse method is refused by name, no command sent. A result
    // of the slot "xresponse" goes to the pages as a two-input stepped result of fifteen rows, the SNR in row 10 and the
    // run's counts under "external", and a free run's status, `total` 0, reads as external, not as an alignment's.
    // (The requests stay on one line each, as the other requests of this check.)"""),
    ("""        check_num("external, External trigger: iargs[1], no outputs", hit ? static_cast<double>(g_cmds[0].iargs[1]) : -1.0,
                  0.0, 0.0);""",
     """        check_num("external, External trigger: iargs[1], no outputs",
                  hit ? static_cast<double>(g_cmds[0].iargs[1]) : -1.0, 0.0, 0.0);"""),
])
edit("gateway/src/fra.cpp", [
    ("""            std::snprintf(reply.reply, sizeof(reply.reply), "No output is ticked: use the Stepped sine or External trigger.");""",
     """            std::snprintf(reply.reply, sizeof(reply.reply), "%s",
                          "No output is ticked: use the Stepped sine or External trigger.");"""),
])

# 6. the FRA form's new fields kept by the gateway and by presets; the preset's FRA section with no output
edit("gateway/src/state_defaults.inc", [(
    '''        R"json("excite_below_oct":0.0,"excite_above_oct":0.0,)json"
''',
    '''        R"json("excite_below_oct":0.0,"excite_above_oct":0.0,"delay_ms":0.0,"hits":1,"tau_w_s":0.0,)json"
''')])
edit("gateway/src/preset.cpp", [
    ('''    jset_val(d, s, "outputs", outputs_list(d, inum(st("/fra_out/outputs"), 1)));
    jset_val(d, s, "response", from1(d, get(f, "response")));''',
     '''    // an empty list when no output is ticked, the FRA's external mode (sec_generator's fra_outputs says why)
    const int64_t fra_out = inum(st("/fra_out/outputs"), 1);
    jset_val(d, s, "outputs", fra_out == 0 ? yyjson_mut_arr(d) : outputs_list(d, fra_out));
    jset_val(d, s, "response", from1(d, get(f, "response")));'''),
    ('''                   "order", "repeats", "trigger_level", "timeout_s", "tail_s", "excite_below_oct", "excite_above_oct",
                   "align_s", "filtered", "gate", "refine", "auto_level", "fit"});
    if (V t = sec_fra_sti(d, st)) jset_val(d, s, "sti", t);''',
     '''                   "order", "repeats", "trigger_level", "timeout_s", "tail_s", "excite_below_oct", "excite_above_oct",
                   "align_s", "filtered", "gate", "refine", "auto_level", "fit", "delay_ms", "hits", "tau_w_s"});
    if (V t = sec_fra_sti(d, st)) jset_val(d, s, "sti", t);'''),
    ('''                           "trigger_level", "timeout_s", "tail_s", "excite_below_oct", "excite_above_oct", "align_s",
                           "filtered", "gate", "sti", "refine", "auto_level", "fit"});''',
     '''                           "trigger_level", "timeout_s", "tail_s", "excite_below_oct", "excite_above_oct", "align_s",
                           "filtered", "gate", "sti", "refine", "auto_level", "fit", "delay_ms", "hits", "tau_w_s"});'''),
    ('''                          "excite_below_oct", "excite_above_oct", "align_s", "filtered", "gate", "refine",
                          "auto_level", "fit"});''',
     '''                          "excite_below_oct", "excite_above_oct", "align_s", "filtered", "gate", "refine",
                          "auto_level", "fit", "delay_ms", "hits", "tau_w_s"});'''),
])

# 7. after edit_preset_check_fra_none.py: its report() split after the condition, there and in the script itself
for path in ["gateway/checks/preset_check.cpp", "notes/framework/scripts_archive/external_mode/edit_preset_check_fra_none.py"]:
    edit(path, [('    report(count_kind(lines, "skipped") == 0, "an empty list for the FRA\'s outputs: taken, nothing skipped '
                 '(skipped lines)",',
                 '    report(count_kind(lines, "skipped") == 0,\n'
                 '           "an empty list for the FRA\'s outputs: taken, nothing skipped (skipped lines)",')])
