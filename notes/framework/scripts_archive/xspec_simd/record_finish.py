"""The last steps of record_section182.py --commit, for when they could not run: its commit (693d26d2) moved main, but
the shared index's update stopped halfway because another git process held the index's lock at that moment, so the
committed blobs were not read back and the working files of the plan, the index, .gitignore and vector_kernels.h were
not written. Three modes:
  <commit>     run once main was at that commit (and so run first):
               1. checks every blob of the commit: each of the four texts must be its parent's text with
                  record_section182.py's hunk, each script the working file with CR LF made LF, each PNG the working
                  file's bytes;
               2. writes the four working files as record_section182.py would (only where a file holds the parent's
                  text or the result already; another session's changes are kept, or the file is left alone and said
                  so);
               3. sets the shared index's entries as --index does.
  --commit <message file>
               commits this script and its row in the scripts' index (after record_section182.py's row) on main through
               a temporary index, as record_section182.py commits: HEAD's text of the index with the row alone, main
               moved only if it is still the HEAD read, the committed blobs read back, the index's working file written
               as above; then the shared index's entries as --index sets them.
  --index      sets the shared index's entries for every path of Section 182's commit and for this script to HEAD's
               blobs, waiting while another git process holds the index's lock (up to a minute for each path), never
               removing a lock; run again later when the lock stays.
Usage:  python record_finish.py <repository root> <commit> | --commit <message file> | --index
"""
import importlib.util
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("record_section182", HERE / "record_section182.py")
rec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rec)

ME = f"{rec.FOLDER}/record_finish.py"
ROW_BEFORE = "| `xspec_simd/record_section182.py` |"
OWN_ROW = ("| `xspec_simd/record_finish.py` | The last steps of `record_section182.py --commit` after another git "
           "process held the index's lock during it: the commit's blobs checked against the parent with the hunks and "
           "against the working files, the four working files written, and the shared index's entries set to HEAD's "
           "blobs once the lock is free (`--index`); with `--commit`, this script and its row committed the same way. "
           "Arguments: the repository's root and the commit, `--commit` and the message file, or `--index`. "
           "| Historical |")


def git_raw(root, *args, data=None, env=None):
    return subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)


def all_paths():
    return [rec.PLAN, rec.INDEX, rec.IGNORE, rec.HEADER] + rec.SCRIPTS + rec.FIGURES + [ME]


def set_index(root):
    """The shared index's entry for each path that HEAD holds set to HEAD's blob, waiting while the lock is held."""
    paths = [p for p in all_paths() if git_raw(root, "cat-file", "-e", f"HEAD:{p}").returncode == 0]
    for path in paths:
        blob = rec.git(root, "rev-parse", f"HEAD:{path}").decode().strip()
        for _ in range(60):
            done = git_raw(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
            if done.returncode == 0:
                break
            if b"index.lock" not in done.stderr:
                raise SystemExit(f"update-index {path}: {done.stderr.decode('utf-8', 'replace')}")
            time.sleep(1.0)
        else:
            raise SystemExit(f"update-index {path}: the index stayed locked for a minute; run --index again later")
    print(f"the shared index's entries for the {len(paths)} paths are HEAD's blobs")


def finish(root, commit):
    head = rec.git(root, "rev-parse", "HEAD").decode().strip()
    full = rec.git(root, "rev-parse", commit).decode().strip()
    if head != full:
        raise SystemExit(f"HEAD is {head[:8]}, not {commit}; nothing done")
    parent = full + "~1"
    bad = 0
    texts = {}
    for path in (rec.PLAN, rec.INDEX, rec.IGNORE, rec.HEADER):
        old = rec.git(root, "show", f"{parent}:{path}").decode("utf-8")
        want = rec.with_hunks(old, path, root)
        got = rec.git(root, "show", f"{full}:{path}").decode("utf-8")
        same = want is not None and got == want
        bad += not same
        texts[path] = (got, old)
        print(f"{path}: {'the parent with the hunk' if same else 'DIFFERS from the parent with the hunk'}")
    for path in rec.SCRIPTS:
        same = rec.git(root, "show", f"{full}:{path}") == (root / path).read_bytes().replace(b"\r\n", b"\n")
        bad += not same
        print(f"{path}: {'as the working file' if same else 'DIFFERS from the working file'}")
    for path in rec.FIGURES:
        same = rec.git(root, "show", f"{full}:{path}") == (root / path).read_bytes()
        bad += not same
        print(f"{path}: {'as the working file' if same else 'DIFFERS from the working file'}")
    if bad:
        raise SystemExit(f"{bad} blobs differ; the working files and the index are left as they are")
    for path, (new, old) in texts.items():
        print(f"{path} (working file): {rec.write_working(root, path, new, old)}")
    set_index(root)


def with_row(text):
    """The index's text with this script's row after record_section182.py's, or None without that single anchor."""
    lines = text.split("\n")
    at = [i for i, line in enumerate(lines) if line.startswith(ROW_BEFORE)]
    if len(at) != 1 or any(line.startswith("| `xspec_simd/record_finish.py` |") for line in lines):
        return None
    lines.insert(at[0] + 1, OWN_ROW)
    return "\n".join(lines)


def write_index_file(root, new, old):
    target = root / rec.INDEX
    raw = target.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text == new:
        return "holds the result already"
    result = new if text == old else with_row(text)
    if result is None:
        return "LEFT ALONE: it holds other changes and the anchor is not there once"
    target.write_bytes((result.replace("\n", "\r\n") if crlf else result).encode("utf-8"))
    return "written" if text == old else "written, keeping the other changes it held"


def commit_self(root, message_file):
    message = Path(message_file).read_bytes()
    if rec.git(root, "symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing committed")
    head = rec.git(root, "rev-parse", "HEAD").decode().strip()
    old = rec.git(root, "show", f"HEAD:{rec.INDEX}").decode("utf-8")
    new = with_row(old)
    if new is None:
        raise SystemExit("the index's text at HEAD has no single anchor row, or holds this row already")
    contents = {rec.INDEX: new.encode("utf-8"), ME: (root / ME).read_bytes().replace(b"\r\n", b"\n")}
    blobs = {path: rec.git(root, "hash-object", "-w", "--stdin", data=data).decode().strip()
             for path, data in contents.items()}
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        rec.git(root, "read-tree", head, env=env)
        for path, blob in blobs.items():
            rec.git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        tree = rec.git(root, "write-tree", env=env).decode().strip()
    made = rec.git(root, "commit-tree", tree, "-p", head, "-F", "-", data=message).decode().strip()
    rec.git(root, "update-ref", "refs/heads/main", made, head)
    for path, data in contents.items():
        same = rec.git(root, "show", f"{made}:{path}") == data
        print(f"{path}: {'committed as written' if same else 'DIFFERS in the commit'}")
    print(f"{rec.INDEX} (working file): {write_index_file(root, new, old)}")
    print(f"main {head[:8]} -> {made[:8]}")
    set_index(root)


def main():
    root = Path(sys.argv[1]).resolve()
    if sys.argv[2] == "--commit":
        commit_self(root, sys.argv[3])
    elif sys.argv[2] == "--index":
        set_index(root)
    else:
        finish(root, sys.argv[2])


if __name__ == "__main__":
    main()
