"""The page check capture_png_text_check.js with its bitwise CRC fallback, committed through a temporary index on top of
main, main moved with the old HEAD as guard: the check as edit_capture_check.py makes it from HEAD's blob (run on a copy
in a temporary folder; the working file must equal that, or still be HEAD's blob, which is then written over), the two
scripts, and a block of README rows at the README's end.

    python commit_node18_fallback.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/node18_fallback"
OWN = [f"{HERE}/edit_capture_check.py", f"{HERE}/commit_node18_fallback.py"]
CHECK = "frontend/checks/capture_png_text_check.js"
README = "notes/framework/scripts_archive/README.md"
README_BLOCK = """
## A page check under Node.js 18 (`node18_fallback/`)

| Script | What it does | Output |
|---|---|---|
| `node18_fallback/edit_capture_check.py` | `capture_png_text_check.js` takes a bitwise CRC-32 as its reference where \
Node has no `zlib.crc32` (Ubuntu 24.04's Node 18.19.1), so that it passes in `build.sh --run-checks` there. | \
Historical |
| `node18_fallback/commit_node18_fallback.py` | That change, the scripts and these rows, committed through a \
temporary index. | Historical |
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def norm(b):
    return b.replace(b"\r\n", b"\n")


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    blobs = {f: norm(Path(f).read_bytes()) for f in OWN}
    before = {CHECK: git("show", f"{head}:{CHECK}"), README: git("show", f"{head}:{README}")}
    tmp = Path(tempfile.mkdtemp(prefix="scm-node18-"))
    try:
        (tmp / CHECK).parent.mkdir(parents=True, exist_ok=True)
        (tmp / CHECK).write_bytes(before[CHECK])
        r = subprocess.run([sys.executable, f"{HERE}/edit_capture_check.py", str(tmp)], capture_output=True)
        if r.returncode:
            sys.exit(r.stderr.decode(errors="replace") + r.stdout.decode(errors="replace"))
        made = norm((tmp / CHECK).read_bytes())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    work = norm(Path(CHECK).read_bytes())
    if work != made and work != norm(before[CHECK]):
        sys.exit(f"{CHECK}: the working file is neither HEAD's blob nor HEAD's with this edit")
    blobs[CHECK] = made
    readme = before[README].decode("utf-8")
    if "`node18_fallback/" in readme:
        sys.exit("README: the rows are there already")
    blobs[README] = (readme.rstrip("\n") + "\n" + README_BLOCK).encode("utf-8")
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        mode = (git("ls-tree", head, "--", f).decode().split() or ["100644"])[0]
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    os.remove(idx)
    print("commit", c, "on", head[:8])
    print(git("diff", "--stat", head, c).decode())
    if "--update" not in sys.argv:
        return
    git("update-ref", "-m", "commit: a page check under Node 18", "refs/heads/main", c, head)
    for f, old in before.items():
        p = Path(f)
        w = p.read_bytes()
        if norm(w) == blobs[f]:
            continue
        if norm(w) != norm(old):
            print(f"{f}: the working file differs from HEAD's blob before the commit: left as it is")
            continue
        p.write_bytes(blobs[f].replace(b"\n", b"\r\n") if b"\r\n" in w else blobs[f])
    r = subprocess.run(["git", "reset", "-q", "--", *blobs.keys()], capture_output=True)
    print("index:", "refreshed" if r.returncode == 0 else r.stderr.decode(errors="replace").strip())
    print("main ->", c[:8])


if __name__ == "__main__":
    main()
