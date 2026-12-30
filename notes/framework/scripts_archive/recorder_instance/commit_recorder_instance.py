"""The recorder's --instance (framework_plan.md, Section 179.5): the recorder attaches to the engine of the instance
given, writes it into its status, the gateway of an instance from 2 on passes its own, and the gateway lists only the
recorders of its own instance; with interfaces.md and recording_guide.md. Committed to main through a private index:
every block of instance_edits.txt applied to HEAD's text of its file, exactly once: an OLD block replaced by its NEW,
or a region from a FROM block's text up to the next UPTO block's text replaced by its NEW. The identity is the
repository's own.

  prepare     writes the tree on HEAD and commits it without moving main, so that the commit can be exported and
              built first; prints the commit and the diff's files
  finish      moves main to that commit, only from the HEAD it was built on; gives the shared index the new blobs for
              these paths alone and writes the working files with the committed text where they held HEAD's

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
EDITS_FILE = HERE / "instance_edits.txt"
NEW_FILES = []
MODES = {"build_android.sh": "100755"}
STATE = pathlib.Path(".git") / "recorder_instance_head"
MSG = (HERE / "commit_message.txt").read_text(encoding="utf-8").replace("\r\n", "\n")


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def edits():
    """(path, kind, first, second, new) in the file's order: kind "old" with the OLD text, or kind "region" with the
    FROM and UPTO texts. A block is '==== FILE <path>', then '<<<< OLD' and its lines, or '<<<< FROM', its lines,
    '<<<< UPTO' and its lines; then '>>>> NEW', its lines, '==== END'."""
    out = []
    lines = lf(EDITS_FILE.read_bytes()).decode("utf-8").split("\n")
    i = 0
    while i < len(lines):
        if not lines[i].startswith("==== FILE "):
            if lines[i].strip():
                raise SystemExit(f"edits file, line {i + 1}: outside a block")
            i += 1
            continue
        path = lines[i][len("==== FILE "):].strip()
        j = lines.index(">>>> NEW", i + 2)
        k = lines.index("==== END", j + 1)
        new = "\n".join(lines[j + 1:k]) + "\n"
        if lines[i + 1] == "<<<< OLD":
            out.append((path, "old", "\n".join(lines[i + 2:j]) + "\n", None, new))
        elif lines[i + 1] == "<<<< FROM":
            u = lines.index("<<<< UPTO", i + 2)
            if u > j:
                raise SystemExit(f"edits file, line {i + 2}: FROM without UPTO")
            out.append((path, "region", "\n".join(lines[i + 2:u]) + "\n", "\n".join(lines[u + 1:j]) + "\n", new))
        else:
            raise SystemExit(f"edits file, line {i + 2}: neither OLD nor FROM")
        i = k + 1
    return out


def wanted(head):
    texts = {}
    for path, kind, first, second, new in edits():
        if path not in texts:
            texts[path] = lf(git("cat-file", "-p", f"{head}:{path}")).decode("utf-8")
        text = texts[path]
        n = text.count(first)
        if n != 1:
            raise SystemExit(f"{path}: an {kind} block's first text occurs {n} times in HEAD's text:\n{first}")
        start = text.index(first)
        if kind == "old":
            end = start + len(first)
        else:
            end = text.find(second, start + len(first))
            if end < 0:
                raise SystemExit(f"{path}: no UPTO text after the FROM text:\n{second}")
        texts[path] = text[:start] + new + text[end:]
    want = {path: text.encode("utf-8") for path, text in texts.items()}
    for path in NEW_FILES:
        if git("ls-tree", head, path).strip():
            raise SystemExit(f"{path} is already in HEAD")
        want[path] = lf(pathlib.Path(path).read_bytes())
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def mode(head, path):
    entry = git("ls-tree", head, path).decode().split()
    return entry[0] if entry else MODES.get(path, "100644")


def prepare():
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"{mode(head, path)},{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    for path, data in want.items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
    STATE.write_text(head + "\n" + new + "\n")
    print("commit", new, "on", head[:8], "(main not moved)")
    print(git("diff-tree", "-r", "--stat=150", head, new).decode())


def finish():
    head, new = STATE.read_text().split()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    want = wanted(head)
    for path, data in want.items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text now: prepare again")
    git("update-ref", "refs/heads/main", new, head)
    for path, data in want.items():
        git("update-index", "--add", "--cacheinfo", f"{mode(head, path)},{blob(data)},{path}")
    for path, data in want.items():  # the working file takes the committed text where it held HEAD's
        if path in NEW_FILES:
            continue
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if lf(raw) == lf(git("cat-file", "-p", f"{head}:{path}")):
            p.write_bytes(data.replace(b"\n", b"\r\n") if b"\r\n" in raw else data)
        else:
            print(f"{path} differs from HEAD's text in the working tree: left as it is")
    STATE.unlink()
    print("main at", new[:8])


if __name__ == "__main__":
    commands = {"prepare": prepare, "finish": finish}
    if len(sys.argv) == 2 and sys.argv[1] in commands:
        commands[sys.argv[1]]()
    else:
        raise SystemExit(__doc__)
