"""The Python gateway retired (framework_plan.md, Section 36.9; the user's choice: keep a Python check library).

Removed (git rm): frontend/gateway.py; the gateway's services in frontend/scm_client (calibrationweb, filesweb,
impedanceweb, lockin, sweeper, recordings, datafiles, calexport); the Python recorder, frontend/recorder (its guide
moves to gateway/recorder/recording_guide.md); and the checks that test those directly: the thirteen that load
gateway.py, calibration_export_check.py, recordings_check.py and sweep_standin.py.

Kept as the check library: frontend/scm_client's engine access (layout, atomics, shm, engine, reader, results) and its
numerical references (input_filter, genfilter, calibration, measure, processing, monitor, delta, meters, fra,
impedance, accent), which the live and reference checks use.

Archived (git mv to notes/framework/scripts_archive/gateway_port/reference_tools/): the reference tools that ran the
Python gateway's code (files, filter, fra, gen, impedance, lockin, main, preview and sweep references, and
make_state_defaults.py); the reference data they wrote stays in gateway/checks/data, frozen.

Edited: the kept checks' text where it named the Python gateway, the calibration check's step 4 (the sample comparison
is information only, as the gateway designs its own equaliser), gateway/tools/live_suite.py (the five new live checks
in its list; the gateway from gateway_cmd.py) and smoke_check.py.

Argument: the repository root (a git work tree).
"""
import pathlib
import subprocess
import sys

root = pathlib.Path(sys.argv[1])


def git(*args):
    subprocess.run(["git", *args], cwd=root, check=True)


def patch(rel, edits):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{rel}: expected one match, found {n}: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(f"{rel}: {len(edits)} edits")


# ---- removed --------------------------------------------------------------------------------------------------------
services = ["calibrationweb", "filesweb", "impedanceweb", "lockin", "sweeper", "recordings", "datafiles", "calexport"]
checks = ["calibration_gateway_check", "files_check", "fra_filtered_check", "fra_outputs_check", "gateway_actions_check",
          "gateway_faults_check", "gateway_send_check", "genfilter_check", "impedance_page_render_check",
          "impedance_service_check", "meters_harmonics_check", "passthrough_gateway_check", "sweeper_check",
          "calibration_export_check", "recordings_check", "sweep_standin"]
git("mv", "frontend/recorder/recording_guide.md", "gateway/recorder/recording_guide.md")
git("rm", "-q", "frontend/gateway.py")
git("rm", "-q", *[f"frontend/scm_client/{m}.py" for m in services])
git("rm", "-q", "-r", "frontend/recorder")
git("rm", "-q", *[f"frontend/checks/{c}.py" for c in checks])

# ---- archived -------------------------------------------------------------------------------------------------------
arch = "notes/framework/scripts_archive/gateway_port/reference_tools"
(root / arch).mkdir(parents=True, exist_ok=True)
for t in ["files_reference", "filter_reference", "fra_reference", "gen_reference", "impedance_reference",
          "lockin_reference", "main_reference", "preview_reference", "sweep_reference", "make_state_defaults"]:
    git("mv", f"gateway/tools/{t}.py", f"{arch}/{t}.py")

