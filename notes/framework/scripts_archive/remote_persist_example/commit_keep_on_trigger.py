"""The user's decision after the lost Single trace (framework_plan.md, Section 50.13): a change of the trigger or the
trigger mode does not start the persistence picture again; a change of the span or the trigger position does, and the
engine already does that itself within the scope's command (live_set_scope). The gateway therefore no longer sends the
persistence's settings again after a scope command: scope_set loses its comparison (main_scope_settings_key and
g_scope_persist_key go), main_engine_setup sends them to an engine just found in every case, main_check loses the
checks of the comparison, and its reference data's one step that sent them after a scope command (scenario live,
step 6, Run with a new trigger while the persistence is on) now expects the scope's command alone. With the notes:
interfaces.md, Section 24.5, the main page's information text on starting again, plan Sections 81.4 (a pointer) and
50.13 (the decision and its checks), the archive index.

Two uses, from the repository's root:

    python commit_keep_on_trigger.py export <folder>     HEAD's tree with these edits, for a clean build
    python commit_keep_on_trigger.py <commit message file> <own path> ...   commit, as ../remote_fra_example/commit_example.py

The export takes HEAD through git archive and applies the same edits to HEAD's blobs, so that what is built and checked
is what is committed, without the other sessions' uncommitted edits in the shared checkout.
"""
import importlib.util
import io
import json
import os
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def head_text(path):
    return subprocess.run(["git", "show", f"HEAD:{path}"], capture_output=True, check=True).stdout.decode("utf-8")


# ---- the gateway ------------------------------------------------------------------------------------------------------

MAIN_PAGE = [
    ("""static std::string g_scope_persist_key;  // the scope settings the persistence picture was started under (Section 81.4)
""", ""),
    ("""std::string main_scope_settings_key(yyjson_mut_val* c) {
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

""", ""),
    ("""    say("scope", gw_said(r));
    G->state_dirty = true;
    // New scope settings start the picture again: a new trigger, span, position or mode (Section 24.5). Single trace,
    // Run and Stop alone leave it, so that single traces build up one by one (plan Section 81.4).
    const std::string key = main_scope_settings_key(S("scope"));
    const bool changed = key != g_scope_persist_key;
    g_scope_persist_key = key;
    if (changed && jbool(S("persist"), "on", false)) persist_set();
}
""",
     """    say("scope", gw_said(r));
    G->state_dirty = true;
    // The persistence picture is not started again here (interfaces.md, Section 24.5; framework_plan.md, Section 50.13):
    // the engine starts it again itself within this command when the span or the trigger position changes, which move
    // its columns (live_set_scope), and a change of the trigger or the trigger mode keeps it, as the user chose. The
    // persistence's settings sent after this command would also clear a single trace that the engine had counted in
    // the meantime.
}
"""),
    ("""    gw_cmd(CMD_DELTA_SET, 0, {jnum(S("scope"), "delta", 0.0)});
    g_scope_persist_key.clear();  // an engine just found takes the persistence's settings with the scope's
    if (g_scope_state == "stopped") {
        gw_cmd(CMD_SCOPE_OFF);
        g_scope_persist_key = main_scope_settings_key(S("scope"));  // the picture starts with persist_set below
    } else {
        scope_set();  // with the persistence, when it is on
    }
    scope_average_set();  // off as well: an engine may keep an average from an earlier gateway (Section 52)
    if (g_scope_state == "stopped" || !jbool(S("persist"), "on", false))
        persist_set();  // off as well: an engine may keep it on from an earlier gateway
""",
     """    gw_cmd(CMD_DELTA_SET, 0, {jnum(S("scope"), "delta", 0.0)});
    if (g_scope_state == "stopped")
        gw_cmd(CMD_SCOPE_OFF);
    else
        scope_set();
    scope_average_set();  // off as well: an engine may keep an average from an earlier gateway (Section 52)
    persist_set();  // on or off: an engine may keep it, with another picture, from an earlier gateway
"""),
]

MAIN_PAGE_H = [
    ("""// The scope settings the persistence picture is started under (plan Section 81.4): command 30's arguments for the
// trigger mode chosen (auto, normal or free, not Single's arming), without the points asked for, as text. The gateway
// starts the picture again when they change, not on Single trace, Run or Stop alone.
std::string main_scope_settings_key(yyjson_mut_val* scope_cfg);
""", ""),
]

MAIN_CHECK = [
    ("""        // The scope settings the persistence picture is started under (plan Section 81.4): the points asked for and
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
""", ""),
]


def reference_edit():
    """main_gateway.json, written in its own layout (json.dumps without indentation, as
    main_reference_persist_ranges.py found): scenario live, step 6 (Run with a new trigger while the persistence is on)
    sends the scope's command alone, its state unchanged (the persistence's record was already that of step 5). The
    persistence's settings that step 6 no longer sends no longer count the gateway's picture tag up, so the tags of the
    settings in steps 7 and 8 (args[4] of the last code 39 of each) are one lower: 3 and 4 for 4 and 5."""
    path = "gateway/checks/data/main_gateway.json"
    raw = head_text(path)
    d = json.loads(raw)
    if json.dumps(d) != raw.rstrip("\n"):
        sys.exit(f"{path}: not in json.dumps's layout; stop")
    step = d["scenarios"]["live"]["steps"][6]
    if step["message"] != {"type": "scope", "action": "run", "gen_tone": 2, "trigger": "window", "low": -0.1,
                           "high": 0.4} or [c["code"] for c in step["commands"]] != [30, 39, 39]:
        sys.exit(f"{path}: scenario live, step 6 is not the one expected; stop")
    step["commands"] = step["commands"][:1]
    for k, old_tag in ((7, 4.0), (8, 5.0)):
        last = d["scenarios"]["live"]["steps"][k]["commands"][-1]
        if last["code"] != 39 or last["args"][4] != old_tag:
            sys.exit(f"{path}: scenario live, step {k}: the last command is not code 39 with tag {old_tag:g}; stop")
        last["args"][4] = old_tag - 1.0
    return raw, json.dumps(d) + ("\n" if raw.endswith("\n") else "")


EDITS = {
    "gateway/src/main_page.cpp": MAIN_PAGE,
    "gateway/src/main_page.h": MAIN_PAGE_H,
    "gateway/checks/main_check.cpp": MAIN_CHECK,
}
_raw, _new = reference_edit()
EDITS["gateway/checks/data/main_gateway.json"] = [(_raw, _new)]

# the notes and the page's text, added once the build and the checks have run (NOTES below)
try:
    notes = load("keep_on_trigger_notes", os.path.join(HERE, "keep_on_trigger_notes.py"))
    for path, edits in notes.EDITS.items():
        EDITS.setdefault(path, []).extend(edits)
except FileNotFoundError:
    pass


def export(folder):
    data = subprocess.run(["git", "archive", "--format=zip", "HEAD"], capture_output=True, check=True).stdout
    zipfile.ZipFile(io.BytesIO(data)).extractall(folder)
    for path, edits in EDITS.items():
        text = head_text(path)
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"{path}: anchor found {text.count(old)} times: {old[:60]!r}")
            text = text.replace(old, new)
        with open(os.path.join(folder, path), "wb") as f:
            f.write(text.encode("utf-8"))
        print(f"{path}: edited")
    print(f"exported HEAD {subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()} with the edits to {folder}")


if __name__ == "__main__":
    if sys.argv[1] == "export":
        export(sys.argv[2])
    else:
        commit_example = load("commit_example", os.path.join(HERE, "..", "remote_fra_example", "commit_example.py"))
        commit_example.EDITS = EDITS
        commit_example.main()
