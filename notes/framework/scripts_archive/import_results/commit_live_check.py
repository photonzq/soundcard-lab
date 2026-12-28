"""The live check of the import (plan Section 169.5): live_check_169_5.md put at the end of Section 169.5 in HEAD's plan
(before Section 170), the check script, this script and their README rows after commit_linux_run.py's, committed
through a temporary index on top of main, main moved with the old HEAD as guard. The plan and the README are written
back only if the working file still equals HEAD's blob or already equals what was committed.

    python commit_live_check.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/import_results"
OWN = [f"{HERE}/import_live_check.py", f"{HERE}/live_check_169_5.md", f"{HERE}/commit_live_check.py"]
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
ANCHOR = "| `import_results/commit_linux_run.py` | That script and these rows, committed through a temporary index. \
| Historical |\n"
ROWS = """\
| `import_results/import_live_check.py` | The live check of both imports with a package's own engine, gateway and \
pages, driven in a headless Edge: speaker-to-microphone FRA runs saved and imported again, an FRD file, the minimum \
phase, the time response and the fit without an SNR, a model loudspeaker's ZMA file with its T/S parameters, the \
refusals and a sweep replacing the file. | Screenshots in a folder given |
| `import_results/live_check_169_5.md` | The paragraphs of the live check at the end of plan Section 169.5, as \
`commit_live_check.py` puts them into the plan. | Historical |
| `import_results/commit_live_check.py` | The live check's paragraphs, the check and these rows, committed through a \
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
    blobs = {}
    for f in OWN:
        data = norm(Path(f).read_bytes())
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        blobs[f] = data
    before = {f: git("show", f"{head}:{f}") for f in (PLAN, README)}
    plan = before[PLAN].decode("utf-8")
    text = blobs[f"{HERE}/live_check_169_5.md"].decode("utf-8").rstrip("\n")
    if "**The live check with the program as packaged.**" in plan or plan.count("\n## 170. ") != 1 or \
            "\n### 169.5 " not in plan:
        sys.exit("plan: the paragraphs are there already, or Section 169.5 or 170 is not where it should be")
    blobs[PLAN] = plan.replace("\n## 170. ", "\n" + text + "\n\n## 170. ", 1).encode("utf-8")
    readme = before[README].decode("utf-8")
    if "`import_results/import_live_check.py`" in readme or readme.count(ANCHOR) != 1:
        sys.exit("README: the rows are there already, or the anchor row is not there once")
    blobs[README] = readme.replace(ANCHOR, ANCHOR + ROWS).encode("utf-8")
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
    git("update-ref", "-m", "commit: the import's live check", "refs/heads/main", c, head)
    for f in (PLAN, README):
        p = Path(f)
        work = p.read_bytes()
        if norm(work) == blobs[f]:
            continue
        if norm(work) != norm(before[f]):
            print(f"{f}: the working file differs from HEAD's blob before the commit: left as it is")
            continue
        p.write_bytes(blobs[f].replace(b"\n", b"\r\n") if b"\r\n" in work else blobs[f])
    r = subprocess.run(["git", "reset", "-q", "--", *blobs.keys()], capture_output=True)
    print("index:", "refreshed" if r.returncode == 0 else r.stderr.decode(errors="replace").strip())
    print("main ->", c[:8])


if __name__ == "__main__":
    main()
