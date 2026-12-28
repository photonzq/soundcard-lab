"""Adds PATH=FILE to commit_paths.py: the blob for PATH is taken from FILE instead of the working file, for a shared
file whose working copy also holds another session's uncommitted lines (the blob is then HEAD plus one's own hunks),
or for one fix of several in the same file; that path is left out of the repository's own index, so the working
file's other changes still show, and it is verified against FILE. Argument: the repository root."""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "notes" / "framework" / "scripts_archive" / "dsp_comments" / "commit_paths.py"
t = p.read_bytes().decode("utf-8")
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")
reps = [
("""against the file.
Usage: commit_paths.py ROOT MESSAGE_FILE NAME EMAIL [--insert-only PATH ...] -- PATH ...
\"\"\"""",
"""against the file. A path given as PATH=FILE takes its text from FILE instead of the working file (a shared file as
HEAD plus one's own hunks, or one fix of several in a file); it is left out of the repository's own index, so the
working file's other changes still show, and its blob is checked against FILE.
Usage: commit_paths.py ROOT MESSAGE_FILE NAME EMAIL [--insert-only PATH ...] -- PATH[=FILE] ...
\"\"\""""),
("""    insert_only = set(opts[1:]) if opts[:1] == ["--insert-only"] else set()
    paths = list(dict.fromkeys(paths + sorted(insert_only)))""",
"""    insert_only = set(opts[1:]) if opts[:1] == ["--insert-only"] else set()
    sources = {}  # path -> the file its text comes from
    for a in paths:
        rel, _, src = a.partition("=")
        sources[rel] = src or os.path.join(root, rel)
    paths = list(dict.fromkeys(list(sources) + sorted(insert_only)))
    for p in insert_only:
        sources.setdefault(p, os.path.join(root, p))"""),
("""        raw = open(os.path.join(root, p), "rb").read()""",
"""        raw = open(sources[p], "rb").read()"""),
("""    for p, blob in blobs.items():
        r = subprocess.run(""",
"""    for p, blob in blobs.items():
        if sources[p] != os.path.join(root, p):
            continue  # text from another file: the working file still differs, and its index entry stays as it was
        r = subprocess.run("""),
("""        if committed != open(os.path.join(root, p), "rb").read().replace(b"\\r\\n", b"\\n"):""",
"""        if committed != open(sources[p], "rb").read().replace(b"\\r\\n", b"\\n"):"""),
]
for a, b in reps:
    assert t.count(a) == 1, a[:60]
    t = t.replace(a, b)
p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
print("commit_paths.py: PATH=FILE added")
