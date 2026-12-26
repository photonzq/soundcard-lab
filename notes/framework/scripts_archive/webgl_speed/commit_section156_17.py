"""Plan Section 156.17, the WebGL code made faster as Section 156.16 proposed (A to E and G, the user's choice): the
code files below as they are in the working tree, the plan with section156_17.md put after 156.16 (before Section 157),
the archive's README rows, committed through a temporary index on top of main, main moved with the old HEAD as guard.

A code file is refused if HEAD's blob differs from the one the change was made on (BASE), or if it holds NUL bytes (a
stale read of Drive). The plan and the README are edited from HEAD's blobs; afterwards each is written back to the
working tree only if the working file still equals HEAD's blob as it was before the commit, so that another session's
uncommitted edit is never overwritten (Section 156.16's lesson); otherwise it is left and reported.

    python commit_section156_17.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = "c08021c5"
# interfaces.md took the pass-through's 160.5 in 7937afa2 while the change was made; the working file was found to be
# that blob with this change's hunks only, so it is checked against 7937afa2
BASES = {"notes/framework/interfaces.md": "7937afa2"}
HERE = "notes/framework/scripts_archive/webgl_speed"
CODE = ["frontend/web/plot.js", "frontend/web/sgramgl.js", "frontend/web/wf3dgl.js", "frontend/web/app.js",
        "notes/framework/interfaces.md"]
OWN = [f"{HERE}/commit_section156_17.py", f"{HERE}/section156_17.md", f"{HERE}/compare_bench.py"]
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"

README_BLOCK = """
## The WebGL code made faster (`webgl_speed/`, plan Section 156.17)

| Script | What it does | Output |
|---|---|---|
| `webgl_speed/section156_17.md` | The text of plan Section 156.17, as `commit_section156_17.py` puts it into the plan. | Historical |
| `webgl_speed/compare_bench.py` | Reads the JSON of `sgram_gl_bench.py` and `wf_gpu_cost.py` from a run before and one after the change and prints the medians side by side, with the rounds' spread. | Historical |
| `webgl_speed/commit_section156_17.py` | The code as changed, plan Section 156.17 and these rows, committed through a temporary index; a working file is written back only if it still equals HEAD's blob. | Historical |
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def plan_edit(text):
    sec = Path(f"{HERE}/section156_17.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
    if "@" in sec:
        sys.exit("section156_17.md: a value is still to be filled in (@)")
    if "\n### 156.17 " in text:
        sys.exit("plan: a 156.17 is there already")
    anchor = "\n## 157. "
    if text.count(anchor) != 1 or text.count("\n### 156.16 ") != 1:
        sys.exit("plan: Section 157 or 156.16 not found once")
    i = text.index(anchor)
    return text[:i].rstrip("\n") + "\n\n" + sec.rstrip("\n") + "\n" + text[i:]


def readme_edit(text):
    if "`webgl_speed/" in text:
        sys.exit("README: the rows are there already")
    return text.rstrip("\n") + "\n" + README_BLOCK


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    for f in CODE:
        a = subprocess.run(["git", "rev-parse", f"{BASES.get(f, BASE)}:{f}"], capture_output=True).stdout.strip()
        b = subprocess.run(["git", "rev-parse", f"{head}:{f}"], capture_output=True).stdout.strip()
        if a != b:
            sys.exit(f"{f}: changed on main since {BASES.get(f, BASE)}; merge by hand")
    blobs = {}
    for f in CODE + OWN:
        data = Path(f).read_bytes().replace(b"\r\n", b"\n")
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        blobs[f] = data
    before = {f: git("show", f"{head}:{f}") for f in (PLAN, README)}
    blobs[PLAN] = plan_edit(before[PLAN].decode("utf-8")).encode("utf-8")
    blobs[README] = readme_edit(before[README].decode("utf-8")).encode("utf-8")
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
    git("update-ref", "-m", "commit: plan Section 156.17", "refs/heads/main", c, head)
    for f in (PLAN, README):
        p = Path(f)
        work = p.read_bytes()
        if work.replace(b"\r\n", b"\n") != before[f]:
            print(f"{f}: the working file differs from HEAD's blob before the commit (another session's edit?): left "
                  "as it is; bring it to the new HEAD by hand")
            continue
        p.write_bytes(blobs[f].replace(b"\n", b"\r\n") if b"\r\n" in work else blobs[f])
    git("reset", "-q", "--", *blobs.keys())
    print("main ->", c[:8])


if __name__ == "__main__":
    main()
