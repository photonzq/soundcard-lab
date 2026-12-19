"""Stages one of my edits to a file that holds other sessions' uncommitted edits too: the index gets the committed file
(HEAD) with my edit alone applied, through git hash-object and update-index, and the working file is left as it is.
The edit is given as two files holding the old and the new text (CRLF taken as LF). Arguments: the repository root,
the file's path in the repository, the old text's file, the new text's file. With an empty old text the new text is
inserted before the line given as a fifth argument (an anchor that must occur once in HEAD's file).
"""
import subprocess
import sys
from pathlib import Path

root, rel, old_f, new_f = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4])
anchor = sys.argv[5] if len(sys.argv) > 5 else None
git = lambda *a, **k: subprocess.run(["git", "-C", str(root), *a], capture_output=True, **k)
head = git("show", "HEAD:" + rel).stdout.decode("utf-8")
if "\x00" in head:
    sys.exit("HEAD's copy holds NULs")
crlf = "\r\n" in head
h = head.replace("\r\n", "\n")
old = old_f.read_text(encoding="utf-8").replace("\r\n", "\n")
new = new_f.read_text(encoding="utf-8").replace("\r\n", "\n")
if old:
    if h.count(old) != 1:
        sys.exit("the old text is not once in HEAD's copy")
    h = h.replace(old, new)
else:
    if anchor is None or h.count(anchor) != 1:
        sys.exit("the anchor is not once in HEAD's copy")
    i = h.index(anchor)
    h = h[:i] + new + h[i:]
blob = h.replace("\n", "\r\n") if crlf else h
tmp = root / ".git" / "stage_own_hunk.tmp"
tmp.write_bytes(blob.encode("utf-8"))
sha = git("hash-object", "-w", str(tmp), text=True).stdout.strip()
tmp.unlink()
mode = git("ls-files", "-s", rel, text=True).stdout.split()[0]
r = git("update-index", "--cacheinfo", f"{mode},{sha},{rel}", text=True)
if r.returncode:
    sys.exit(r.stderr)
print("staged", rel, sha[:10])
