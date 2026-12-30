"""The checks of plan Section 38.12 as built: gateway/checks/main_check.cpp reads the state message's program (its
build, commit, dirty and version as the gateway was built with them, the version agreeing with the build and the
commit), and frontend/checks/settings_check.js the Settings dialog's line after the Licences link for a numbered build,
an unnumbered build from changed sources, and a state without program. Exact replacements found once; the files keep
their line ends.

    python edit_build_number_checks.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

MAIN = [
    ("""    check_str("state.platform, the build's", sd ? Str(yyjson_doc_get_root(sd), "platform") : "", built);
    if (sd) yyjson_doc_free(sd);
}""",
     """    check_str("state.platform, the build's", sd ? Str(yyjson_doc_get_root(sd), "platform") : "", built);
    // the program's build (framework_plan.md, Section 38.12): as the gateway was built with it, its version the build
    // number and the commit, "N+H" (".dirty" for changed sources), or "unnumbered" without a number
    yyjson_val* pg = sd ? yyjson_obj_get(yyjson_doc_get_root(sd), "program") : nullptr;
    yyjson_val* b = pg ? yyjson_obj_get(pg, "build") : nullptr;
    yyjson_val* dirty = pg ? yyjson_obj_get(pg, "dirty") : nullptr;
    check_num("state.program.build, the build's number", b && yyjson_is_int(b) ? double(yyjson_get_sint(b)) : -1.0,
              double(SCM_PROGRAM_BUILD), 0);
    check_str("state.program.commit, the build's commit", pg ? Str(pg, "commit") : "(none)", SCM_PROGRAM_COMMIT);
    check_str("state.program.version, the build's version", pg ? Str(pg, "version") : "(none)", SCM_PROGRAM_VERSION);
    check_num("state.program.dirty (1 = sources changed)", dirty && yyjson_is_true(dirty) ? 1.0 : 0.0,
              double(SCM_PROGRAM_DIRTY), 0);
    const std::string number = SCM_PROGRAM_BUILD > 0 ? std::to_string(SCM_PROGRAM_BUILD) : "unnumbered";
    const std::string commit = SCM_PROGRAM_COMMIT;
    const std::string want = commit.empty() ? number : number + "+" + commit + (SCM_PROGRAM_DIRTY ? ".dirty" : "");
    check_str("  the version made of the number and the commit", SCM_PROGRAM_VERSION, want);
    if (sd) yyjson_doc_free(sd);
}"""),
]

SETTINGS = [
    ("""    pageWs.receive(state());
    check("a state on the page's connection reaches the dialog: the input list filled, the device in use (1 = yes)",
          yes(E["in-device"].options.length === 1 && E["in-device"].value === "{usb}"), 1, 0);""",
     """    pageWs.receive(state());
    check("a state on the page's connection reaches the dialog: the input list filled, the device in use (1 = yes)",
          yes(E["in-device"].options.length === 1 && E["in-device"].value === "{usb}"), 1, 0);
    // the program's build after the Licences link (framework_plan.md, Section 38.12)
    const versionLine = () => (E["hdr-version"] ? E["hdr-version"].textContent : "(no element)");
    check(`a state without the program's build: the line after Licences empty ("${versionLine()}"; 1 = yes)`,
          yes(versionLine() === ""), 1, 0);
    pageWs.receive(state({program: {build: 1919, commit: "04e9c2c7", dirty: false, version: "1919+04e9c2c7"}}));
    check(`build 1919 at 04e9c2c7: named after Licences ("${versionLine()}"; 1 = yes)`,
          yes(versionLine() === " · soundcardlab build 1919 (04e9c2c7)"), 1, 0);
    pageWs.receive(state({program: {build: 0, commit: "04e9c2c7", dirty: true, version: "unnumbered+04e9c2c7.dirty"}}));
    check(`an unnumbered build from changed sources ("${versionLine()}"; 1 = yes)`,
          yes(versionLine() === " · soundcardlab, an unnumbered build (04e9c2c7, changed sources)"), 1, 0);
    pageWs.receive(state());"""),
]


def apply(path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path)


apply(ROOT / "gateway" / "checks" / "main_check.cpp", MAIN)
apply(ROOT / "frontend" / "checks" / "settings_check.js", SETTINGS)
