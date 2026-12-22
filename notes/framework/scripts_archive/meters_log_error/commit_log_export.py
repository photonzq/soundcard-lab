"""The commits of plan Section 138 on main, the Meters log's fixes the user chose, through a private index:

  notice       a write error of the log said on the gateway's console, its time in the state, and Save CSV's fallback
               to the page's own hour said on the trend's line and in the file: edit_log_export.py's group notice
  calibration  the calibration of the log's values recorded with them and each value converted with its own in the
               CSV in physical units, the page naming only its system: edit_log_export.py's group calibration
  notes        Section 138 with its figure, Section 136's opening, interfaces.md (Sections 19.5 and 37),
               meters_csv_and_dsp_review.md's rows 4 and 5 and its open items, the scripts and their README rows

Every file is built from HEAD's text by this work's edits, so another session's change to the same file is kept. A
code file built so must equal its working file (LF line ends), or equal it once the later groups' edits are applied
too. The scripts and the figure are taken from their working files. Every committed blob is checked, and the shared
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
AL = "notes/framework/scripts_archive/meters_log_error/"
SCRIPTS = [AL + n for n in ("edit_log_export.py", "linux_log_export_run.sh", "fig_log_export_fix_flow.py",
                            "section138.md", "commit_log_export.py")]
FIGURES = ["notes/framework/figures/framework_log_export_fix_flow.png"]
PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"
REVIEW = "notes/framework/meters_csv_and_dsp_review.md"
README = "notes/framework/scripts_archive/README.md"
CODE_GROUPS = {"notice": ("notice",), "calibration": ("calibration",)}
ORDER = ["notice", "calibration"]
MSG = {
    "notice": (
        "Meters log: a write error is no longer silent (plan Section 138, the user's choice: the export stays as it "
        "was, but said). The gateway's console says it once with the folder and the reason; the state carries the "
        "time of the first value not written (meters_log.error_time); when Save CSV falls back to the page's own "
        "hour, the trend's line says the log on disk stopped at that time with a write error, and the file's header "
        "lines say what it holds (# log_error). Checks: meters_log_check, meters_page_check; build.sh "
        "--run-checks on Linux, 0 warnings, all 82 check programs\n"),
    "calibration": (
        "Meters log: each value converted with the calibration in force when it was logged (plan Section 138, the "
        "user's case E). The log records the calibration of its values (its name, each input's K and full-scale "
        "dB SPL, the input volume's warning) at the first value under it, kept with the values and trimmed with them; "
        "its CSV in physical units converts each value by the page's rules (units.js, meters.js) with that "
        "calibration and names it on the row; the page sends only its system (?system=dbv, dbu or spl) instead of a "
        "conversion per trace. Checks: meters_log_check (140), files_check (517), main_check, meters_check, "
        "meters_page_check; build.sh --run-checks on Linux, 0 warnings, all 82 check programs\n"),
    "notes": (
        "Plan Section 138: the Meters log's fixes as built, with Figure 409, the checks and the Linux run; "
        "interfaces.md states the log CSV's system parameter, the per-row calibration and the write error's notice; "
        "meters_csv_and_dsp_review.md's rows 4 and 5 and its open items record them; the scripts in "
        "scripts_archive/meters_log_error\n"),
}
STATE = pathlib.Path(".git") / "log_export_head"


def swap(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"not found once: {old[:80]!r}")
    return text.replace(old, new)


def edit_plan(text):
    if "\n## 138. " in text:
        raise SystemExit("the plan already has Section 138")
    text = swap(text, "sets out the cases for the user's choice; nothing in it is built yet.\n",
                "sets out the cases for the user's choice; Section 138 records the\nchoices and what was built.\n")
    section = (HERE / "section138.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_iface(text):
    text = swap(text, "`error` (why it is not being written, or empty) and `recording`. Nothing is written "
                      "until a page sends\n",
                "`error` (why it is not being written, or empty; with an error also `error_time`, the time of "
                "the first value not\n"
                "written, framework_plan.md, Section 138) and `recording`. Nothing is written until a page sends\n")
    return swap(text,
                "quoted when it holds a comma. With `conv`, a JSON list of `{key, unit, a, b, exp}` (the "
                "value shown is\n"
                "$10^{v/20}\\,a$ with `exp`, else $v\\,a + b$, in `unit`), and `cal`, the calibration's "
                "description, the page under\n"
                "physical units gets the converted value and unit and three more columns, `value_fs`, "
                "`unit_fs` and `calibration`. It\n"
                "answers 404 while the log holds nothing or cannot be written. The Files page lists the log "
                "as \"Trend log\" (no\n",
                "quoted when it holds a comma. With `system`, the page's system of physical units (`dbv`, "
                "`dbu` or `spl`; any other\n"
                "value, or none, gives full scale), each value is converted by the pages' rules (Section "
                "22.6) with the calibration in\n"
                "force when it was logged, which the gateway records with the values (the calibration's name, "
                "each input's factor $K$\n"
                "and full-scale level $L_\\mathrm{FS}$, the input volume's warning), and three more columns "
                "follow: `value_fs`,\n"
                "`unit_fs` and `calibration`, that calibration as the pages describe one (framework_plan.md, "
                "Section 138). It\n"
                "answers 404 while the log holds nothing or cannot be written. After a write error the "
                "gateway's console says so once,\n"
                "with the folder and the reason, and the page's Save CSV, which then writes the page's own "
                "hour, says so on the\n"
                "trend's line and in a header line `# log_error:` of its file, after the time lines (Section "
                "138). The Files page\n"
                "lists the log as \"Trend log\" (no\n")


def edit_review(text):
    text = swap(text, "The export refused after a write error is a defect, for the user's decision. |",
                "The export refused after a write error is a defect, for the user's decision. The user kept "
                "it and asked that it "
                "not be silent: built in plan Section 138. |")
    text = swap(text, "The conversion at export time is a limit to state on the page or to fix; the user's choice. |",
                "The conversion at export time is a limit to state on the page or to fix; the user's choice. "
                "The user chose to "
                "record the calibration with the log: built in plan Section 138, each value converted with "
                "its own. |")
    text = swap(text, "| Row 4 | Still so. `saveCsv`",
                "| Row 4 | Kept as it is by the user's choice, and no longer silent (plan Section 138): the "
                "gateway's console "
                "says it, and Save CSV's fallback says so on the page and in the file. What it was: `saveCsv`")
    return swap(text, "| Row 5 | Still so; it matters only when the calibration changed while the log ran. |",
                "| Row 5 | Fixed in plan Section 138: the log records the calibration of its values, and "
                "its CSV converts each "
                "with its own. |")


ROWS = (
    "| `meters_log_error/edit_log_export.py` | The fixes (plan Section 138) in two groups: the write error said "
    "(`meters_log.h`, `meters_log.cpp`, `meters.cpp`, `meters.js` and the checks) and the calibration of each value "
    "(the same files with `files.cpp`, `files_check.cpp`). Arguments: the groups. Run from the repository's root. | "
    "Historical |\n"
    "| `meters_log_error/linux_log_export_run.sh` | On the Linux test computer: `build.sh --run-checks` on the changed "
    "tree. Argument: the work folder. | Check |\n"
    "| `meters_log_error/fig_log_export_fix_flow.py` | Figure 409, the Meters log as built, with `flow_style.py`. | "
    "`figures/framework_log_export_fix_flow.png` |\n"
    "| `meters_log_error/section138.md` | The text of plan Section 138 as inserted. | Historical |\n"
    "| `meters_log_error/commit_log_export.py` | The three commits, the two fixes and the notes, through a "
    "private index "
    "from HEAD's text; the notes' edits applied to the working files with `apply notes`. Run from the repository's "
    "root. | Historical |\n")


def edit_readme(text):
    if "edit_log_export.py" in text:
        raise SystemExit("the README already has these rows")
    lines = text.splitlines(keepends=True)
    at = [i for i, line in enumerate(lines) if line.startswith("| `meters_log_error/commit_section136.py` |")]
    if len(at) != 1:
        raise SystemExit("the README's commit_section136.py row was not found once")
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
        ed = load("edit_log_export")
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
