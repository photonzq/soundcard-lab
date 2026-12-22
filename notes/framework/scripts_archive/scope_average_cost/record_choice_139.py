"""The user's choice on plan Section 139's cases recorded: case D, the readings left as they are. One sentence after the
cases in framework_plan.md and this script's row in scripts_archive/README.md, built from HEAD's text and committed
through a private index, every committed blob checked, the shared index given the new blobs for these paths alone. The
identity is the repository's own (git config).

  prepare     writes the tree on HEAD and prints it with the diff's files
  finish T    commits tree T on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
SCRIPT = "notes/framework/scripts_archive/scope_average_cost/record_choice_139.py"
ROW = ("| `scope_average_cost/record_choice_139.py` | The user's choice of case D recorded after Section 139's cases, "
       "committed through a private index from HEAD's text. Arguments: `prepare`, `finish T`. Run from the "
       "repository's root. | Historical |\n")
MSG = ("Plan Section 139.3: the user chose case D, the readings while the scope averages left as they are; nothing "
       "changes in the code\n")
STATE = pathlib.Path(".git") / "choice139_head"


def swap(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"not found once: {old[:80]!r}")
    return text.replace(old, new)


def edit_plan(text):
    return swap(text, "- **D. Leave it as it is.**\n",
                "- **D. Leave it as it is.**\n\nThe user chose D: the readings while the scope averages stay as they "
                "are.\n")


def edit_readme(text):
    if "record_choice_139.py" in text:
        raise SystemExit("the README already has the row")
    lines = text.splitlines(keepends=True)
    at = [i for i, line in enumerate(lines)
          if line.startswith("| `scope_average_cost/commit_section139.py` |")]
    if len(at) != 1:
        raise SystemExit("the README's commit_section139.py row was not found once")
    lines.insert(at[0] + 1, ROW)
    return "".join(lines)


EDITS = {PLAN: edit_plan, README: edit_readme}


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def wanted(head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    want = {path: edit(head_text(path)).encode("utf-8") for path, edit in EDITS.items()}
    want[SCRIPT] = lf(pathlib.Path(SCRIPT).read_bytes())
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def write_working(want):
    for path in EDITS:
        p = pathlib.Path(path)
        crlf = b"\r\n" in p.read_bytes()
        data = want[path]
        p.write_bytes(data.replace(b"\n", b"\r\n") if crlf else data)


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
    for path in EDITS:  # the working files must still be HEAD's, so that writing them loses nobody's edits
        if lf(pathlib.Path(path).read_bytes()) != git("cat-file", "-p", f"{head}:{path}"):
            raise SystemExit(f"{path} has edits that are not in HEAD: stop")
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    git("update-ref", "refs/heads/main", new, head)
    want = wanted(head)
    for path, data in want.items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    write_working(want)
    STATE.unlink()
    print("commit", new[:8])


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 3 and sys.argv[1] == "finish":
        finish(sys.argv[2])
    else:
        raise SystemExit(__doc__)
