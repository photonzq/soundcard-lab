"""The commit of plan Section 130.2's justification and microphone case (edit_section130_2_decision.py) on main,
through a private index as commit_calibration_fixes.py makes its commits: the plan and scripts/README.md built from
HEAD's text (other sessions edit them too), the two scripts from their working files with LF line ends; every
committed blob checked against its text, and the shared index given the new blobs for these paths alone. The identity
is the repository's own (git config).

  prepare     writes the tree on HEAD and prints it with the diff's files
  finish T    commits tree T on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
CF = "notes/framework/scripts_archive/calibration_fixes/"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
SCRIPTS = [CF + "edit_section130_2_decision.py", CF + "commit_section130_2.py"]
ANCHOR = "| `calibration_fixes/commit_calibration_fixes.py` |"
ROWS = (
    "| `calibration_fixes/edit_section130_2_decision.py` | Plan Section 130.2 after the user accepted the refusal: "
    "when the defect arises, the microphone case found while writing it (handled rightly before the fix, blocked by "
    "the refusal), Table 324 by the kind of curve, and the decision's state. Run from the repository's root. "
    "| Historical |\n"
    "| `calibration_fixes/commit_section130_2.py` | That edit's commit through a private index, the plan and this "
    "README built from HEAD's text. Run from the repository's root. | Historical |\n")
MSG = ("Plan Section 130.2: when the unity input's defect arises (a ratio import, then a curve of the unity input's "
       "own; the paths and the cases never affected), and the microphone case found while writing it: a microphone "
       "file on the unity input keeps the inputs matched and was handled rightly before the fix, so the refusal as "
       "built blocks it; Table 324 now sets the ways out by what the curve describes, the choice left to the user\n")
STATE = pathlib.Path(".git") / "section130_2_head"


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def edit_readme(text):
    if "edit_section130_2_decision.py" in text:
        raise SystemExit("the README already has these rows")
    lines = text.splitlines(keepends=True)
    at = [i for i, line in enumerate(lines) if line.startswith(ANCHOR)]
    if len(at) != 1:
        raise SystemExit("the README's commit_calibration_fixes.py row was not found once")
    lines.insert(at[0] + 1, ROWS)
    return "".join(lines)


def wanted(head):
    spec = importlib.util.spec_from_file_location("ed", HERE / "edit_section130_2_decision.py")
    ed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ed)
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    want = {p: lf(pathlib.Path(p).read_bytes()) for p in SCRIPTS}
    want[PLAN] = ed.edit_plan(head_text(PLAN)).encode("utf-8")
    want[README] = edit_readme(head_text(README)).encode("utf-8")
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def prepare():
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=150", head, tree).decode())


def finish(tree):
    head = STATE.read_text().strip()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    git("update-ref", "refs/heads/main", new, head)
    want = wanted(head)
    for path, data in want.items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    STATE.unlink()
    print("commit", new[:8], "; blobs checked:", len(want))


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 3 and sys.argv[1] == "finish":
        finish(sys.argv[2])
    else:
        raise SystemExit(__doc__)
