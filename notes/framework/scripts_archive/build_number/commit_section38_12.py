"""Plan Section 38.12, one build number for the three builds and the pages (the cases, notes only): section38_12.md put
at the end of Section 38, before Section 39, in HEAD's plan, with the scripts and a block of README rows, committed
through a temporary index on top of main, main moved with the old HEAD as guard. The plan and the README are written
back only if the working file still equals HEAD's blob before the commit.

    python commit_section38_12.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/build_number"
OWN = [f"{HERE}/section38_12.md", f"{HERE}/commit_section38_12.py"]
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
README_BLOCK = """
## One build number for the packages and the pages (`build_number/`, plan Section 38.12)

| Script | What it does | Output |
|---|---|---|
| `build_number/section38_12.md` | The text of plan Section 38.12, as `commit_section38_12.py` puts it into the plan. \
| Historical |
| `build_number/commit_section38_12.py` | Section 38.12, the scripts and these rows, committed through a temporary \
index. | Historical |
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
    before = {PLAN: git("show", f"{head}:{PLAN}"), README: git("show", f"{head}:{README}")}
    plan = before[PLAN].decode("utf-8")
    anchor = "\n## 39. "
    if "\n### 38.12 " in plan or plan.count(anchor) != 1 or "\n### 38.11 " not in plan:
        sys.exit("plan: a 38.12 is there already, or Section 38.11 or 39 is not where it should be")
    sec = blobs[f"{HERE}/section38_12.md"].decode("utf-8").rstrip("\n")
    blobs[PLAN] = plan.replace(anchor, "\n" + sec + "\n" + anchor, 1).encode("utf-8")
    readme = before[README].decode("utf-8")
    if "`build_number/" in readme:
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
    git("update-ref", "-m", "commit: plan 38.12", "refs/heads/main", c, head)
    for f, old in before.items():
        p = Path(f)
        work = p.read_bytes()
        if norm(work) == blobs[f]:
            continue
        if norm(work) != norm(old):
            print(f"{f}: the working file differs from HEAD's blob before the commit: left as it is")
            continue
        p.write_bytes(blobs[f].replace(b"\n", b"\r\n") if b"\r\n" in work else blobs[f])
    r = subprocess.run(["git", "reset", "-q", "--", *blobs.keys()], capture_output=True)
    print("index:", "refreshed" if r.returncode == 0 else r.stderr.decode(errors="replace").strip())
    print("main ->", c[:8])


if __name__ == "__main__":
    main()
