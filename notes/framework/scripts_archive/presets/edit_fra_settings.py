"""The FRA page's form kept by the gateway (framework_plan.md, Section 86.14, the first change): in gateway/src/fra.cpp,
the store's object "fra_settings" set from the defaults in fra_init, the message {type: "fra", action: "settings",
settings} merged into it from any page before the view check, and the state's field fra_settings. Keeps the file's
CRLF line ends; each old text must occur once. Run once, from gateway/src. The later edits of the presets' work were
made by hand.

Run:  python edit_fra_settings.py   (in gateway/src)
"""
from pathlib import Path

p = Path("fra.cpp")
t = p.read_bytes().decode("utf-8").replace("\r\n", "\n")


def rep(old, new):
    global t
    assert t.count(old) == 1, (t.count(old), old[:80])
    t = t.replace(old, new)


rep("""    g_test_mode = false;
    g_test_fra = nullptr;
    g_test_imp = nullptr;
}

bool fra_route_init() {""", """    g_test_mode = false;
    g_test_fra = nullptr;
    g_test_imp = nullptr;
    store_default("fra_settings", "fra_settings");
}

// The FRA page's form, kept by the gateway so that every page and a preset find it (framework_plan.md, Section
// 86.14; interfaces.md, Section 13): the store's object "fra_settings", the defaults the page starts with.
static yyjson_mut_val* fra_settings() {
    yyjson_mut_val* c = jget(G->store.root, "fra_settings");
    if (c == nullptr || !yyjson_mut_is_obj(c)) c = store_default("fra_settings", "fra_settings");
    return c;
}

// {type: "fra", action: "settings", settings: {...}}: the form's fields merged into the kept settings, each only as
// the kind it has (jmerge_typed); the gate's taper may be null (the page's automatic taper). From any page, since a
// preset is loaded from whichever page's gear; nothing is sent to the engine and nothing is answered.
static void fra_settings_message(const Msg* m) {
    yyjson_val* st = mget(m, "settings");
    if (st == nullptr || !yyjson_is_obj(st)) return;
    yyjson_mut_val* c = fra_settings();
    std::vector<std::string> refused;
    jmerge_typed(G->store.doc, c, st, &refused);
    yyjson_val* gate = yyjson_obj_get(st, "gate");
    yyjson_val* taper = gate != nullptr && yyjson_is_obj(gate) ? yyjson_obj_get(gate, "taper_ms") : nullptr;
    yyjson_mut_val* cg = jget(c, "gate");
    if (taper != nullptr && yyjson_is_null(taper) && cg != nullptr && yyjson_mut_is_obj(cg))
        jset_null(G->store.doc, cg, "taper_ms");
    G->state_dirty = true;
}

bool fra_route_init() {""")

rep("""    if (std::strcmp(kind, "fra") != 0) return false;
""", """    if (std::strcmp(kind, "fra") != 0) return false;
    if (mstr_is(m, "action", "settings")) {  // from any page (Section 86.14), before the view check below
        fra_settings_message(m);
        return true;
    }
""")

rep("""void fra_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_bool(d, m, "fra_available", fra_slot_available());
    jset_str(d, m, "fra_phase", g_phase);
}""", """void fra_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_bool(d, m, "fra_available", fra_slot_available());
    jset_str(d, m, "fra_phase", g_phase);
    jset_val(d, m, "fra_settings", jcopy(d, fra_settings()));
}""")
p.write_bytes(t.replace("\n", "\r\n").encode("utf-8"))
print("fra.cpp edited")
