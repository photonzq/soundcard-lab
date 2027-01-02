"""Sends the best interface's tree to the Linux test computer for its checks (framework_plan.md, Section 185.14): HEAD
with the feature's changed and added files as the working tree holds them (line endings made LF; the lists of
commit_best_interface.py), every top-level entry but notes/, exported by git archive with core.eol=lf and unpacked in
<remote dir>/src there (created; an older src there is replaced). The computer's address is given on the command line
and stored nowhere.

Usage, from anywhere:
    python linux_export.py <repository root> <user@host> <remote dir, absolute>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commit_best_interface import ADDED, CHANGED  # noqa: E402


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def main():
    root, host, remote = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3].rstrip("/")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git(root, "read-tree", head, env=env)
        for path in CHANGED + ADDED:
            data = (root / path).read_bytes().replace(b"\r\n", b"\n")
            blob = git(root, "hash-object", "-w", "--stdin", data=data).decode().strip()
            line = git(root, "ls-tree", head, "--", path).decode().strip()
            mode = line.split()[0] if line else "100644"
            git(root, "update-index", "--add", "--cacheinfo", f"{mode},{blob},{path}", env=env)
        tree = git(root, "write-tree", env=env).decode().strip()
    entries = [e for e in git(root, "ls-tree", "--name-only", tree).decode().split("\n") if e and e != "notes"]
    tar = subprocess.run(["git", "-C", str(root), "-c", "core.autocrlf=false", "-c", "core.eol=lf", "archive",
                          "--format=tar", tree, *entries], capture_output=True)
    if tar.returncode != 0:
        raise SystemExit(f"git archive failed: {tar.stderr.decode('utf-8', 'replace')}")
    cmd = f"rm -rf '{remote}/src' && mkdir -p '{remote}/src' && tar -x -C '{remote}/src'"
    sent = subprocess.run(["ssh", "-o", "BatchMode=yes", host, cmd], input=tar.stdout, capture_output=True)
    if sent.returncode != 0:
        raise SystemExit(f"ssh failed: {sent.stderr.decode('utf-8', 'replace')}")
    print(f"tree {tree[:8]} (HEAD {head[:8]} with {len(CHANGED) + len(ADDED)} files of the working tree), "
          f"{len(tar.stdout) // 1024} KiB, unpacked in {remote}/src")


if __name__ == "__main__":
    main()
