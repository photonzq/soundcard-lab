"""Stages one fix of the triage as a commit of its own: the committed copies (HEAD) of the files the fix changes are
written to a temporary folder, the fix's script is run on that folder, and the results go into the index through git
hash-object and update-index, so the working files (which may hold later fixes too) are left as they are. Then it
reports, per file, whether the staged copy already equals the working file (line ends aside), which tells whether a
later fix still has to follow. Arguments: the repository root, the fix script, '--', the files' paths in the repository.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(sys.argv[1]).resolve()
cut = sys.argv.index("--")
script = Path(sys.argv[2]).resolve()
paths = sys.argv[cut + 1:]


def git(*a, **k):
    return subprocess.run(["git", "--no-optional-locks", "-C", str(root), *a], capture_output=True, **k)


with tempfile.TemporaryDirectory() as td:
    t = Path(td)
    for rel in paths:
        data = git("show", "HEAD:" + rel).stdout
        if b"\x00" in data:
            sys.exit(f"{rel}: HEAD's copy holds NULs")
        (t / rel).parent.mkdir(parents=True, exist_ok=True)
        (t / rel).write_bytes(data)
    r = subprocess.run([sys.executable, str(script), str(t)], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{script.name} failed on HEAD's copies: {r.stdout}{r.stderr}")
    for rel in paths:
        staged = (t / rel).read_bytes()
        sha = git("hash-object", "-w", str(t / rel), text=True).stdout.strip()
        mode = git("ls-files", "-s", rel, text=True).stdout.split()[0]
        u = git("update-index", "--cacheinfo", f"{mode},{sha},{rel}", text=True)
        if u.returncode:
            sys.exit(u.stderr)
        work = (root / rel).read_bytes()
        same = staged.replace(b"\r\n", b"\n") == work.replace(b"\r\n", b"\n")
        print(f"staged {rel} {sha[:10]}; {'equals the working file' if same else 'the working file holds more'}")
