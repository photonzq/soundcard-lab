"""For each file a commit changed: is its blob free of NUL padding, and does it equal the working file as an ordinary
read gives it (line endings normalised to LF for text, as the repository stores them)?"""
import pathlib
import subprocess
import sys

commit = sys.argv[1]
names = subprocess.run(["git", "diff-tree", "--no-commit-id", "--name-only", "-r", commit],
                       capture_output=True, check=True).stdout.decode().split()
bad = 0
for n in names:
    blob = subprocess.run(["git", "cat-file", "blob", f"{commit}:{n}"], capture_output=True).stdout
    p = pathlib.Path(n)
    work = p.read_bytes() if p.exists() else None
    text = b"\x00" not in (work or b"")
    want = work.replace(b"\r\n", b"\n") if (work is not None and text) else work
    nul_tail = blob.endswith(b"\x00" * 8) and text
    same = want == blob
    if nul_tail or not same:
        bad += 1
        print(f"{'NUL-PADDED ' if nul_tail else ''}{'differs' if not same else 'same'}: {n} (blob {len(blob)}, file {len(want) if want is not None else None})")
print(f"{commit}: {len(names)} files, {bad} flagged")
