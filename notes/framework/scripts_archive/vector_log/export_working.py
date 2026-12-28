"""A tar of the repository for a build elsewhere: HEAD as git archive gives it, with the named working files laid over
it (LF line ends), the change under test before it is committed. performance_review.md, the dB conversion as built.

usage: python -I export_working.py REPO_ROOT OUT.tar PATH...
"""
import io
import subprocess
import sys
import tarfile
import time
from pathlib import Path


def main():
    root, out, paths = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
    data = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "archive", "--format=tar", "HEAD"],
                          capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as base, tarfile.open(out, "w") as tar:
        for m in base.getmembers():
            if m.name in paths:
                continue
            tar.addfile(m, base.extractfile(m) if m.isfile() else None)
        for p in paths:
            raw = (root / p).read_bytes()
            if b"\0" in raw:
                raise SystemExit(f"{p}: a NUL byte (Drive's stale copy)")
            body = raw.replace(b"\r\n", b"\n")
            info = tarfile.TarInfo(p)
            info.size, info.mtime, info.mode = len(body), int(time.time()), 0o644
            tar.addfile(info, io.BytesIO(body))
    print(f"{out}: HEAD with {len(paths)} working files")


main()
