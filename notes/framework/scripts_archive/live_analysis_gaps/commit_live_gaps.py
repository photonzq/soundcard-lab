"""The commits of plan Section 134.4 on main, the fixes the user chose, through a private index:

  publish  the triggered spectrum published only when a trigger's segment entered the average or was left out
           (live.cpp) with its regression (triggered_average_checks.cpp): edit_live_gaps.py's groups publish_check and
           publish
  lost     the frames the live analysis loses counted into the results mapping's header, the readout's
           engine_missed_frames, the Scope panel's line, the reset, the lag and the console lines, with their checks:
           edit_live_gaps.py's group lost
  notes    Section 134.4 with its figure and table, Section 134's opening, interfaces.md (Sections 8 and 10),
           meters_csv_and_dsp_review.md's rows 25 and 27, the scripts and their README rows

Every file is built from HEAD's text by this work's edits, so another session's change to the same file is kept. A
code file built so must equal its working file (LF line ends), or equal it once the later groups' edits are applied
too. The scripts and the figures are taken from their working files. Every committed blob is checked, and the shared
index is given the new blobs for these paths alone. The identity is the repository's own (git config).

  apply notes            applies the notes' edits to the working files
  prepare GROUP          writes the tree on HEAD and prints it with the diff's files
  finish GROUP T         commits tree T on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
AL = "notes/framework/scripts_archive/live_analysis_gaps/"
SCRIPTS = [AL + n for n in ("edit_live_gaps.py", "linux_live_gaps_run.sh", "linux_package_run.sh",
                            "fig_live_gaps_fix_flow.py", "section134_4.md", "commit_live_gaps.py")]
FIGURES = ["notes/framework/figures/framework_live_gaps_fix_flow.png"]
PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"
REVIEW = "notes/framework/meters_csv_and_dsp_review.md"
README = "notes/framework/scripts_archive/README.md"
CODE_GROUPS = {"publish": ("publish_check", "publish"), "lost": ("lost",)}
ORDER = ["publish", "lost"]
MSG = {
    "publish": (
        "Triggered spectrum: published at a trigger only when the trigger's segment entered the average or was left "
        "out for a clipped sample, so that a completed or held average goes out once, as on the untriggered path, "
        "instead of again at every trigger under a new result number (plan Section 134.4, the user's case A). The "
        "regression in triggered_average_checks counted 11 repeats in 1 s after completion and 11 under Hold before "
        "the fix, 0 after; a clipped trigger is still published at once. Checks: triggered_average_checks (34) and "
        "core_checks on Windows\n"),
    "lost": (
        "Live analysis: the input frames its readers lose are written into the results mapping's header "
        "(analysis_missed_frames, byte 32, in the padding), passed on in the readout as engine_missed_frames and "
        "shown on the Scope panel's line before the gateway's own count, and started again by Reset counters for the "
        "input; the engine's console says at most once a second how many were lost, and how far the analysis lags "
        "the input when the lag passes 1 s (plan Section 134.4, the user's cases E and G). Checks: core_checks, "
        "main_check (1055) and page_logic_check on Windows; on Linux build.sh --run-checks (0 warnings, 11 engine "
        "diagnostics, 41 gateway and 30 page checks) and triggered_average_checks (34)\n"),
    "notes": (
        "Plan Section 134.4: the fixes as built, the triggered spectrum's publication on a change and the analysis's "
        "lost frames and lag reported, with their checks and the Linux run; interfaces.md gains the results header's "
        "field (Section 10) and the readout's engine_missed_frames and its reset (Section 8); "
        "meters_csv_and_dsp_review.md's rows 25 and 27 record the choice; the scripts in "
        "scripts_archive/live_analysis_gaps\n"),
}
STATE = pathlib.Path(".git") / "live_gaps_head"


def swap(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"not found once: {old[:80]!r}")
    return text.replace(old, new)


def edit_plan(text):
    if "### 134.4 " in text:
        raise SystemExit("the plan already has Section 134.4")
    text = swap(text, "sets out the cases for the user's choice; nothing in it is built yet.",
                "sets out the cases for the user's choice. The user chose cases A, E and G with a lag of 1 s;\n"
                "Section 134.4 records them as built.")
    section = (HERE / "section134_4.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_iface(text):
    text = swap(text, "| 24 | `engine_pid` | 32-bit unsigned | Process ID of the engine |\n",
                "| 24 | `engine_pid` | 32-bit unsigned | Process ID of the engine |\n"
                "| 32 | `analysis_missed_frames` | 64-bit unsigned, atomic | The input frames the engine's live "
                "analysis lost, overwritten in the stream's ring before its readers read them (the filtered and the "
                "raw reader), since the analysis started or the input's counters were last reset (code 66); written at "
                "the poll after it changes; 0 from an engine before this field (framework_plan.md, Section 134.4) |\n")
    text = swap(text, "`missed_frames` (frames the gateway's reader lost since it started), `segments`",
                "`missed_frames` (frames the gateway's reader lost since it started), `engine_missed_frames` (the "
                "input frames the engine's live analysis lost, from the results mapping's header, Section 10; 0 "
                "without a results mapping; framework_plan.md, Section 134.4), `segments`")
    return swap(text, "count of missed output frames is not reset.\n",
                "count of missed output frames is not reset. The engine's count of the input frames its live analysis "
                "lost (the\nresults header's `analysis_missed_frames`, the readout's `engine_missed_frames`) starts "
                "again at 0 with an input\ncounters reset too (framework_plan.md, Section 134.4).\n")


def edit_review(text):
    text = swap(text, "the values are right, the work is wasted | Confirmed by reading; the cases are in plan "
                "Section 134 for the user's choice |",
                "the values are right, the work is wasted | Confirmed by reading; the user chose to publish only on a "
                "change, built in plan Section 134.4 |")
    return swap(text, "frames lost by the analysis show only as breaks | Confirmed by reading; the cases are in plan "
                "Section 134 for the user's choice |",
                "frames lost by the analysis show only as breaks | Confirmed by reading; the user chose the count on "
                "the pages and console lines for a loss and a lag beyond 1 s, built in plan Section 134.4 |")


ROWS = (
    "| `live_analysis_gaps/edit_live_gaps.py` | The fixes (plan Section 134.4) in three groups: the publication's "
    "regression, its fix in `live.cpp`, and the lost frames, the lag and the console lines with their checks "
    "(`results_layout.h`, `live.h`, `live.cpp`, `engine_main.cpp`, `engine_link.h`, `engine_link.cpp`, "
    "`main_page.cpp`, `app.js`, `core_checks.cpp`, `main_check.cpp`, `page_logic_check.js`). Arguments: the groups. "
    "Run from the repository's root. | Historical |\n"
    "| `live_analysis_gaps/linux_live_gaps_run.sh` | On the Linux test computer: `build.sh --run-checks` on the "
    "changed tree. Argument: the work folder. | Check |\n"
    "| `live_analysis_gaps/linux_package_run.sh` | On the Linux test computer: the package of one commit with "
    "`packaging/build_package_linux.sh` in an export of it, checked with `packaging/package_check_linux.py`, and "
    "installed in `~/soundcardlab-release` with `current` pointed to it when both pass. Arguments: the work "
    "folder and the commit's short hash. | `~/soundcardlab-release/soundcardlab-0.1.0-HASH-linux-x86_64` on that "
    "computer |\n"
    "| `live_analysis_gaps/fig_live_gaps_fix_flow.py` | Figure 402, the fixes as built, with `flow_style.py`. | "
    "`figures/framework_live_gaps_fix_flow.png` |\n"
    "| `live_analysis_gaps/section134_4.md` | The text of plan Section 134.4 as inserted. | Historical |\n"
    "| `live_analysis_gaps/commit_live_gaps.py` | The three commits, the two fixes and the notes, through a private "
    "index from HEAD's text; the notes' edits applied to the working files with `apply notes`. Run from the "
    "repository's root. | Historical |\n")


def edit_readme(text):
    if "edit_live_gaps.py" in text:
        raise SystemExit("the README already has these rows")
    lines = text.splitlines(keepends=True)
    at = [i for i, line in enumerate(lines) if line.startswith("| `live_analysis_gaps/commit_section134.py` |")]
    if len(at) != 1:
        raise SystemExit("the README's commit_section134.py row was not found once")
    lines.insert(at[0] + 1, ROWS)
    return "".join(lines)


NOTE_EDITS = {PLAN: edit_plan, IFACE: edit_iface, REVIEW: edit_review, README: edit_readme}


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def apply_edits(text, edits):
    for old, new in edits:
        text = swap(text, old, new)
    return text


def wanted(group, head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    want = {}
    if group in CODE_GROUPS:
        ed = load("edit_live_gaps")
        later = [g for g in ORDER[ORDER.index(group) + 1:]]
        paths = {}
        for name in CODE_GROUPS[group]:
            for path, edits in ed.GROUPS[name].items():
                paths.setdefault(path, []).extend(edits)
        for path, edits in paths.items():
            built = apply_edits(head_text(path), edits)
            working = lf(pathlib.Path(path).read_bytes()).decode("utf-8")
            full = built
            for g in later:
                for name in CODE_GROUPS[g]:
                    for old, new in ed.GROUPS[name].get(path, []):
                        if full.count(old) == 1:
                            full = full.replace(old, new)
            if working not in (built, full):
                raise SystemExit(f"{path}: HEAD's text with this group's edits differs from the working file")
            want[path] = built.encode("utf-8")
        return want
    for path, edit in NOTE_EDITS.items():
        want[path] = edit(head_text(path)).encode("utf-8")
    for path in SCRIPTS:
        want[path] = lf(pathlib.Path(path).read_bytes())
    for path in FIGURES:
        want[path] = pathlib.Path(path).read_bytes()
    return want


def apply_notes():
    for path, edit in NOTE_EDITS.items():
        p = pathlib.Path(path)
        raw = p.read_bytes()
        crlf = b"\r\n" in raw
        text = edit(lf(raw).decode("utf-8"))
        p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("edited", path)


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def prepare(group):
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(group, head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=150", head, tree).decode())


def finish(group, tree):
    head = STATE.read_text().strip()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG[group].encode()).decode().strip()
    git("update-ref", "refs/heads/main", new, head)
    want = wanted(group, head)
    for path, data in want.items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    STATE.unlink()
    print("commit", new[:8], "; blobs checked:", len(want))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "apply" and sys.argv[2] == "notes":
        apply_notes()
    elif len(sys.argv) == 3 and sys.argv[1] == "prepare":
        prepare(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "finish":
        finish(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit(__doc__)
