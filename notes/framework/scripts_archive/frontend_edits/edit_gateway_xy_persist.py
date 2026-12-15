r"""The gateway's part of the X-Y picture (framework_plan.md, Section 76.7; interfaces.md, Section 33.5).

gateway/src/main_page.h and .cpp: the settings `xy_persist` (on, length, size, the two inputs, both ranges in FS, the
page's seq) from the page's message of that type, code 49 built from them (main_xy_persist_command) with a tag of its
own, sent again to every engine found (off as well); the engine's picture of slot 10, when it carries the latest tag,
to the pages that ask for the view `xy_persist`, as binary messages of kind 9 with the layout of kind 7 (the builder
picture_frame shared by both); the settings in the state message. gateway/src/server.h and .cpp: the view
`xy_persist`. gateway/src/gw_core.cpp: a cached picture of kind 9 aged as one of kind 7. gateway/src/state_defaults.inc:
the default settings. Each anchor must occur exactly once. Argument: the repository root.

    python edit_gateway_xy_persist.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def patch(rel, edits):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:90]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"patched {rel}")


patch("gateway/src/main_page.h", [
    ("""// The level ranges the page sent last (persist_cfg["ranges"]), the scope's run state (running, armed, stopped) and the
// persistence's tag, for checks.""",
     """// The X-Y picture's command 49 (interfaces.md, Section 33.5) for the settings `xy_persist`: off (iargs[2] 0), or the
// size, on, the two inputs as x + 256 y in iargs; the length in seconds (0: infinite), the picture rate, X's range,
// the tag and Y's range in args.
MainCmd main_xy_persist_command(yyjson_mut_val* xy_cfg, double tag);

// The level ranges the page sent last (persist_cfg["ranges"]), the scope's run state (running, armed, stopped) and the
// persistence's tag, for checks."""),
])

