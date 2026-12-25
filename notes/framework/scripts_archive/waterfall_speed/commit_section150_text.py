"""Plan Section 150 replaced by section150.md beside this script, committed through a private index with the message
given: the plan built from HEAD's text, this script's row added to scripts_archive/README.md once, section150.md and
this script from their working files, every committed blob checked, the shared index given the new blobs for these
paths alone, and the working plan and README written with the committed text where they held HEAD's. For edits of
Section 150's text that add no numbered item. The identity is the repository's own.

  prepare MESSAGE_FILE   writes the tree on HEAD and prints it with the diff's files
  finish MESSAGE_FILE    commits it on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
PLAN = "notes/framework/framework_plan.md"
AL = "notes/framework/scripts_archive/waterfall_speed/"
SCRIPTS = [AL + "section150.md", AL + "commit_section150_text.py"]
STATE = pathlib.Path(".git") / "section150_text_head"
README = "notes/framework/scripts_archive/README.md"
LAST_ROW = "| `waterfall_speed/commit_section142_5.py` |"
ROW = ("| `waterfall_speed/commit_section150_text.py` | Plan Section 150 replaced by `section150.md`, for edits of its "
       "text that add no numbered item, committed through a private index from HEAD's text with a message file; "
       "adds this row once. Arguments: `prepare MSG`, `finish MSG`. Run from the repository's root. | Historical |\n")


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def edit_plan(text):
    section = (HERE / "section150.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    i = text.find("\n## 150. ")
    if i < 0:
        raise SystemExit("the plan has no Section 150")
    j = text.find("\n## ", i + 1)
    rest = "" if j < 0 else "\n" + text[j:].lstrip("\n")
    return text[:i + 1] + section + rest


def edit_readme(text):
    if "waterfall_speed/commit_section150_text.py" in text:
        return text
    i = text.find(LAST_ROW)
    if i < 0:
        raise SystemExit("the README's waterfall rows are not where they were")
    j = text.index("\n", i) + 1
    return text[:j] + ROW + text[j:]


def wanted(head):
    want = {PLAN: edit_plan(git("cat-file", "-p", f"{head}:{PLAN}").decode("utf-8")).encode("utf-8"),
            README: edit_readme(git("cat-file", "-p", f"{head}:{README}").decode("utf-8")).encode("utf-8")}
    for path in SCRIPTS:
        want[path] = lf(pathlib.Path(path).read_bytes())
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
    STATE.write_text(head + "\n" + tree + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=150", head, tree).decode())


def finish(msg_file):
    head, tree = STATE.read_text().split()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    want = wanted(head)
    msg = pathlib.Path(msg_file).read_text(encoding="utf-8").rstrip("\n") + "\n"
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=msg.encode()).decode().strip()
    for path, data in want.items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
    git("update-ref", "refs/heads/main", new, head)
    for path, data in want.items():
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    for path in (PLAN, README):  # the working file takes the committed text where it held HEAD's
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if lf(raw) == git("cat-file", "-p", f"{head}:{path}"):
            p.write_bytes(want[path].replace(b"\n", b"\r\n") if b"\r\n" in raw else want[path])
        else:
            print(f"{path} differs from HEAD's text in the working tree: left as it is")
    STATE.unlink()
    print("commit", new[:8])


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 3 and sys.argv[1] == "finish":
        finish(sys.argv[2])
    else:
        raise SystemExit(__doc__)
