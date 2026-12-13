"""The triggered averages in the gateway (framework_plan.md, Section 52; interfaces.md, Section 31).

- The state's new group `scope_average` ({mode: off, linear or exponential; length_by: count or unbounded; count;
  hold; message}) and the page message of the same name (the settings, and `action`: restart, stop or continue),
  sent as code 48; set again when an engine is found, after the scope.
- The readout's `scope_average` ({mode, records, target, complete, held, skipped}) from ScopeResultInfo at byte 152 of
  the scope's newest result, while the average is on.
- The waveform measurements, and the scope's CSV trace, from slot 9 (the average at full rate) while the scope's
  result holds the average (RESF_AVERAGED); main_scope_average_result for the Files page.
- The spectrum's `vector` (true or false) in the state, the message and the CSV settings, sent as bit 18 of code 33's
  iargs[2] with the triggered linear, exponential or latest-frame average.

Each edit replaces text that must occur exactly once, unless its new text is there already: a second run changes
nothing. The files keep their line ends. The state's defaults are edited as JSON (sorted keys, compact), checked to
round-trip first.

Usage: python gateway_average.py <repository root>
"""
import json
import sys
from pathlib import Path

MAIN = [
    ("static uint64_t g_res_scope_n = 0, g_res_spec_n = 0, g_res_persist_n = 0;  // numbers of the results last read\n",
     "static uint64_t g_res_scope_n = 0, g_res_spec_n = 0, g_res_persist_n = 0;  // numbers of the results last read\n"
     "// the scope's triggered average at full rate (slot 9, plan Section 52), for the measurements and the CSV\n"
     "static uint64_t g_res_avg_n = 0;\n"
     "static Result g_avg_res;\n"
     "static bool g_have_avg_res = false;\n"),
    ("const Result* main_scope_result() { return G->results != nullptr && g_have_scope_res ? &g_scope_res : nullptr; }\n",
     "const Result* main_scope_result() { return G->results != nullptr && g_have_scope_res ? &g_scope_res : nullptr; }\n"
     "const Result* main_scope_average_result() {\n"
     "    // the full-rate average while the scope's newest result is the average (plan Section 52)\n"
     "    return G->results != nullptr && g_have_scope_res && (g_scope_res.h.flags & RESF_AVERAGED) && g_have_avg_res\n"
     "               ? &g_avg_res : nullptr;\n"
     "}\n"),
    ("    if (std::strcmp(slot, \"scope\") == 0) {\n        g_res_scope_n = n;\n        g_have_scope_res = false;\n",
     "    if (std::strcmp(slot, \"scope\") == 0) {\n        g_res_scope_n = n;\n        g_have_scope_res = false;\n"
     "        g_res_avg_n = results_published(G->results, \"scope_average\");\n        g_have_avg_res = false;\n"),
    ("        (jbool(c, \"reject_overload\", false) ? (1 << 17) : 0);  // Section 51\n",
     "        (jbool(c, \"reject_overload\", false) ? (1 << 17) : 0) |  // Section 51\n"
     "        // the vector average (Section 52): only of triggered frames, and not with peak hold\n"
     "        (jbool(c, \"vector\", false) && jbool(c, \"triggered\", false) && jstr(c, \"average\", \"none\") != \"peak\" ?\n"
     "             (1 << 18) : 0);\n"),
    ("void main_set_persist_rate(double rate) { g_persist_rate = rate; }\n",
     "// The scope's triggered average (code 48; plan Section 52): action 0 sets the mode and count and starts it again.\n"
     "MainCmd main_scope_average_command(yyjson_mut_val* c, int64_t action) {\n"
     "    static const char* const kSavgModes[] = {\"off\", \"linear\", \"exponential\"};\n"
     "    const int64_t mode = std::max(0, index_of(kSavgModes, 3, jstr(c, \"mode\", \"off\")));\n"
     "    const int64_t count = mode == 1 && jstr(c, \"length_by\", \"count\") == \"unbounded\" ? 0 : jint(c, \"count\", 64);\n"
     "    MainCmd cmd;\n"
     "    cmd.code = CMD_SCOPE_AVERAGE;\n"
     "    cmd.iargs = {action, mode, count};\n"
     "    return cmd;\n"
     "}\n\n"
     "void main_set_persist_rate(double rate) { g_persist_rate = rate; }\n"),
    ("void main_engine_setup() {\n    // Every setting to an engine just found (gateway.py, _engine_setup, its first part).\n"
     "    gw_cmd(CMD_DELTA_SET, 0, {jnum(S(\"scope\"), \"delta\", 0.0)});\n"
     "    if (g_scope_state == \"stopped\")\n        gw_cmd(CMD_SCOPE_OFF);\n"
     "    else\n        scope_set();  // with the persistence, when it is on\n",
     "static void scope_average_set() {\n"
     "    if (G->results == nullptr || !has_slot(\"scope_average\")) {\n"
     "        say(\"scope_average\", jstr(S(\"scope_average\"), \"mode\", \"off\") != \"off\" ? \"averaging needs the engine\" : \"\");\n"
     "        return;\n"
     "    }\n"
     "    CmdResult r = send_cmd(main_scope_average_command(S(\"scope_average\"), 0));\n"
     "    if (cmd_ok(&r) && jbool(S(\"scope_average\"), \"hold\", false)) gw_cmd(CMD_SCOPE_AVERAGE, 0, {}, {1, 0, 0});\n"
     "    forget(\"scope\");\n"
     "    say(\"scope_average\", gw_said(r));\n"
     "    G->state_dirty = true;\n"
     "}\n\n"
     "void main_engine_setup() {\n    // Every setting to an engine just found (gateway.py, _engine_setup, its first part).\n"
     "    gw_cmd(CMD_DELTA_SET, 0, {jnum(S(\"scope\"), \"delta\", 0.0)});\n"
     "    if (g_scope_state == \"stopped\")\n        gw_cmd(CMD_SCOPE_OFF);\n"
     "    else\n        scope_set();  // with the persistence, when it is on\n"
     "    scope_average_set();  // off as well: an engine may keep an average from an earlier gateway (Section 52)\n"),
    ("    store_default(\"persist\", \"persist\");\n",
     "    store_default(\"persist\", \"persist\");\n    store_default(\"scope_average\", \"scope_average\");\n"),
    ("        std::string data = bin_header(KIND_SCOPE, h.channels, h.points, (h.flags & RESF_MINMAX) ? FLAG_MINMAX : 0, h.x0, h.dx);\n",
     "        if ((h.flags & RESF_AVERAGED) && results_read_slot(G->results, \"scope_average\", g_res_avg_n, &g_scratch)) {\n"
     "            result_take(&g_avg_res, &g_scratch);  // the full-rate average beside it (Section 52)\n"
     "            g_have_avg_res = true;\n"
     "            g_res_avg_n = g_avg_res.number;\n"
     "        }\n"
     "        std::string data = bin_header(KIND_SCOPE, h.channels, h.points, (h.flags & RESF_MINMAX) ? FLAG_MINMAX : 0, h.x0, h.dx);\n"),
    ("    // The raw frames of the trace shown, for the waveform measurements (gateway.py, _trace_frames).\n"
     "    if (live && g_have_scope_res && G->stream != nullptr) {\n"
     "        std::vector<float> x;\n"
     "        if (stream_copy_range(G->stream, g_scope_res.h.first_index, g_scope_res.h.end_index, &x)) {\n",
     "    // The raw frames of the trace shown, for the waveform measurements (gateway.py, _trace_frames); while the scope\n"
     "    // shows the triggered average, its full-rate frames (slot 9, Section 52).\n"
     "    if (live && g_have_scope_res && G->stream != nullptr) {\n"
     "        std::vector<float> x;\n"
     "        const Result* avg = main_scope_average_result();\n"
     "        bool have = false;\n"
     "        if (avg != nullptr) {\n"
     "            const uint32_t ch = avg->h.channels, n = avg->h.points;\n"
     "            x.resize(static_cast<size_t>(ch) * n);\n"
     "            for (uint32_t c = 0; c < ch; ++c)\n"
     "                for (uint32_t i = 0; i < n; ++i) x[static_cast<size_t>(i) * ch + c] = avg->f32()[static_cast<size_t>(c) * n + i];\n"
     "            have = ch == G->stream->channels;\n"
     "        }\n"
     "        if (have || (avg == nullptr && stream_copy_range(G->stream, g_scope_res.h.first_index, g_scope_res.h.end_index, &x))) {\n"),
    ("    if (live) {\n        if (g_have_scope_res) jset_bool(d, o, \"triggered\", (g_scope_res.h.flags & RESF_TRIGGERED) != 0);\n",
     "    if (live && g_have_scope_res) {  // the scope's triggered average, while it is on (Section 52)\n"
     "        ScopeResultInfo si;\n"
     "        std::memcpy(&si, g_scope_res.raw_header + 152, sizeof(si));\n"
     "        if (si.mode != 0) {\n"
     "            yyjson_mut_val* sa = yyjson_mut_obj(d);\n"
     "            jset_str(d, sa, \"mode\", si.mode == 2 ? \"exponential\" : \"linear\");\n"
     "            jset_int(d, sa, \"records\", static_cast<int64_t>(si.records));\n"
     "            jset_int(d, sa, \"target\", si.count);\n"
     "            jset_bool(d, sa, \"complete\", si.complete != 0);\n"
     "            jset_bool(d, sa, \"held\", si.held != 0);\n"
     "            jset_int(d, sa, \"skipped\", static_cast<int64_t>(si.skipped));\n"
     "            jset_bool(d, sa, \"showing\", (g_scope_res.h.flags & RESF_AVERAGED) != 0);\n"
     "            jset_val(d, o, \"scope_average\", sa);\n"
     "        }\n"
     "    }\n"
     "    if (live) {\n        if (g_have_scope_res) jset_bool(d, o, \"triggered\", (g_scope_res.h.flags & RESF_TRIGGERED) != 0);\n"),
    ("    bool reject_overload;\n};\n", "    bool reject_overload;\n    bool vector;\n};\n"),
    ("    k.reject_overload = jbool(c, \"reject_overload\", false);\n    return k;\n",
     "    k.reject_overload = jbool(c, \"reject_overload\", false);\n    k.vector = jbool(c, \"vector\", false);\n    return k;\n"),
    ("    if (mhas(m, \"reject_overload\")) jset_bool(d, c, \"reject_overload\", mbool(m, \"reject_overload\", false));\n",
     "    if (mhas(m, \"reject_overload\")) jset_bool(d, c, \"reject_overload\", mbool(m, \"reject_overload\", false));\n"
     "    if (mhas(m, \"vector\")) jset_bool(d, c, \"vector\", mbool(m, \"vector\", false));\n"),
    ("                         now.reject_overload != before.reject_overload;\n",
     "                         now.reject_overload != before.reject_overload || now.vector != before.vector;\n"),
    ("bool main_handle(const char* kind, const Msg* m) {\n    if (std::strcmp(kind, \"scope\") == 0)\n        scope_message(m);\n",
     "// The scope's triggered average (Section 52): its settings, and `action` restart, stop or continue.\n"
     "static void scope_average_message(const Msg* m) {\n"
     "    yyjson_mut_doc* d = SD();\n"
     "    yyjson_mut_val* c = S(\"scope_average\");\n"
     "    static const char* const kSavgModes[] = {\"off\", \"linear\", \"exponential\"};\n"
     "    static const char* const kSavgBy[] = {\"count\", \"unbounded\"};\n"
     "    const std::string mode0 = jstr(c, \"mode\", \"off\"), by0 = jstr(c, \"length_by\", \"count\");\n"
     "    const int64_t count0 = jint(c, \"count\", 64);\n"
     "    if (mstr_in(m, \"mode\", kSavgModes, 3)) jset_str(d, c, \"mode\", mstr(m, \"mode\", \"\"));\n"
     "    if (mstr_in(m, \"length_by\", kSavgBy, 2)) jset_str(d, c, \"length_by\", mstr(m, \"length_by\", \"\"));\n"
     "    if (mhas(m, \"count\"))\n"
     "        jset_int(d, c, \"count\", static_cast<int64_t>(clampd(mnum(m, \"count\", static_cast<double>(count0)), 1.0, 1e6)));\n"
     "    const bool changed = jstr(c, \"mode\", \"off\") != mode0 || jstr(c, \"length_by\", \"count\") != by0 ||\n"
     "                         jint(c, \"count\", 64) != count0;\n"
     "    const std::string action = mstr(m, \"action\", \"\");\n"
     "    if (changed) {\n"
     "        jset_bool(d, c, \"hold\", false);\n"
     "        scope_average_set();\n"
     "    }\n"
     "    if (G->results == nullptr) return;\n"
     "    if (action == \"restart\") {\n"
     "        CmdResult r = send_cmd(main_scope_average_command(c, 3));\n"
     "        jset_bool(d, c, \"hold\", false);\n"
     "        forget(\"scope\");\n"
     "        say(\"scope_average\", gw_said(r));\n"
     "    } else if (action == \"stop\" || action == \"continue\") {\n"
     "        CmdResult r = send_cmd(main_scope_average_command(c, action == \"stop\" ? 1 : 2));\n"
     "        jset_bool(d, c, \"hold\", action == \"stop\");\n"
     "        say(\"scope_average\", gw_said(r));\n"
     "    }\n"
     "    G->state_dirty = true;\n"
     "}\n\n"
     "bool main_handle(const char* kind, const Msg* m) {\n    if (std::strcmp(kind, \"scope\") == 0)\n        scope_message(m);\n"
     "    else if (std::strcmp(kind, \"scope_average\") == 0)\n        scope_average_message(m);\n"),
    ("    jset_val(d, m, \"persist\", jcopy(d, S(\"persist\")));\n}\n",
     "    jset_val(d, m, \"persist\", jcopy(d, S(\"persist\")));\n"
     "    jset_val(d, m, \"scope_average\", jcopy(d, S(\"scope_average\")));\n}\n"),
]