patch("gateway/src/main_page.cpp", [
    ("""enum { KIND_SCOPE = 1, KIND_SPECTRUM = 2, KIND_SPECTROGRAM = 3, KIND_PERSIST = 7 };""",
     """enum { KIND_SCOPE = 1, KIND_SPECTRUM = 2, KIND_SPECTROGRAM = 3, KIND_PERSIST = 7, KIND_XY_PERSIST = 9 };"""),
    ("""static int64_t g_persist_tag = 0;
static std::vector<PersistRange> g_persist_ranges;""",
     """static int64_t g_persist_tag = 0;
static std::vector<PersistRange> g_persist_ranges;
// The X-Y picture (slot 10; interfaces.md, Section 33.5): the number of the picture last read, and the tag of the
// settings sent last.
static uint64_t g_res_xy_n = 0;
static int64_t g_xy_tag = 0;
static void xy_persist_set();  // below, with the page's message; main_engine_setup sends it too"""),
    ("""// ---- commands to the engine ---------------------------------------------------------------------------------------------
""",
     """MainCmd main_xy_persist_command(yyjson_mut_val* c, double tag) {
    MainCmd cmd;
    cmd.code = CMD_XY_PERSIST_SET;
    const int64_t width = jint(c, "width", 0), height = jint(c, "height", 0);
    if (!(jbool(c, "on", false) && width >= kPersistMinSize && height >= kPersistMinSize)) {
        cmd.args = {0.0, g_persist_rate, 0.0, 0.0, tag, 0.0, 0.0};
        cmd.iargs = {0, 0, 0, 0};
        return cmd;
    }
    const double length = jstr(c, "length_by", "seconds") == "infinite" ? 0.0 : jnum(c, "length", 2.0);
    cmd.args = {length, g_persist_rate, jnum(c, "x_lo", -1.0), jnum(c, "x_hi", 1.0), tag, jnum(c, "y_lo", -1.0),
                jnum(c, "y_hi", 1.0)};
    cmd.iargs = {width, height, 1, jint(c, "x", 0) + 256 * jint(c, "y", 1)};
    return cmd;
}

// ---- commands to the engine ---------------------------------------------------------------------------------------------
"""),
    ("""static void spectrogram_message(const Msg* m) {""",
     """// The X-Y picture's settings from the main page (interfaces.md, Section 33.5), which passes on the X-Y window's: on or
// off, the length in seconds or infinite, the size (the window's plot area in CSS pixels), the two inputs and the
// ranges along x and y in FS, the window's number for the settings.
static void xy_persist_set() {
    yyjson_mut_val* c = S("xy_persist");
    if (G->results == nullptr || !has_slot("xy_persist")) {
        say("xy_persist", jbool(c, "on", false) ? "the X-Y picture needs the engine" : "");
        G->state_dirty = true;
        return;
    }
    g_xy_tag += 1;
    CmdResult r = send_cmd(main_xy_persist_command(c, static_cast<double>(g_xy_tag)));
    say("xy_persist", jbool(c, "on", false) || !cmd_ok(&r) ? gw_said(r) : "");
    jset_int(SD(), c, "records", 0);
    G->state_dirty = true;
}

static void xy_persist_message(const Msg* m) {
    yyjson_mut_doc* d = SD();
    yyjson_mut_val* c = S("xy_persist");
    if (mhas(m, "on")) jset_bool(d, c, "on", mbool(m, "on", false));
    static const char* const kBy[] = {"seconds", "infinite"};
    if (mstr_in(m, "length_by", kBy, 2)) jset_str(d, c, "length_by", mstr(m, "length_by", ""));
    if (mhas(m, "length")) jset_num(d, c, "length", clampd(mnum(m, "length", jnum(c, "length", 2.0)), 0.01, 1e6));
    if (mhas(m, "width")) {
        int64_t w = static_cast<int64_t>(clampd(mnum(m, "width", 0), kPersistMinSize, kPersistMaxWidth));
        jset_int(d, c, "width", w - w % 4);
    }
    if (mhas(m, "height"))
        jset_int(d, c, "height", static_cast<int64_t>(clampd(mnum(m, "height", 0), kPersistMinSize, kPersistMaxHeight)));
    if (mhas(m, "x")) jset_int(d, c, "x", static_cast<int64_t>(clampd(mnum(m, "x", 0), 0, 255)));
    if (mhas(m, "y")) jset_int(d, c, "y", static_cast<int64_t>(clampd(mnum(m, "y", 1), 0, 255)));
    for (const char* axis : {"x", "y"}) {  // each range [lo, hi] when both are numbers and lo < hi
        yyjson_val* rv = mget(m, axis[0] == 'x' ? "x_range" : "y_range");
        if (rv == nullptr || !yyjson_is_arr(rv) || yyjson_arr_size(rv) < 2) continue;
        const double lo = vnum(yyjson_arr_get(rv, 0), kNaN), hi = vnum(yyjson_arr_get(rv, 1), kNaN);
        if (!(std::isfinite(lo) && std::isfinite(hi) && lo < hi)) continue;
        jset_num(d, c, axis[0] == 'x' ? "x_lo" : "y_lo", lo);
        jset_num(d, c, axis[0] == 'x' ? "x_hi" : "y_hi", hi);
    }
    if (mhas(m, "seq")) {
        const double s = mnum(m, "seq", kNaN);
        jset_num(d, c, "seq", std::isnan(s) ? 0.0 : s);
    }
    xy_persist_set();
}

static void spectrogram_message(const Msg* m) {"""),
    ("""    else if (std::strcmp(kind, "persist") == 0)
        persist_message(m);""",
     """    else if (std::strcmp(kind, "persist") == 0)
        persist_message(m);
    else if (std::strcmp(kind, "xy_persist") == 0)
        xy_persist_message(m);"""),
    # the picture message, shared by the scope's persistence (kind 7) and the X-Y picture (kind 9)
    ("""static void send_persist() {
    // The message's layout with these fields: bit 17 of the header's flags, the second of the gateway's own (Section
    // 8: bits 0 to 15 are the engine's result flags, bit 16 the zero-run coding, bit 18 deflate).
    constexpr uint32_t kFlagFadeRows = 1u << 17;
    if (!jbool(S("persist"), "on", false) || !has_slot("persist")) return;
    if (!results_read_slot(G->results, "persist", g_res_persist_n, &g_scratch)) return;
    g_res_persist_n = g_scratch.number;
    PersistResultInfo info;
    std::memcpy(&info, g_scratch.raw_header + 152, sizeof(info));
    if (static_cast<int64_t>(round_half_even(info.tag)) != g_persist_tag) return;  // a picture of settings since replaced
    yyjson_mut_val* c = S("persist");
    jset_int(SD(), c, "records", static_cast<int64_t>(info.records));
    jset_int(SD(), c, "skipped", static_cast<int64_t>(info.skipped));
    jset_int(SD(), c, "dropped", static_cast<int64_t>(info.dropped));
    const uint32_t w = info.width, h = info.height;""",
     """// The binary message of a picture in g_scratch (kind 7, the scope's persistence, or 9, the X-Y picture; interfaces.md,
// Sections 24.5 and 33.5), with the page's number `seq` for its settings.
static std::string picture_frame(uint32_t kind, const PersistResultInfo& info, double seq) {
    // The message's layout with these fields: bit 17 of the header's flags, the second of the gateway's own (Section
    // 8: bits 0 to 15 are the engine's result flags, bit 16 the zero-run coding, bit 18 deflate).
    constexpr uint32_t kFlagFadeRows = 1u << 17;
    const uint32_t w = info.width, h = info.height;"""),
    ("""    std::string data = bin_header(KIND_PERSIST, g_scratch.h.channels, w * h,
                                  g_scratch.h.flags | (coded ? FLAG_ZERO_RUNS : 0u) | (deflated ? FLAG_DEFLATE : 0u) |
                                      kFlagFadeRows,
                                  g_scratch.h.x0, g_scratch.h.dx);""",
     """    std::string data = bin_header(kind, g_scratch.h.channels, w * h,
                                  g_scratch.h.flags | (coded ? FLAG_ZERO_RUNS : 0u) | (deflated ? FLAG_DEFLATE : 0u) |
                                      kFlagFadeRows,
                                  g_scratch.h.x0, g_scratch.h.dx);"""),
    ("""    bin_append_f64(&data, static_cast<double>(info.records));
    bin_append_f64(&data, jnum(c, "seq", 0.0));""",
     """    bin_append_f64(&data, static_cast<double>(info.records));
    bin_append_f64(&data, seq);"""),
    ("""    if (deflated)
        data.append(g_deflated);
    else
        data.append(reinterpret_cast<const char*>(body), body_n);
    gw_send_frame(V_PERSIST, data);
}""",
     """    if (deflated)
        data.append(g_deflated);
    else
        data.append(reinterpret_cast<const char*>(body), body_n);
    return data;
}

static void send_persist() {
    if (!jbool(S("persist"), "on", false) || !has_slot("persist")) return;
    if (!results_read_slot(G->results, "persist", g_res_persist_n, &g_scratch)) return;
    g_res_persist_n = g_scratch.number;
    PersistResultInfo info;
    std::memcpy(&info, g_scratch.raw_header + 152, sizeof(info));
    if (static_cast<int64_t>(round_half_even(info.tag)) != g_persist_tag) return;  // a picture of settings since replaced
    yyjson_mut_val* c = S("persist");
    jset_int(SD(), c, "records", static_cast<int64_t>(info.records));
    jset_int(SD(), c, "skipped", static_cast<int64_t>(info.skipped));
    jset_int(SD(), c, "dropped", static_cast<int64_t>(info.dropped));
    gw_send_frame(V_PERSIST, picture_frame(KIND_PERSIST, info, jnum(c, "seq", 0.0)));
}

// The engine's newest X-Y picture of the settings in force (slot 10), to the pages that ask for the view `xy_persist`
// (the main page, which passes it on to the X-Y window): kind 9, the layout of kind 7 with one picture, x0 the left of
// X's range and dx one column in FS (interfaces.md, Section 33.5).
static void send_xy_persist() {
    if (!jbool(S("xy_persist"), "on", false) || !has_slot("xy_persist")) return;
    if (!results_read_slot(G->results, "xy_persist", g_res_xy_n, &g_scratch)) return;
    g_res_xy_n = g_scratch.number;
    PersistResultInfo info;
    std::memcpy(&info, g_scratch.raw_header + 152, sizeof(info));
    if (static_cast<int64_t>(round_half_even(info.tag)) != g_xy_tag) return;  // a picture of settings since replaced
    yyjson_mut_val* c = S("xy_persist");
    jset_int(SD(), c, "records", static_cast<int64_t>(info.records));
    gw_send_frame(V_XY_PERSIST, picture_frame(KIND_XY_PERSIST, info, jnum(c, "seq", 0.0)));
}"""),
    ("""    send_persist();
    if (results_read_slot(G->results, "spectrum", g_res_spec_n, &g_scratch)) {""",
     """    send_persist();
    send_xy_persist();
    if (results_read_slot(G->results, "spectrum", g_res_spec_n, &g_scratch)) {"""),
    ("""    store_default("persist", "persist");
    store_default("scope_average", "scope_average");""",
     """    store_default("persist", "persist");
    store_default("scope_average", "scope_average");
    store_default("xy_persist", "xy_persist");
    g_xy_tag = 0;
    g_res_xy_n = 0;"""),
    ("""void main_results_closed() {
    g_res_scope_n = g_res_spec_n = g_res_persist_n = 0;""",
     """void main_results_closed() {
    g_res_scope_n = g_res_spec_n = g_res_persist_n = 0;
    g_res_xy_n = 0;"""),
    ("""        persist_set();  // off as well: an engine may keep it on from an earlier gateway
    spectrum_set();""",
     """        persist_set();  // off as well: an engine may keep it on from an earlier gateway
    xy_persist_set();  // the X-Y picture, off as well (Section 33.5)
    spectrum_set();"""),
    ("""    jset_val(d, m, "scope_average", jcopy(d, S("scope_average")));
}""",
     """    jset_val(d, m, "scope_average", jcopy(d, S("scope_average")));
    jset_val(d, m, "xy_persist", jcopy(d, S("xy_persist")));
}"""),
])

