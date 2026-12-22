"""The commits of plan Section 131 on main, through a private index, so that the shared index and the other sessions'
changes in the working tree stay as they are:

  code   the log's own copies and readout (main_page.cpp, gw_core.cpp, modules.h) and check_log_readout (main_check.cpp)
  notes  plan Section 131 with Figure 395, the notes brought up to date, the scripts, the README rows and .gitignore

Every text file is built from HEAD's text by this work's edit scripts (edit_log_readout.py, edit_main_check.py,
insert_section131.py), so another session's change to the same file is kept; each code file built so must equal its
working file (LF line ends), which shows that the working file holds this work's edits and nothing else. The scripts
and the figure are taken from their working files. Every committed blob is checked against its text, and the shared
index is given the new blobs for these paths alone. The identity is the repository's own (git config).

  prepare code|notes     writes the tree on HEAD and prints it with the diff's files
  finish code|notes T    commits tree T on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
LF_DIR = "notes/framework/scripts_archive/meters_log_fresh/"
SCRIPTS = [LF_DIR + n for n in ("edit_log_readout.py", "edit_main_check.py", "fig_log_readout_flow.py",
                                "section131.md", "insert_section131.py", "commit_log_fresh.py")]
FIGURE = "notes/framework/figures/framework_log_readout_flow.png"
MSG = {
    "code": (
        "Meters log: its spectrum and waveform readings come from the engine's newest results with no page open and "
        "under Hold plots, which the log ignores by the user's choice (plan Section 131). The gateway took the scope and "
        "spectrum only for an open page while plots ran, so the log wrote the results a page had last taken under new "
        "times, and nothing after a reconnect. main_log_readout reads the newest results into the log's own copies; "
        "main_readout_due gives the log the pages' readout when their copies were taken in the pass and its own "
        "otherwise; each readout keeps its own measurements; a settings change and a new engine clear the log's copies "
        "too. Check: main_check's check_log_readout through main_readout_due and the real log in a data folder of its "
        "own\n"),
    "notes": (
        "Plan Section 131: the Meters log's readings from the engine's newest results (when they went stale, the user's "
        "choice to ignore Hold plots, the log's own copies as built with Eq. 508 and Figure 395, Tables 328 and 329, the "
        "checks and the Linux run); plan Section 56.4, interfaces.md Section 19.5, performance_review.md and "
        "meters_csv_and_dsp_review.md's triage rows 7, 9 and 12 brought up to date; the scripts in "
        "scripts_archive/meters_log_fresh\n"),
}
STATE = pathlib.Path(".git") / "log_fresh_head"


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
        if text.count(old) != 1:
            raise SystemExit(f"not found once: {old[:80]!r}")
        text = text.replace(old, new)
    return text


def wanted(group, head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    want = {}
    if group == "code":
        edits = dict(load("edit_log_readout").EDITS)
        mc = load("edit_main_check")
        edits[mc.CHECK] = mc.EDITS
        for path, ed in edits.items():
            built = apply_edits(head_text(path), ed).encode("utf-8")
            if built != lf(pathlib.Path(path).read_bytes()):
                raise SystemExit(f"{path}: HEAD's text with this work's edits differs from the working file")
            want[path] = built
        return want
    ins = load("insert_section131")
    for path, edit in ins.EDITS.items():
        want[path] = edit(head_text(path)).encode("utf-8")
    for path in SCRIPTS:
        want[path] = lf(pathlib.Path(path).read_bytes())
    want[FIGURE] = pathlib.Path(FIGURE).read_bytes()
    return want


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
    if len(sys.argv) == 3 and sys.argv[1] == "prepare":
        prepare(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "finish":
        finish(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit(__doc__)
