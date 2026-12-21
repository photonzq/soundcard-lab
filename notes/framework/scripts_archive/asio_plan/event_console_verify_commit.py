"""One-off: compare each committed blob of REV with Python's read of the working file (CRLF -> LF), flag NULs."""
import subprocess
import sys

REPO, REV, PATHS = sys.argv[1], sys.argv[2], sys.argv[3:]
bad = 0
for path in PATHS:
    blob = subprocess.run(["git", "-C", REPO, "cat-file", "blob", f"{REV}:{path}"], capture_output=True, check=True).stdout
    with open(f"{REPO}/{path}", "rb") as fh:
        work = fh.read().replace(b"\r\n", b"\n")
    same = blob == work
    nul = b"\x00" in blob
    bad += (not same) or nul
    print(f"{'ok ' if same and not nul else 'BAD'} {path}: blob {len(blob)} B, file {len(work)} B, NUL in blob: {nul}")
print(f"{len(PATHS) - bad} of {len(PATHS)} blobs equal the files as Python reads them")
