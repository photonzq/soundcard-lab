"""One-off: every file of REV's tree under the given folders against Python's read of the working file (CRLF -> LF
for text), to know whether a build from the working tree compiles exactly REV. Prints the files that differ or are
missing, and the working files under those folders that REV does not track (untracked sources, if any)."""
import os
import subprocess
import sys

repo, rev, folders = sys.argv[1], sys.argv[2], sys.argv[3:]
out = subprocess.run(["git", "-C", repo, "ls-tree", "-r", "-z", rev, "--", *folders], capture_output=True,
                     check=True).stdout
paths = {}
for rec in out.split(b"\x00"):
    if rec:
        meta, path = rec.split(b"\t", 1)
        paths[path.decode("utf-8")] = meta.decode().split()[2]
blobs = subprocess.run(["git", "-C", repo, "cat-file", "--batch"], input="".join(f"{s}\n" for s in paths.values()).encode(),
                       capture_output=True, check=True).stdout
pos, differ, same = 0, [], 0
for path, sha in paths.items():
    header_end = blobs.index(b"\n", pos)
    size = int(blobs[pos:header_end].split()[2])
    blob = blobs[header_end + 1:header_end + 1 + size]
    pos = header_end + 1 + size + 1
    try:
        work = open(os.path.join(repo, path), "rb").read()
    except OSError as e:
        differ.append(f"{path}: {e.__class__.__name__}")
        continue
    if blob == work or blob == work.replace(b"\r\n", b"\n"):
        same += 1
    else:
        differ.append(f"{path}: blob {len(blob)} B, file {len(work)} B")
print(f"{same} of {len(paths)} files under {folders} equal {rev[:8]}'s blobs")
for d in differ:
    print("  DIFFERS", d)
tracked = set(paths)
for folder in folders:
    for dirpath, dirnames, filenames in os.walk(os.path.join(repo, folder)):
        dirnames[:] = [d for d in dirnames if d not in ("build", "out", ".vs", "__pycache__", "node_modules")]
        for f in filenames:
            rel = os.path.relpath(os.path.join(dirpath, f), repo).replace("\\", "/")
            if rel not in tracked and rel.endswith((".c", ".cpp", ".h", ".hpp", ".txt", ".cmake", ".ps1", ".sh")):
                print("  UNTRACKED", rel)
