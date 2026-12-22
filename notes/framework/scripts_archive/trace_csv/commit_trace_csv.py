"""The commits of plan Section 135.3 on main, the trace CSVs' fix the user chose, through a private index:

  code   the four trace CSVs read the pages' copies while a page keeps them current or under Hold plots, and
         otherwise the engine's newest results read into the Meters log's copies, with the regression in files_check:
         edit_trace_csv.py's groups check and fix
  notes  Section 135.3 with its figure, Section 135's opening, interfaces.md's routes table,
         meters_csv_and_dsp_review.md's open items, the scripts and their README rows

Every file is built from HEAD's text by this work's edits, so another session's change to the same file is kept. A
code file built so must equal its working file (LF line ends). The scripts and the figure are taken from their
working files. Every committed blob is checked, and the shared index is given the new blobs for these paths alone. The
identity is the repository's own (git config).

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
AL = "notes/framework/scripts_archive/trace_csv/"
SCRIPTS = [AL + n for n in ("edit_trace_csv.py", "linux_trace_csv_run.sh", "fig_trace_csv_fix_flow.py",
                            "section135_3.md", "commit_trace_csv.py")]
FIGURES = ["notes/framework/figures/framework_trace_csv_fix_flow.png"]
PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"
REVIEW = "notes/framework/meters_csv_and_dsp_review.md"
README = "notes/framework/scripts_archive/README.md"
CODE_GROUPS = {"code": ("check", "fix")}
ORDER = ["code"]
MSG = {
    "code": (
        "Trace CSVs: scope, spectrum, correlation and measurements read the pages' copies while plots run and a page "
        "or the REST page keeps them current, and under Hold plots, and otherwise the engine's newest results, read at "
        "the request into the Meters log's copies, so that a program with no page open no longer gets what the last "
        "page left (plan Section 135.3, the user's case A). The regression in files_check failed before the fix "
        "(segments 4 of the old copy against 7 of the newest) and passes after. Checks: files_check (517), main_check "
        "(1055) and meters_log_check (117) on Windows; build.sh --run-checks on Linux, 0 warnings, all 82 check "
        "programs\n"),
    "notes": (
        "Plan Section 135.3: the trace CSVs' fix as built, with Figure 404, its checks and the Linux run; "
        "interfaces.md's routes table states which results the four trace CSVs give; "
        "meters_csv_and_dsp_review.md's first open item records the fix; the scripts in scripts_archive/trace_csv\n"),
}
STATE = pathlib.Path(".git") / "trace_csv_head"


def swap(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"not found once: {old[:80]!r}")
    return text.replace(old, new)


def edit_plan(text):
    if "### 135.3 " in text:
        raise SystemExit("the plan already has Section 135.3")
    text = swap(text, "the user's choice; nothing in it is built yet. Figure 403",
                "the user's choice. The user chose case A, built in Section 135.3. Figure 403")
    section = (HERE / "section135_3.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_iface(text):
    return swap(text, "(the main page's linear Level axis, plan Section 96; `spectrum_csv_value`) |",
                "(the main page's linear Level axis, plan Section 96; `spectrum_csv_value`). `scope`, `spectrum`, "
                "`correlation` and `measurements` give the results the pages show while plots run and a page or the "
                "REST page is open, the held ones under Hold plots, and with plots running and no page open the "
                "engine's newest results, read at the request (framework_plan.md, Section 135.3) |")


def edit_review(text):
    return swap(text, "| Row 7, its second half | Still so. `/api/trace/scope.csv`",
                "| Row 7, its second half | Fixed in plan Section 135.3, the user's case A: with plots running and no "
                "page open the four routes read the engine's newest results, and under Hold plots the held copies. "
                "What it was: `/api/trace/scope.csv`")


ROWS = (
    "| `trace_csv/edit_trace_csv.py` | The fix (plan Section 135.3) in two groups: the regression in `files_check.cpp` "
    "and the fix in `main_page.cpp`, `main_page.h`, `modules.h` and `files.cpp`. Arguments: the groups. Run from the "
    "repository's root. | Historical |\n"
    "| `trace_csv/linux_trace_csv_run.sh` | On the Linux test computer: `build.sh --run-checks` on the changed tree. "
    "Argument: the work folder. | Check |\n"
    "| `trace_csv/fig_trace_csv_fix_flow.py` | Figure 404, the trace CSVs as built, with `flow_style.py`. | "
    "`figures/framework_trace_csv_fix_flow.png` |\n"
    "| `trace_csv/section135_3.md` | The text of plan Section 135.3 as inserted. | Historical |\n"
    "| `trace_csv/commit_trace_csv.py` | The two commits, code and notes, through a private index from HEAD's text; "
    "the notes' edits applied to the working files with `apply notes`. Run from the repository's root. | "
    "Historical |\n")


def edit_readme(text):
    if "edit_trace_csv.py" in text:
        raise SystemExit("the README already has these rows")
    lines = text.splitlines(keepends=True)
    at = [i for i, line in enumerate(lines) if line.startswith("| `trace_csv/commit_section135.py` |")]
    if len(at) != 1:
        raise SystemExit("the README's commit_section135.py row was not found once")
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
        ed = load("edit_trace_csv")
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