HEADER = [
    ("const Result* main_scope_result();\n",
     "const Result* main_scope_result();\n"
     "// The scope's triggered average at full rate (slot 9) while the scope shows it, else null (plan Section 52).\n"
     "const Result* main_scope_average_result();\n"
     "MainCmd main_scope_average_command(yyjson_mut_val* scope_average_cfg, int64_t action);\n"),
]

FILES = [
    ("                                         \"cross\", \"pair\", \"hold\", \"triggered\", \"reject_overload\"}, \"\");\n",
     "                                         \"cross\", \"pair\", \"hold\", \"triggered\", \"reject_overload\", \"vector\"},\n"
     "                       \"\");\n"),
    ("    std::vector<float> x;\n    StreamMap* stream = G->stream;\n"
     "    // The plotted trace can be min/max pairs: the original samples of its range, refused if overwritten.\n"
     "    if (!stream_copy_range(stream, r->h.first_index, r->h.end_index, &x)) return false;\n",
     "    std::vector<float> x;\n    StreamMap* stream = G->stream;\n"
     "    // The plotted trace can be min/max pairs: the original samples of its range, refused if overwritten; while the\n"
     "    // scope shows the triggered average, the average's full-rate frames (slot 9; plan Section 52).\n"
     "    const Result* avg = main_scope_average_result();\n"
     "    if (avg != nullptr && avg->h.channels == stream->channels) {\n"
     "        const uint32_t ch = avg->h.channels, n = avg->h.points;\n"
     "        x.resize(static_cast<size_t>(ch) * n);\n"
     "        for (uint32_t c = 0; c < ch; ++c)\n"
     "            for (uint32_t i = 0; i < n; ++i) x[static_cast<size_t>(i) * ch + c] = avg->f32()[static_cast<size_t>(c) * n + i];\n"
     "    } else if (!stream_copy_range(stream, r->h.first_index, r->h.end_index, &x)) {\n"
     "        return false;\n"
     "    }\n"),
    ("    t->title = \"Scope: the input's samples of the trace shown, time from the trigger\";\n",
     "    t->title = avg != nullptr ? \"Scope: the triggered average of the input's records, time from the trigger\"\n"
     "                              : \"Scope: the input's samples of the trace shown, time from the trigger\";\n"),
    ("    put_uint(t, \"first_index\", r->h.first_index);\n",
     "    put_uint(t, \"first_index\", r->h.first_index);\n"
     "    if (avg != nullptr) {  // how many records the average holds (Section 52)\n"
     "        ScopeResultInfo si;\n"
     "        std::memcpy(&si, avg->raw_header + 152, sizeof(si));\n"
     "        put_uint(t, \"average_records\", si.records);\n"
     "    }\n"),
]


