"""Plan Section 121.5, the builds and checks of 5573cf3e on the Linux test computer and on Windows, and the two fixes
they asked for: pzfit_check's reference run that ended in different places on the two systems, replaced, and
fra_export_check.js finding a Python with NumPy and SciPy, else skipping the scripts' runs and saying so; interfaces.md
Section 13.9's line on that check; the archive README's rows. RESULTS holds the reruns' outcome, filled in after them.
Each edit of a shared file is a function of its text, so that commit_pzfit_builds.py applies the same edits to the
committed versions; the working files get them right before the commit.

Run:  python notes_pzfit_builds.py              (writes the shared files)
      python notes_pzfit_builds.py --preview OUT.md
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from notes_pzfit_auto import WIDTH, bullets, edited, wrap  # noqa: E402

FW = HERE.parents[1]
PLAN = FW / "framework_plan.md"
README = FW / "scripts_archive" / "README.md"
INTERFACES = FW / "interfaces.md"

INTRO = (
    "5573cf3e was built and checked on the Linux test computer, as the user asked (\"Check on Linux\"), and the "
    "Windows build trees beside the package were brought to it (\"update windows files as well\"). Two check programs "
    "failed at first; both are fixed here, and the checks were run again on both systems."
)

ITEMS = [
    "The Linux test computer, from an export of 5573cf3e in a scratch home: `build.sh --run-checks` with no warning. "
    "`pzfit_check` failed 5 of 432 checks, all in one run: the Refine with stable poles from the advanced fit's 28 "
    "roots, a fit that fails far above the noise ($\\chi^2_\\nu \\approx 8000$) in a flat valley of Eq. 454, where "
    "gcc's and MSVC's arithmetic end its 100 evaluations in different places. It is replaced by a Refine with stable "
    "poles from A's own fit with its real pole put in the right half-plane, which Python and both systems refine back "
    "to A's fit ($\\chi^2_\\nu = 0.8294$): 432 checks pass on both.",
    "`fra_export_check.js` failed there for want of a Python with NumPy and SciPy, the system's `python3` having "
    "neither, and on Windows `build.ps1` failed it the same way, where `python` is the Store's stand-in that runs "
    "nothing; the other session had seen it too. The check now takes `--python` or `PYTHON`, else the first of the "
    "system's names that imports both (`python3` and `python`, and on Windows also the launcher's `py -3`); with none "
    "it skips the scripts' runs and says so, and a Python given that cannot is a failure.",
    "The Linux package from `packaging/build_package_linux.sh`, as a user runs it: no warning, "
    "`package_check_linux.py` passed (94 checks), installed beside the earlier ones and made current; both examples "
    "ran from its `examples/` with the results of Table 303, as on Windows.",
    "Windows: `build.ps1 -Asio on -RunChecks` into the permanent build folder, no warning, every check program passed "
    "but `fra_export_check`, as above; the release package 0.1.0+5573cf3 passed its 93 checks (Section 121.4).",
]

RESULTS = (
    "Run again with both fixes, `build.sh --run-checks` on Linux and `build.ps1 -Asio on -RunChecks` on Windows "
    "pass in full, each with no warning: 11 engine diagnostics, 40 gateway check programs and 30 page checks."
)  # the reruns' outcome


def subsection():
    parts = ["### 121.5 The builds and checks on Linux and Windows", wrap(INTRO), bullets(ITEMS)]
    if RESULTS:
        parts.append(wrap(RESULTS))
    return "\n\n".join(parts)


def edit_plan(text):
    assert "### 121.5" not in text
    start = text.index("\n## 121.")
    nxt = text.find("\n## ", start + 1)
    if nxt < 0:
        return text.rstrip("\n") + "\n\n" + subsection() + "\n"
    return text[:nxt].rstrip("\n") + "\n\n" + subsection() + "\n" + text[nxt:]


def edit_interfaces(text):
    old = ("**Checks.** `frontend/checks/fra_export_check.js` (the writers, the Python script run; `--write DIR` for "
           "MATLAB),")
    assert text.count(old) == 1
    return text.replace(old, "**Checks.** `frontend/checks/fra_export_check.js` (the writers; the Python script run "
                             "with a Python that has NumPy\nand SciPy, else skipped and said so, plan Section 121.5; "
                             "`--write DIR` for MATLAB),")


ROWS = [
    ("`pz_fit/notes_pzfit_builds.py`",
     "Plan Section 121.5 (the builds and checks of 5573cf3e on Linux and Windows, and their two fixes), interfaces.md "
     "Section 13.9's line on fra_export_check and these rows; each edit a function of the text.", "Historical"),
    ("`pz_fit/commit_pzfit_builds.py`",
     "The commit of the two fixes and Section 121.5 through a temporary index; the shared files as their committed "
     "versions with these edits alone.", "Historical"),
]


def edit_readme(text):
    lines = text.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `pz_fit/commit_pzfit_defaults_built.py` |")]
    assert len(at) == 1 and not any(ln.startswith("| " + ROWS[0][0]) for ln in lines)
    lines[at[0] + 1:at[0] + 1] = [f"| {a} | {b} | {c} |" for a, b, c in ROWS]
    return "\n".join(lines)


EDITS = {PLAN: edit_plan, README: edit_readme, INTERFACES: edit_interfaces}


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--preview":
        Path(sys.argv[2]).write_text(subsection() + "\n", encoding="utf-8", newline="\n")
        over = [ln for ln in subsection().split("\n") if len(ln) > WIDTH]
        print(f"Section 121.5 previewed; lines over {WIDTH}: {len(over)}")
        return
    out = {path: edited(path, fn) for path, fn in EDITS.items()}
    for path, data in out.items():
        path.write_bytes(data)
    print("Section 121.5 placed and the shared files written")


if __name__ == "__main__":
    main()