patch("gateway/src/server.h", [
    ("""    V_FILTER, V_CALIBRATION, V_PERSIST, V_SWEEP, V_READOUT, V_HISTOGRAM, V_COUNT""",
     """    V_FILTER, V_CALIBRATION, V_PERSIST, V_SWEEP, V_READOUT, V_HISTOGRAM, V_XY_PERSIST, V_COUNT"""),
])
patch("gateway/src/server.cpp", [
    ("""                                         "calibration", "persist", "sweep", "readout", "histogram"};""",
     """                                         "calibration", "persist", "sweep", "readout", "histogram", "xy_persist"};"""),
])
patch("gateway/src/gw_core.cpp", [
    ("""    const uint32_t kKindPersist = 7, kFlagFadeRows = 1u << 17;  // interfaces.md, Sections 8 and 24.5""",
     """    // the scope's persistence (kind 7) and the X-Y picture (kind 9; interfaces.md, Sections 8, 24.5 and 33.5)
    const uint32_t kKindPersist = 7, kKindXyPersist = 9, kFlagFadeRows = 1u << 17;"""),
    ("""    if (kind != kKindPersist || !(flags & kFlagFadeRows)) return false;""",
     """    if ((kind != kKindPersist && kind != kKindXyPersist) || !(flags & kFlagFadeRows)) return false;"""),
])
patch("gateway/src/state_defaults.inc", [
    ("""      R"json("type":"state")json"
    R"json(})json";""",
     """      R"json("type":"state",)json"
      R"json("xy_persist":{)json"
        R"json("height":0,"length":2.0,"length_by":"seconds","message":"","on":false,"records":0,"seq":0,)json"
        R"json("width":0,"x":0,"x_hi":1.0,"x_lo":-1.0,"y":1,"y_hi":1.0,"y_lo":-1.0)json"
      R"json(})json"
    R"json(})json";"""),
])
