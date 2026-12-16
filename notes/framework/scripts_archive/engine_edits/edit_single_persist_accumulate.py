"""Single traces build up in the scope's persistence picture (framework_plan.md, Section 81.4). The gateway sends the
persistence settings again (which starts the picture again) only when the scope settings differ from those the
picture was started under, the trigger mode chosen and not Single's arming, the points asked for left out
(main_scope_settings_key); Single trace, Run and Stop alone leave the picture. The engine keeps the picture when the
scope, switched off by Stop, is set again with the same span and trigger position. main_check and core_checks gain
their cases. Each replacement must match exactly once. Argument: the repository root.

    python edit_single_persist_accumulate.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: expected one match, found {n}: {old[:80]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("gateway/src/main_page.h", [
    ("""std::string main_scope_mode(yyjson_mut_val* scope_cfg, const std::string& scope_state);""",
     """std::string main_scope_mode(yyjson_mut_val* scope_cfg, const std::string& scope_state);
// The scope settings the persistence picture is started under (plan Section 81.4): command 30's arguments for the
// trigger mode chosen (auto, normal or free, not Single's arming), without the points asked for, as text. The gateway
// starts the picture again when they change, not on Single trace, Run or Stop alone.
std::string main_scope_settings_key(yyjson_mut_val* scope_cfg);"""),
])

edit("gateway/src/main_page.cpp", [
    ("""static std::string g_scope_state = "running";  // running, armed (single: waiting), stopped""",
     """static std::string g_scope_state = "running";  // running, armed (single: waiting), stopped
static std::string g_scope_persist_key;  // the scope settings the persistence picture was started under (Section 81.4)"""),
    ("""int64_t main_spectrum_count(yyjson_mut_val* c, double fs) {""",
     """std::string main_scope_settings_key(yyjson_mut_val* c) {
    MainCmd cmd = main_scope_command(c, jstr(c, "mode", "auto").c_str());
    if (cmd.iargs.size() > 2) cmd.iargs[2] = 0;  // the points asked for: they do not change the picture
    std::string key;
    for (int64_t v : cmd.iargs) key += std::to_string(v) + ",";
    for (double v : cmd.args) {  // each number by its bits, so that any change counts
        uint64_t bits;
        std::memcpy(&bits, &v, sizeof(bits));
        key += std::to_string(bits) + ",";
    }
    return key;
}

int64_t main_spectrum_count(yyjson_mut_val* c, double fs) {"""),
    ("""    if (jbool(S("persist"), "on", false)) persist_set();  // new scope settings start the picture again (Section 24.4)""",
     """    // New scope settings start the picture again: a new trigger, span, position or mode (Section 24.5). Single trace,
    // Run and Stop alone leave it, so that single traces build up one by one (plan Section 81.4).
    const std::string key = main_scope_settings_key(S("scope"));
    const bool changed = key != g_scope_persist_key;
    g_scope_persist_key = key;
    if (changed && jbool(S("persist"), "on", false)) persist_set();"""),
    ("""    if (g_scope_state == "stopped")
        gw_cmd(CMD_SCOPE_OFF);
    else
        scope_set();  // with the persistence, when it is on""",
     """    g_scope_persist_key.clear();  // an engine just found takes the persistence's settings with the scope's
    if (g_scope_state == "stopped") {
        gw_cmd(CMD_SCOPE_OFF);
        g_scope_persist_key = main_scope_settings_key(S("scope"));  // the picture starts with persist_set below
    } else {
        scope_set();  // with the persistence, when it is on
    }"""),
])

edit("engine/src/live.cpp", [
    ("""    // The persistence picture's columns are the span from the trace's start: another span or trigger position makes
    // its traces incomparable with the counted ones, so the picture starts again (other settings keep it).
    const uint64_t pre = s->scope.pre_frames < s->scope.span ? s->scope.pre_frames : s->scope.span;
    const bool same_axis = L->scope_on && L->scope.cfg.span == s->scope.span && L->scope.cfg.pre_frames == pre;""",
     """    // The persistence picture's columns are the span from the trace's start: another span or trigger position makes
    // its traces incomparable with the counted ones, so the picture starts again (other settings keep it, also after
    // the scope was switched off, so that the single traces taken after a Stop build up; plan Section 81.4).
    const uint64_t pre = s->scope.pre_frames < s->scope.span ? s->scope.pre_frames : s->scope.span;
    const bool same_axis = L->scope.cfg.span == s->scope.span && L->scope.cfg.pre_frames == pre;"""),
])

edit("engine/diagnostics/core_checks.cpp", [
    ("""    check("same span and position: the picture is kept (traces)", static_cast<double>(L.persist.records), 333, 0);""",
     """    check("same span and position: the picture is kept (traces)", static_cast<double>(L.persist.records), 333, 0);
    live_scope_off(&L);  // Stop, then Single or Run with the same settings (plan Section 81.4)
    ss.scope.mode = TRIG_SINGLE;
    live_set_scope(&L, &ss);
    check("the scope off, then set again in single mode, same span and position: the picture is kept (traces)",
          static_cast<double>(L.persist.records), 333, 0);
    ss.scope.mode = TRIG_NORMAL;
    live_set_scope(&L, &ss);"""),
])

edit("gateway/checks/main_check.cpp", [
    ("""        // The X-Y picture's command 49 (interfaces.md, Section 33.5): input 2 along x and input 1 along y, 400 x 300""",
     """        // The scope settings the persistence picture is started under (plan Section 81.4): the points asked for and
        // Single's arming (the state, not the settings) leave them; a new trigger level, mode or position changes them.
        {
            yyjson_mut_val* sc = yyjson_mut_obj(d);
            jset_str(d, sc, "mode", "normal");
            jset_num(d, sc, "level", 0.1);
            jset_num(d, sc, "span", 0.01);
            jset_num(d, sc, "position", 0.1);
            jset_int(d, sc, "pixels", 800);
            const std::string k0 = main_scope_settings_key(sc);
            jset_int(d, sc, "pixels", 1200);
            check_int("persistence's scope settings: other points asked for, the same (1 = same)",
                      main_scope_settings_key(sc) == k0 ? 1 : 0, 1);
            check_int("persistence's scope settings: Single's arming is the state, not the settings (1 = same)",
                      main_scope_mode(sc, "armed") == "single" && main_scope_settings_key(sc) == k0 ? 1 : 0, 1);
            jset_num(d, sc, "level", 0.2);
            const std::string k1 = main_scope_settings_key(sc);
            check_int("persistence's scope settings: another trigger level, others (1 = other)", k1 != k0 ? 1 : 0, 1);
            jset_str(d, sc, "mode", "auto");
            const std::string k2 = main_scope_settings_key(sc);
            check_int("persistence's scope settings: another trigger mode, others (1 = other)", k2 != k1 ? 1 : 0, 1);
            jset_num(d, sc, "position", 0.5);
            check_int("persistence's scope settings: another trigger position, others (1 = other)",
                      main_scope_settings_key(sc) != k2 ? 1 : 0, 1);
        }
        // The X-Y picture's command 49 (interfaces.md, Section 33.5): input 2 along x and input 1 along y, 400 x 300"""),
])
