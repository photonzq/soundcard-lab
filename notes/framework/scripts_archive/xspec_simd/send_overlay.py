"""Sends files of the repository's working tree to a folder on the Linux test computer, laid over an export there
(framework_plan.md, Section 182): each file read from the working tree with CR LF made LF, packed into a tar in memory
with its path from the repository's root, and unpacked remotely by `tar -x -C <folder>` through ssh. The host is given
on the command line only, never written into the repository.

Usage:  python send_overlay.py <repository root> <user@host> <remote folder> <path> [<path> ...]
"""
import io
import subprocess
import sys
import tarfile
from pathlib import Path


def main():
    root, host, folder, paths = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4:]
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for p in paths:
            data = (root / p).read_bytes().replace(b"\r\n", b"\n")
            info = tarfile.TarInfo(p)
            info.size = len(data)
            info.mode = 0o644
            tar.addfile(info, io.BytesIO(data))
            print(f"{p}: {len(data)} bytes")
    done = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", host, f"tar -x -C {folder}"],
                          input=buf.getvalue(), capture_output=True)
    if done.returncode != 0:
        raise SystemExit(f"ssh tar failed: {done.stderr.decode('utf-8', 'replace')}")
    print(f"sent {len(paths)} files into {folder}")


if __name__ == "__main__":
    main()
