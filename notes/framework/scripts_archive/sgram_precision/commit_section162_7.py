"""Plan Section 162.7, the 2D drawing's table of every code's colour as built and its benchmark (notes only):
section162_7.md put at the end of the plan (Section 162 is the last), table_bench_summary.py as updated, this script
and the archive's README rows, made from HEAD's blobs or the working files and committed through a temporary index on
top of main, main moved with the old HEAD as guard.
The plan and the README are written back only if the working file still equals HEAD's blob before the commit.

    python commit_section162_7.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/sgram_precision"
OWN = [f"{HERE}/commit_section162_7.py", f"{HERE}/section162_7.md", f"{HERE}/table_bench_summary.py"]
PNG = None
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
ROW_AFTER = "| `sgram_precision/commit_colour_table.py` |"
ROWS = [
    "| `sgram_precision/section162_7.md` | The text of plan Section 162.7, as `commit_section162_7.py` puts it into"
    " the plan. | Historical |",
    "| `sgram_precision/commit_section162_7.py` | Section 162.7, the summary script as updated and these rows,"
    " committed through a temporary index. | Historical |",
]


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def plan_edit(text):
    sec = Path(f"{HERE}/section162_7.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
    if "\n### 162.7 " in text or "\n## 163. " in text or "\n### 162.6 " not in text:
        sys.exit("plan: a 162.7 or a Section 163 is there, or 162.6 is not")
    return text.rstrip("\n") + "\n" + sec.rstrip("\n") + "\n"


def readme_edit(text):
    if "`sgram_precision/section162_7.md`" in text:
        sys.exit("README: the rows are there already")
    lines = text.split("\n")
    at = [k for k, l in enumerate(lines) if l.startswith(ROW_AFTER)]
    if len(at) != 1:
        sys.exit("README: the commit_colour_table row not found once")
    lines[at[0] + 1:at[0] + 1] = ROWS
    return "\n".join(lines)


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    blobs = {}
    for f in OWN:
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
        args = ["hash-object", "-w", "--stdin"] + ([] if f == PNG else [f"--path={f}"])
        sha = git(*args, inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    os.remove(idx)
    print("commit", c, "on", head[:8])
    print(git("diff", "--stat", head, c).decode())
    if "--update" not in sys.argv:
        return
    git("update-ref", "-m", "commit: plan Section 162.7", "refs/heads/main", c, head)
    for f in (PLAN, README):
        p = Path(f)
        work = p.read_bytes()
        norm = work.replace(b"\r\n", b"\n")
        if norm == blobs[f]:
            continue
        if norm != before[f]:
            print(f"{f}: the working file differs from HEAD's blob before the commit: left as it is")
            continue
        p.write_bytes(blobs[f].replace(b"\n", b"\r\n") if b"\r\n" in work else blobs[f])
    r = subprocess.run(["git", "reset", "-q", "--", *blobs.keys()], capture_output=True)
    print("index:", "refreshed" if r.returncode == 0 else r.stderr.decode(errors="replace").strip())
    print("main ->", c[:8])


if __name__ == "__main__":
    main()
