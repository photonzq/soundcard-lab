"""The two commits of the user's choices of plan Section 118.5 as built and of the examples as shipped, on main in the
shared checkout, each through a temporary index: main's tree with the part's paths alone replaced.

  --part fit        the curve fit's new defaults and stable poles: the gateway's fit, its settings and the store's
                    defaults, the checks and the Python reference with its data, the dialog's tick box, the scripts,
                    records and Figure 372; plan Sections 118 (citations, 118.5's heading) and 120, interfaces.md
                    Section 13.8, preset_file_format.md, preset.cpp and preset_check.cpp, the README's rows
  --part examples   the examples for the exported scripts and what changed in the scripts the page writes: fra.js,
                    fra_export.js and their checks, frontend/examples, the package's install and checks, Figure 373;
                    plan Table 294's rows and Section 121, interfaces.md Section 13.9, BUILDING.md, CMakeLists.txt, the
                    README's row

A part's own files come from the working files as Python reads them (text with its line endings made LF, the PNGs as
they are). The files other sessions also edit are main's versions with the edit functions of
notes_pzfit_defaults_built.py and edit_pzfit_defaults_shared.py applied. Then main moved with its old value as a guard,
the real index of these paths reset to it, and every committed blob compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/pz_fit/commit_pzfit_defaults_built.py --part P
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import edit_pzfit_defaults_shared as shared  # noqa: E402
import notes_pzfit_defaults_built as notes  # noqa: E402

PZ = "notes/framework/scripts_archive/pz_fit/"
RR = "notes/framework/research_records/pz_fit/"
FIG = "notes/framework/figures/"
PARTS = {
    "fit": {
        "own": [
            "gateway/src/pz_fit.cpp", "gateway/src/pz_fit.h", "gateway/src/fra_fit.cpp",
            "gateway/src/state_defaults.inc",
            "gateway/checks/pzfit_check.cpp", "gateway/checks/data/pzfit_reference.json", "frontend/web/fra_fit.js",
            PZ + "pzfit_reference.py", PZ + "pzfit_stable_proto.py", PZ + "edit_pzfit_defaults_shared.py",
            PZ + "fig_pzfit_defaults.py", PZ + "notes_pzfit_defaults_built.py", PZ + "commit_pzfit_defaults_built.py",
            RR + "stable_proto.txt", RR + "stable_proto_chosen.txt", FIG + "framework_pzfit_defaults.png",
        ],
        "shared": {
            "gateway/src/preset.cpp": shared.edit_preset_cpp,
            "gateway/checks/preset_check.cpp": shared.edit_preset_check,
            "notes/framework/interfaces.md": shared.edit_interfaces,
            "notes/framework/preset_file_format.md": shared.edit_preset_format,
            "notes/framework/framework_plan.md": notes.edit_plan_fit,
            "notes/framework/scripts_archive/README.md": notes.edit_readme_fit,
        },
        "message": (
            "Curve fit: the floor 0.003, the delay fitted from three starts and stable poles by default, the user's "
            "choices of plan Section 118.5. The floor of Eq. 459 defaults to 0.003 (dialog, gateway, store, "
            "reference); the delay is fitted by default, its starts Eq. 460 over the top octave, over the octave below "
            "it and 0, each a whole fit, the good fit with the fewest roots kept (Table 302); the tick box Stable "
            "poles, on by default, moves the reweighted fit's poles on the right to their mirror images and bounds "
            "every free pole's real part at 0 in the refinement (setting stable, in presets too). The loop's automatic "
            "fit: good at 8 poles and 7 "
            "zeros, all stable, T -5.32 us, within 0.019 dB (Figure 372). Plan Section 120 (Eq. 476), Section 118's "
            "MP3 citations to their equation; interfaces.md 13.8, preset_file_format.md; pzfit_check (432), "
            "preset_check (129), fra_check, the page checks and the dialog's headless check"
        ),
    },
    "examples": {
        "own": [
            "frontend/web/fra.js", "frontend/web/fra_export.js", "frontend/checks/fra_export_check.js",
            "frontend/checks/fra_page_check.js", "frontend/examples/README.txt",
            "frontend/examples/fra_loopback_e2x2.py",
            "frontend/examples/fra_script_bode.py", "frontend/examples/fra_script_lti.py",
            "packaging/README-windows.txt", "packaging/README-linux.txt", "packaging/package_check_windows.py",
            "packaging/package_check_linux.py", "notes/framework/scripts_archive/fra_export/fra_example_export.py",
            FIG + "framework_fra_examples_bode.png",
        ],
        "shared": {
            "CMakeLists.txt": notes.edit_cmake,
            "BUILDING.md": notes.edit_building,
            "notes/framework/interfaces.md": notes.edit_interfaces_examples,
            "notes/framework/framework_plan.md": notes.edit_plan_examples,
            "notes/framework/scripts_archive/README.md": notes.edit_readme_examples,
        },
        "message": (
            "Examples for the scripts the FRA page saves, in the release package: frontend/examples holds "
            "fra_script_bode.py (data and model, the deviation within the band fitted), fra_script_lti.py (the "
            "roots, the model checked against H_model, the step response from partial fractions of any multiplicity, "
            "the delay as a shift and as a Pade approximant for T >= 0) and fra_loopback_e2x2.py, the E2x2's loop "
            "with its fully automatic fit as Save .py writes it; installed in examples/ (CMakeLists.txt, package "
            "READMEs and checks, BUILDING.md). The scripts the page writes gain region_hz, give MATLAB's zpk an "
            "InputDelay only for T >= 0, name no notes of the repository, and say the data's basis in plain sentences. "
            "Plan Section 121 (Eqs. 477 "
            "and 478, Table 303, Figure 373), Table 294's rows, interfaces.md 13.9; fra_export_check and fra_page_check"
        ),
    },
}


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    data = open(path, "rb").read()
    return data if b"\0" in data or path.endswith(".png") else data.replace(b"\r\n", b"\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", required=True, choices=sorted(PARTS))
    part = PARTS[ap.parse_args().part]
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    meant = {p: content(p) for p in part["own"]}
    for path, edit in part["shared"].items():
        old = git("show", f"{head}:{path}").decode("utf-8")
        meant[path] = edit(old).encode("utf-8")
        print(f"{path}: main's version with these edits equals the working file: {meant[path] == content(path)}")
    fd, index = tempfile.mkstemp(prefix="pzfit-defaults-index-")
    os.close(fd)
    os.remove(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        git("read-tree", head, env=env)
        for path, data in meant.items():
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
            listed = git("ls-tree", head, "--", path).decode().split()
            mode = listed[0] if listed else "100644"
            git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    finally:
        if os.path.exists(index):
            os.remove(index)
    commit = git("commit-tree", tree, "-p", head, "-m", part["message"]).decode().strip()
    git("update-ref", "refs/heads/main", commit, head)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")


if __name__ == "__main__":
    main()