def edit(root, rel, edits):
    p = root / rel
    raw = p.read_text(encoding="utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    done = 0
    for old, new in edits:
        if new in s:
            continue
        if s.count(old) != 1:
            sys.exit(f"{rel}: {s.count(old)} places for {old[:60]!r}; stopped")
        s = s.replace(old, new)
        done += 1
    if done:
        p.write_text(s.replace("\n", "\r\n") if crlf else s, encoding="utf-8", newline="")
    print(f"{rel}: {done} edits")


def defaults(root):
    p = root / "gateway/src/state_defaults.inc"
    raw = p.read_text(encoding="utf-8")
    i = raw.index('R"json(') + len('R"json(')
    j = raw.index(')json"')
    text = raw[i:j]
    d = json.loads(text)
    dump = lambda v: json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    if dump(d) != text:
        sys.exit("state_defaults.inc: the defaults do not round-trip; not edited")
    changed = False
    if "scope_average" not in d:
        d["scope_average"] = {"count": 64, "hold": False, "length_by": "count", "message": "", "mode": "off"}
        changed = True
    if "vector" not in d["spectrum"]:
        d["spectrum"]["vector"] = False
        changed = True
    if changed:
        p.write_text(raw[:i] + dump(d) + raw[j:], encoding="utf-8", newline="")
    print(f"gateway/src/state_defaults.inc: {'edited' if changed else 'already edited'}")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1])
    edit(root, "gateway/src/main_page.cpp", MAIN)
    edit(root, "gateway/src/main_page.h", HEADER)
    edit(root, "gateway/src/files.cpp", FILES)
    defaults(root)


if __name__ == "__main__":
    main()
