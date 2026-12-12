"""After gateway/PORTING.md and the last two reference generators moved to the archive: the links in the READMEs, the
plan and the contract point to gateway/README.md or to the archived note, and the gateway checks' comments and
messages name the archived reference generators (the data in gateway/checks/data is frozen; a missing file is
restored, not regenerated). Argument: the repository root. Stops if a passage is not found as often as expected.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
ARCH = "notes/framework/scripts_archive/gateway_port/reference_tools/"


def edit(rel, pairs):
    p = root / rel
    b = p.read_bytes()
    crlf = b"\r\n" in b
    s = b.decode("utf-8").replace("\r\n", "\n")
    for item in pairs:
        old, new = item[0], item[1]
        count = item[2] if len(item) > 2 else 1
        if s.count(old) != count:
            sys.exit(f"{rel}: {old[:70]!r} found {s.count(old)} times, expected {count}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("README.md", [
    ("and its recorder (see `gateway/PORTING.md`).", "and its recorder (see `gateway/README.md`)."),
])
edit("frontend/README.md", [
    ("(`gateway/`, a compiled program; `gateway/PORTING.md`).", "(`gateway/`, a compiled program; `gateway/README.md`)."),
    ("the gateway's `gateway` and `recorder`, `gateway/PORTING.md`):", "the gateway's `gateway` and `recorder`, `gateway/README.md`):"),
])
edit("notes/framework/framework_plan.md", [
    ("proceeds. `gateway/PORTING.md` states the rules each part follows;",
     "proceeds. The port's note (`gateway/PORTING.md`, archived as `scripts_archive/gateway_port/PORTING.md`; the gateway's\n"
     "current description is `gateway/README.md`) states the rules each part follows;"),
    ("`gateway/PORTING.md` names the C++ file that ports each module.",
     "The port's note, archived as `scripts_archive/gateway_port/PORTING.md`, names the C++ file that ports each module."),
    ("(`calibration_reference.py`, `eqfit_reference.py`) still run.",
     "(`calibration_reference.py`, `eqfit_reference.py`) moved there as well later, with the port's note; the gateway's\n"
     "current description is `gateway/README.md`."),
    ("written, with Section 8 pointing to `gateway/PORTING.md` for the C++ file.",
     "written, with Section 8 pointing to the port's note (now archived) for the C++ file."),
])
edit("notes/framework/interfaces.md", [
    ("module or function as the gateway's, `gateway/PORTING.md` names the C++ file that ports it;",
     "module or function as the gateway's, the port's note (archived as\n"
     "`notes/framework/scripts_archive/gateway_port/PORTING.md`) names the C++ file that ports it;"),
])

# The gateway checks: comments name the archived generators; messages for missing data say the data is frozen.
checks = {
    "gateway/checks/eqfit_check.cpp": [("gateway/tools/eqfit_reference.py", ARCH + "eqfit_reference.py")],
    "gateway/checks/files_check.cpp": [("gateway/tools/files_reference.py", ARCH + "files_reference.py")],
    "gateway/checks/filter_check.cpp": [
        ("values gateway/tools/filter_reference.py writes", "values " + ARCH + "filter_reference.py wrote"),
        ("failed: the reference files are missing (run gateway/tools/filter_reference.py)",
         "failed: the reference files are missing; they are frozen in gateway/checks/data (restore them from the "
         "repository; gateway/README.md, Checks)"),
    ],
    "gateway/checks/fra_check.cpp": [("gateway/tools/fra_reference.py", ARCH + "fra_reference.py")],
    "gateway/checks/gen_check.cpp": [
        ("reference values come from gateway/tools/gen_reference.py", "reference values came from " + ARCH + "gen_reference.py"),
        ('gen_messages.json (run "\n                    "gateway/tools/gen_reference.py)\\n"',
         'gen_messages.json are missing; they are frozen (restore them from "\n'
         '                    "the repository; gateway/README.md, Checks)\\n"'),
    ],
    "gateway/checks/impedance_check.cpp": [
        ("with the reference values that gateway/tools/\n// impedance_reference.py writes into checks/data:",
         "with the reference values that\n// " + ARCH + "impedance_reference.py wrote into checks/data:"),
        ('"FAIL cannot read %s (run gateway/tools/impedance_reference.py)\\n"',
         '"FAIL cannot read %s (frozen reference data: restore it from the repository; gateway/README.md, Checks)\\n"'),
    ],
    "gateway/checks/lockin_check.cpp": [("gateway/tools/lockin_reference.py writes", ARCH + "lockin_reference.py wrote")],
    "gateway/checks/main_check.cpp": [("gateway/tools/main_reference.py", ARCH + "main_reference.py")],
    "gateway/checks/meters_check.cpp": [("gateway/tools/filter_reference.py writes", ARCH + "filter_reference.py wrote")],
    "gateway/checks/preview_check.cpp": [("gateway/tools/preview_reference.py", ARCH + "preview_reference.py")],
    "gateway/checks/sweep_check.cpp": [("gateway/tools/sweep_reference.py", ARCH + "sweep_reference.py")],
}
for rel, pairs in checks.items():
    edit(rel, pairs)

# Applied by hand afterwards: frontend/README.md's table row "Gateway", "`gateway/PORTING.md` describes its parts and
# its checks" -> "`gateway/README.md` describes ...".
