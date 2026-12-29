"""The rest of commit_app_icons.py --update after its first run stopped (its write-back passed edit_app_icons.py only
the changed files, which needs all seven): main had moved to the commit already. For the commit given and its parent,
each shared working file is written as the commit's blob where it was the parent's, or as the working file with
edit_app_icons.py's edits where it held other edits (Section 38.12's in the CMake files); then the index entries of the
commit's paths are reset and every committed blob is compared with the file as Python reads it.

    python finish_app_icons.py COMMIT        (from the repository's root)
"""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commit_app_icons as c  # noqa: E402

commit = c.git("rev-parse", sys.argv[1]).decode().strip()
parent = c.git("rev-parse", f"{commit}^").decode().strip()
if c.git("rev-parse", "HEAD").decode().strip() != commit:
    sys.exit("HEAD is not the commit given")
paths = c.git("diff", "--name-only", parent, commit).decode().split()
shared = c.SCRIPTED + [c.PLAN, c.README]
work = {f: Path(f).read_bytes() for f in shared}
new_blob = {f: c.git("cat-file", "blob", f"{commit}:{f}") for f in shared}
old_blob = {f: c.git("cat-file", "blob", f"{parent}:{f}") for f in shared}
redo = c.scripted({f: work[f] for f in c.SCRIPTED})
for f in shared:
    p, w = Path(f), work[f]
    if c.norm(w) == c.norm(new_blob[f]):
        print(f"{f}: as committed already")
        continue
    if c.norm(w) == c.norm(old_blob[f]):
        new, how = c.norm(new_blob[f]), "the commit's blob"
    elif f in redo:
        new, how = redo[f], "the working file with this work's edits added"
    else:
        print(f"{f}: holds other edits and is no scripted file: left as it is")
        continue
    tmp = p.with_name(p.name + ".tmp-app-icons")
    tmp.write_bytes(new.replace(b"\n", b"\r\n") if b"\r\n" in w else new)
    os.replace(tmp, p)
    print(f"{f}: {how}")
lock = Path(".git/index.lock")
if lock.exists() and lock.stat().st_size == 0:
    print("an empty .git/index.lock was there before the reset: removed")
    lock.unlink()
r = subprocess.run(["git", "reset", "-q", "--", *paths], capture_output=True)
print("index:", "reset for the paths" if r.returncode == 0 else r.stderr.decode(errors="replace").strip())
bad = []
for f in paths:
    committed = c.git("cat-file", "blob", f"{commit}:{f}")
    disk = Path(f).read_bytes()
    if f in c.OWN and (disk if f.endswith(c.BINARY) else c.norm(disk)) != committed:
        bad.append(f"{f}: the working file differs from the committed blob")
    if not f.endswith(c.BINARY) and committed.endswith(b"\0"):
        bad.append(f"{f}: the committed text blob ends in NUL bytes")
print("blobs:", "all as meant" if not bad else "\n  " + "\n  ".join(bad))
