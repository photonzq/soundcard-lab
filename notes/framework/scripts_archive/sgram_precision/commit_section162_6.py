"""Plan Section 162.6, the 16-bit levels as built and their benchmark (notes only): section162_6.md put at the end of
the plan (Section 162 is the last), Figure 480's PNG, the scripts and the archive's README rows, made from HEAD's blobs
or the working files and committed through a temporary index on top of main, main moved with the old HEAD as guard.
The plan and the README are written back only if the working file still equals HEAD's blob before the commit.

    python commit_section162_6.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/sgram_precision"
OWN = [f"{HERE}/commit_section162_6.py", f"{HERE}/section162_6.md", f"{HERE}/sgram16_bench.py",
       f"{HERE}/fig_sgram16_bench.py", f"{HERE}/linux_check_run.sh"]
PNG = "notes/framework/figures/framework_sgram16_bench.png"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
ROW_AFTER = "| `sgram_precision/commit_sgram16.py` |"
ROWS = [
    "| `sgram_precision/sgram16_bench.py` | Section 156.9's benchmark (`webgl2d_prototype/sgram_gl_bench.py`, imported"
    " unchanged) on the tree given by `--root`, its messages 16-bit codes with `--coded`, the bytes a row recorded:"
    " plan Section 162.6's before and after. | JSON in `research_records/waterfall_webgl/local/` |",
    "| `sgram_precision/fig_sgram16_bench.py` | Figure 480 and the numbers of Table 384 from the four runs of"
    " `sgram16_bench.py`. | `figures/framework_sgram16_bench.png` |",
    "| `sgram_precision/linux_check_run.sh` | `build.sh --run-checks` on the Linux test computer in an export of the"
    " 16-bit commit with a scratch HOME. Argument: the work folder. | Historical |",
    "| `sgram_precision/section162_6.md` | The text of plan Section 162.6, as `commit_section162_6.py` puts it into"
    " the plan. | Historical |",
    "| `sgram_precision/commit_section162_6.py` | Section 162.6, Figure 480, the scripts and these rows, committed"
    " through a temporary index. | Historical |",
]


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def plan_edit(text):
    sec = Path(f"{HERE}/section162_6.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
    if "\n### 162.6 " in text or "\n## 163. " in text or "\n### 162.5 " not in text:
        sys.exit("plan: a 162.6 or a Section 163 is there, or 162.5 is not")
    return text.rstrip("\n") + "\n" + sec.rstrip("\n") + "\n"


def readme_edit(text):
    if "`sgram_precision/sgram16_bench.py`" in text:
        sys.exit("README: the rows are there already")
    lines = text.split("\n")
    at = [k for k, l in enumerate(lines) if l.startswith(ROW_AFTER)]
    if len(at) != 1:
        sys.exit("README: the commit_sgram16 row not found once")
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
    png = Path(PNG).read_bytes()
    if not (png.startswith(b"\x89PNG\r\n\x1a\n") and png[-12:-4] == b"\0\0\0\0IEND"):
        sys.exit(f"{PNG}: not a whole PNG (a stale read?)")
    blobs[PNG] = png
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
    git("update-ref", "-m", "commit: plan Section 162.6", "refs/heads/main", c, head)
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
