"""Commits the named files on main from their text as Python reads it, not as git reads it: on this Drive checkout git
can read a stale copy of a file. Each file is taken with LF line ends (as `* text=auto` stores it; a file whose path
matches `*.cmd` or `*.bat` would need CRLF and is refused), written as a blob and set in a private index read from
HEAD; the commit is made from that index with HEAD as its parent, and main moves to it only if main is still at that
HEAD. A file given after --insert-only (a file other sessions also write, such as the scripts index) is refused
unless its change from HEAD is insertions alone. A file holding a NUL byte is refused (a stale read). Then the same
blobs are set in the repository's own index, so that these paths show as unchanged; if another git process holds the
index's lock, that step is skipped with a warning (the commit is made either way), and each committed blob is checked
against the file. A path given as PATH=FILE takes its text from FILE instead of the working file (a shared file as
HEAD plus one's own hunks, or one fix of several in a file); it is left out of the repository's own index, so the
working file's other changes still show, and its blob is checked against FILE.
Usage: commit_paths.py ROOT MESSAGE_FILE NAME EMAIL [--insert-only PATH ...] -- PATH[=FILE] ...
"""
import difflib
import os
import subprocess
import sys


def git(root, *args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=root, input=data, capture_output=True, env=env)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    root, message_file, name, email = sys.argv[1:5]
    rest = sys.argv[5:]
    if "--" not in rest:
        sys.exit("usage: commit_paths.py ROOT MESSAGE_FILE NAME EMAIL [--insert-only PATH ...] -- PATH ...")
    cut = rest.index("--")
    opts, paths = rest[:cut], rest[cut + 1:]
    insert_only = set(opts[1:]) if opts[:1] == ["--insert-only"] else set()
    sources = {}  # path -> the file its text comes from
    for a in paths:
        rel, _, src = a.partition("=")
        sources[rel] = src or os.path.join(root, rel)
    paths = list(dict.fromkeys(list(sources) + sorted(insert_only)))
    for p in insert_only:
        sources.setdefault(p, os.path.join(root, p))
    head = git(root, "rev-parse", "HEAD").decode().strip()
    index = os.path.join(root, ".git", "commit_paths_index")
    env = dict(os.environ, GIT_INDEX_FILE=index)
    git(root, "read-tree", head, env=env)
    blobs = {}
    for p in paths:
        if p.lower().endswith((".cmd", ".bat")):
            sys.exit(f"refused: {p} needs CRLF in the repository; commit it another way")
        raw = open(sources[p], "rb").read()
        if b"\0" in raw:
            sys.exit(f"refused: {p} holds a NUL byte (a stale read?)")
        text = raw.replace(b"\r\n", b"\n")
        if p in insert_only:
            old = git(root, "show", f"{head}:{p}").replace(b"\r\n", b"\n").decode().split("\n")
            for tag, i1, *_ in difflib.SequenceMatcher(None, old, text.decode().split("\n"),
                                                         autojunk=False).get_opcodes():
                if tag not in ("equal", "insert"):
                    sys.exit(f"refused: {p} differs from HEAD by more than insertions ({tag} at line {i1 + 1})")
        blobs[p] = git(root, "hash-object", "-w", "--no-filters", "--stdin", data=text).decode().strip()
        git(root, "update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
    tree = git(root, "write-tree", env=env).decode().strip()
    cenv = dict(os.environ, GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_NAME=name,
                GIT_COMMITTER_EMAIL=email)
    commit = git(root, "commit-tree", tree, "-p", head, "-F", message_file, env=cenv).decode().strip()
    git(root, "update-ref", "-m", "commit (commit_paths.py)", "refs/heads/main", commit, head)
    os.remove(index)
    # the repository's own index: another git process (the app's status, another session) may hold its lock, and then
    # these paths only show as changed until the index is updated again; the commit itself is done, so this is a warning
    for p, blob in blobs.items():
        if sources[p] != os.path.join(root, p):
            continue  # text from another file: the working file still differs, and its index entry stays as it was
        r = subprocess.run(["git", "--no-optional-locks", "update-index", "--add", "--cacheinfo",
                            f"100644,{blob},{p}"], cwd=root, capture_output=True)
        if r.returncode != 0:
            print(f"warning: the repository's index was not updated ({r.stderr.decode(errors='replace').strip()[:120]})")
            break
    # verify: each committed blob equals the file as Python reads it
    for p in paths:
        committed = git(root, "show", f"{commit}:{p}")
        if committed != open(sources[p], "rb").read().replace(b"\r\n", b"\n"):
            sys.exit(f"VERIFY FAILED: {p} in {commit} differs from the file")
    print(commit)


if __name__ == "__main__":
    main()
