"""The notes commit of plan Section 162.6 made again before its push, with linux_check_run.sh taking the libraries'
folder from the real HOME instead of naming the Linux test computer's home folder: the same parent, message and tree
but for that file (and this script, added), main moved from the old commit to the new one, guarded by the old one being
main and not on origin. The old commit was never pushed anywhere.

    python replace_unpushed_162_6.py OLD_HASH     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/sgram_precision"
FILES = [f"{HERE}/linux_check_run.sh", f"{HERE}/replace_unpushed_162_6.py"]
README = "notes/framework/scripts_archive/README.md"
ROW_AFTER = "| `sgram_precision/commit_section162_6.py` |"
ROW = ("| `sgram_precision/replace_unpushed_162_6.py` | The 162.6 notes commit made again before its push, its"
       " `linux_check_run.sh` taking the libraries' folder from HOME; main moved from the unpushed commit to the new"
       " one. | Historical |")


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    old = git("rev-parse", sys.argv[1]).decode().strip()
    if git("rev-parse", "HEAD").decode().strip() != old:
        sys.exit("main is not the old commit: someone committed on it; stop")
    on_origin = subprocess.run(["git", "merge-base", "--is-ancestor", old, "origin/main"], capture_output=True)
    if on_origin.returncode == 0:
        sys.exit("the old commit is on origin already: it cannot be replaced")
    parent = git("rev-parse", f"{old}^").decode().strip()
    msg = git("log", "-1", "--format=%B", old)
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", old, env=env)
    for f in FILES:
        data = Path(f).read_bytes().replace(b"\r\n", b"\n")
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        mode = (git("ls-tree", old, "--", f).decode().split() or ["100644"])[0]
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{f}", env=env)
    readme = git("show", f"{old}:{README}").decode("utf-8")
    lines = readme.split("\n")
    at = [k for k, l in enumerate(lines) if l.startswith(ROW_AFTER)]
    if len(at) != 1 or "`sgram_precision/replace_unpushed_162_6.py`" in readme:
        sys.exit("README: the commit_section162_6 row not found once, or this row is there")
    lines.insert(at[0] + 1, ROW)
    new_readme = "\n".join(lines).encode("utf-8")
    sha = git("hash-object", "-w", "--stdin", f"--path={README}", inp=new_readme).decode().strip()
    git("update-index", "--add", "--cacheinfo", f"100644,{sha},{README}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    new = git("commit-tree", tree, "-p", parent, "-F", "-", inp=msg).decode().strip()
    os.remove(idx)
    print(git("diff", "--stat", old, new).decode())
    git("update-ref", "-m", "replace the unpushed 162.6 commit", "refs/heads/main", new, old)
    p = Path(README)
    work = p.read_bytes()
    if work.replace(b"\r\n", b"\n") == git("show", f"{old}:{README}"):
        p.write_bytes(new_readme.replace(b"\n", b"\r\n") if b"\r\n" in work else new_readme)
    else:
        print(f"{README}: the working file differs from the old commit's blob: left as it is")
    r = subprocess.run(["git", "reset", "-q", "--", *FILES, README], capture_output=True)
    print("index:", "refreshed" if r.returncode == 0 else r.stderr.decode(errors="replace").strip())
    print("main ->", new[:8], "(was", old[:8] + ")")


if __name__ == "__main__":
    main()
