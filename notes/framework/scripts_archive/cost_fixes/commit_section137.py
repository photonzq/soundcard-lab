"""Plan Section 137, the four costs cut, in the notes: section137.md beside this script appended to framework_plan.md;
the outcomes of claims C8, C11 and C24 in performance_review.md and of rows 15 and 22 and the open item 5 in
meters_csv_and_dsp_review.md extended with what was built; this folder's rows in scripts_archive/README.md; and the
git-ignore line of research_records/cost_fixes/local/. Run in the clone the branch cost-fixes lives in, from the
repository's root, on the branch's HEAD: it edits the working files (keeping their line ends) and commits them with the
scripts and the figures, the identity being the repository's own (git config). Argument: apply (edit only) or commit
(edit and commit).
"""
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
PLAN = "notes/framework/framework_plan.md"
PERF = "notes/framework/performance_review.md"
REVIEW = "notes/framework/meters_csv_and_dsp_review.md"
README = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
IGNORE_LINE = "notes/framework/research_records/cost_fixes/local/"
AL = "notes/framework/scripts_archive/cost_fixes/"
SCRIPTS = [AL + n for n in ("cost_bench_engine.cpp", "cost_bench_gateway.cpp", "cost_bench_run.sh",
                            "linux_cost_checks.sh", "fig_cost_fixes_flow.py", "fig_cost_times.py", "section137.md",
                            "commit_section137.py", "commit_fixes.py")]
FIGURES = ["notes/framework/figures/framework_cost_fixes_flow.png", "notes/framework/figures/framework_cost_times.png"]
ROWS = """
## Four costs of the readout, the harmonic fit and the Filters page's previews (`cost_fixes/`, plan Section 137)

| Script | Purpose | Output |
|---|---|---|
| `cost_fixes/commit_fixes.py` | The four fixes committed on the branch, one commit per fix with its own files and message. Run from the clone's root. | Historical |
| `cost_fixes/cost_bench_gateway.cpp` | The gateway's costs timed before and after (Table 337): `meas_spectrum` of 2 and 8 rows of 262 145 bins, `meas_waveform` without hints, `filter_analysis` with and without the time responses; each case's median and a hash of its results. | `research_records/cost_fixes/local/gateway_{before,after}_{1,2}.txt` (git-ignored) |
| `cost_fixes/cost_bench_engine.cpp` | The harmonic fit timed before and after (Table 337): `harmonics_measure` of 1 and 8 channels, both windows, and the meters' frame-by-frame path. | `research_records/cost_fixes/local/engine_{before,after}_{1,2}.txt` (git-ignored) |
| `cost_fixes/cost_bench_run.sh` | On the Linux test computer: the trees before and after built with `opt_triage/nuc_build.sh`, the two benchmarks compiled against each and run alternately twice, then `build.sh --run-checks` on the after tree. Argument: the base folder. | Check |
| `cost_fixes/linux_cost_checks.sh` | On the Linux test computer: `build.sh --run-checks` on the final tree, rebased on main. Argument: the base folder. | Check |
| `cost_fixes/fig_cost_fixes_flow.py` | Figure 407, the four fixes, with `flow_style.py`. | `figures/framework_cost_fixes_flow.png` |
| `cost_fixes/fig_cost_times.py` | Figure 408, the times of Table 337 from the benchmark's outputs. | `figures/framework_cost_times.png` |
| `cost_fixes/section137.md` | The text of plan Section 137 as inserted. | Historical |
| `cost_fixes/commit_section137.py` | Section 137, the review notes' outcomes, these rows and the git-ignore line applied and committed on the branch. Arguments: `apply`, `commit`. Run from the clone's root. | Historical |
"""
MSG = ("Plan Section 137: four costs cut with the same results, the readout's A-weighting gains made once per bin "
       "spacing, its waveform readings and correlation peak kept per take, the harmonic fit's Gram matrix formed from "
       "4K + 1 sums (Eq. 520) and the Filters page's FIR previews by rotations and overlap-add FFT convolution; the "
       "readings' load (Eq. 519), the times before and after on the Linux test computer (Table 337, Figures 407 and "
       "408) and the checks (Table 338). performance_review.md's C8, C11 and C24 and meters_csv_and_dsp_review.md's "
       "rows 15 and 22 and open item 5 record what was built; the scripts in scripts_archive/cost_fixes\n")


def swap(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"not found once: {old[:80]!r}")
    return text.replace(old, new)


def edit_plan(text):
    if "\n## 137. " in text:
        raise SystemExit("the plan already has a Section 137")
    section = (HERE / "section137.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    if "LINUX_" in section:
        raise SystemExit("section137.md still holds a placeholder for the Linux results")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_perf(text):
    text = swap(text, "| taken with C7 (c13906a7): the gains are computed once per spectrum |",
                "| taken with C7 (c13906a7): the gains are computed once per spectrum; since plan Section 137 once per "
                "bin spacing, shared by the rows |")
    text = swap(text, "| larger, not now; read below |\n| C12 ",
                "| larger, not now; read below; built in plan Section 137 at the user's request |\n| C12 ")
    return swap(text, "| larger, read below |\n| C25 ",
                "| larger, read below; built in plan Section 137 at the user's request, the time response by FFT "
                "convolution and the responses by rotations |\n| C25 ")


def edit_review(text):
    text = swap(text, "| Stands; the uncached waveform measurements are a cost for the user's list. |",
                "| Stands; the uncached waveform measurements are a cost for the user's list. Built in plan Section "
                "137: the readings and the correlation peak kept per take. |")
    text = swap(text, "| The note's last sentence should be corrected; C8's row should say what was taken. |",
                "| The note's last sentence should be corrected; C8's row should say what was taken. The A-weighting's "
                "gains shared, the Gram matrix from sums and the FIR previews built in plan Section 137. |")
    return swap(text, "(C11, C12) | Rows 15 and 22 | Open. |",
                "(C11, C12) | Rows 15 and 22 | Built in plan Section 137, but for a running scope's new trace without "
                "a frequency hint, which is still measured at every readout with its padded transform. |")


def edit_readme(text):
    if "(`cost_fixes/`, plan Section 137)" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


def edit_ignore(text):
    if IGNORE_LINE in text.splitlines():
        raise SystemExit(".gitignore already has the line")
    return text.rstrip("\n") + "\n" + IGNORE_LINE + "\n"


EDITS = {PLAN: edit_plan, PERF: edit_perf, REVIEW: edit_review, README: edit_readme, IGNORE: edit_ignore}


def git(*args, data=None):
    r = subprocess.run(["git", *args], input=data, capture_output=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:2])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout.decode()


def apply():
    for path, edit in EDITS.items():
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if b"\0" in raw:
            raise SystemExit(f"{path}: a NUL byte")
        crlf = b"\r\n" in raw
        text = edit(raw.decode("utf-8").replace("\r\n", "\n"))
        p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("edited", path)


def commit():
    paths = list(EDITS) + SCRIPTS + FIGURES
    git("reset", "-q")
    git("add", "--", *paths)
    staged = sorted(git("diff", "--cached", "--name-only").split())
    if staged != sorted(paths):
        raise SystemExit(f"staged {staged}")
    git("commit", "-q", "-F", "-", data=MSG.encode())
    print(git("log", "-1", "--format=%h %an %s")[:100])


if __name__ == "__main__":
    if sys.argv[1:] == ["apply"]:
        apply()
    elif sys.argv[1:] == ["commit"]:
        apply()
        commit()
    else:
        raise SystemExit(__doc__)