# ---- edited ---------------------------------------------------------------------------------------------------------
patch("frontend/checks/calibration_end_to_end_check.py", [
    ("""     the same equaliser designed here, within the rounding of 32-bit floats (information only against the compiled
     gateway, which designs its own equaliser: framework_plan.md, Section 36.7). Against either gateway, the engine's""",
     """     the same equaliser designed here (information only: the gateway designs its own equaliser, which differs from
     this one at the rounding level, framework_plan.md, Section 36.7). The engine's"""),
    ("""            if not os.environ.get("SCM_GATEWAY_BIN"):
                check("4. the filtered ring against SciPy with the equaliser", err <= tol, detail)
            else:
                # The compiled gateway designs its own equaliser (a port of scipy's solver whose path parts from
                # Python's at the rounding level): the designs differ, mainly below the curve's range, where the curve
                # has no points and their error is not counted. The bands below judge it instead.
                print(f"INFO  4. the filtered ring against SciPy with the equaliser designed here (the compiled "
                      f"gateway designs its own): {detail}")""",
     """            # The gateway designs its own equaliser (a port of scipy's solver whose path parts from Python's at the
            # rounding level): the designs differ, mainly below the curve's range, where the curve has no points and
            # their error is not counted. The bands below judge it instead (framework_plan.md, Section 36.8).
            print(f"INFO  4. the filtered ring against SciPy with the equaliser designed here (the gateway designs its "
                  f"own): {detail}")"""),
])
patch("frontend/checks/end_to_end_check.py", [
    ("With --gateway-bin the compiled gateway (gateway/) runs in place of gateway.py, so that both are checked alike.",
     "With --gateway-bin that gateway.exe runs in place of the preset build gateway_cmd.py finds."),
    ('help="run this compiled gateway (gateway/, framework_plan.md Section 36) instead of gateway.py")',
     'help="run this gateway.exe instead of the preset build (gateway_cmd.py)")'),
])
patch("frontend/checks/files_live_check.py", [
    ("The gateway is the Python one, or the compiled one when SCM_GATEWAY_BIN names it (gateway_cmd.py).",
     "The gateway is the one gateway_cmd.py finds (SCM_GATEWAY_BIN, or the preset build)."),
])
patch("frontend/checks/fra_live_check.py", [
    ("The gateway is the Python one, or the compiled one when SCM_GATEWAY_BIN names its executable (gateway_cmd.py).",
     "The gateway is the one gateway_cmd.py finds (SCM_GATEWAY_BIN, or the preset build)."),
])
patch("frontend/checks/generator_live_check.py", [
    ("in shared mode) and a gateway (gateway.py, or the compiled one when SCM_GATEWAY_BIN names it), talks to the gateway",
     "in shared mode) and the gateway (the one gateway_cmd.py finds), talks to the gateway"),
    ("(SCM_ENGINE_BIN: the folder of engine.exe; SCM_GATEWAY_BIN: the compiled gateway, if it is the one to check)",
     "(SCM_ENGINE_BIN: the folder of engine.exe; SCM_GATEWAY_BIN: another gateway.exe than the preset build)"),
])
patch("gateway/tools/live_suite.py", [
    ('''"""Runs the live checks of frontend/checks one after the other against one gateway, the Python one or the compiled one
(SCM_GATEWAY_BIN, gateway_cmd.py), each with its own engine,''',
     '''"""Runs the live checks of frontend/checks one after the other against the gateway (the preset build, or
SCM_GATEWAY_BIN; gateway_cmd.py), each with its own engine,'''),
    ('''"page_render_check.py", "lockin_page_render_check.py", "persistence_render_check.py"]''',
     '''"page_render_check.py", "lockin_page_render_check.py", "persistence_render_check.py", "fra_live_check.py",
          "files_live_check.py", "meters_live_check.py", "generator_live_check.py", "all_pages_render_check.py"]'''),
    ('''    ap.add_argument("--gateway-bin", default="", help="the compiled gateway; without it, gateway.py")''',
     '''    ap.add_argument("--gateway-bin", default="", help="the gateway.exe to run (default: gateway_cmd.py's)")'''),
    ('''    if a.gateway_bin:
        env["SCM_GATEWAY_BIN"] = a.gateway_bin
    else:
        env.pop("SCM_GATEWAY_BIN", None)
    which = "compiled gateway" if a.gateway_bin else "gateway.py"''',
     '''    if a.gateway_bin:
        env["SCM_GATEWAY_BIN"] = a.gateway_bin
    which = a.gateway_bin or env.get("SCM_GATEWAY_BIN") or "the preset build of gateway.exe"'''),
])
patch("gateway/tools/smoke_check.py", [
    ('''"""A first check of a running gateway (either the Python one or the compiled one), without an engine:''',
     '''"""A first check of a running gateway, without an engine:'''),
])
print("done")
