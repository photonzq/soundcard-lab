"""Plan Section 169, how much work an import of FRD, CSV and ZMA files would be (notes only): section169.md put at the
end of the plan after Section 168, Figure 493's PNG, the scripts and the archive's README rows, made from HEAD's blobs
or the working files and committed through a temporary index on top of main, main moved with the old HEAD as guard.
The plan and the README are written back only if the working file still equals HEAD's blob before the commit.

    python commit_section169.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/import_results"
OWN = [f"{HERE}/commit_section169.py", f"{HERE}/section169.md", f"{HERE}/fig_import_flow.py"]
PNG = "notes/framework/figures/framework_import_flow.png"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"

README_BLOCK = """
## Importing FRD, CSV and ZMA files (`import_results/`, plan Section 169)

| Script | What it does | Output |
|---|---|---|
| `import_results/fig_import_flow.py` | Figure 493: where an imported FRD, CSV or ZMA file would go, a flow diagram with \
`flow_style.py` whose layout check passes. | `figures/framework_import_flow.png` |
| `import_results/section169.md` | The text of plan Section 169, as `commit_section169.py` puts it into the plan. \
| Historical |
| `import_results/commit_section169.py` | Section 169, the figure, the scripts and these rows, committed through a \
temporary index. | Historical |
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def plan_edit(text):
    sec = Path(f"{HERE}/section169.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
    if "\n## 169. " in text or "\n## 168. " not in text:
        sys.exit("plan: a Section 169 is there already, or Section 168 is not")
    return text.rstrip("\n") + "\n\n" + sec.rstrip("\n") + "\n"


def readme_edit(text):
    if "`import_results/" in text:
        sys.exit("README: the rows are there already")
    return text.rstrip("\n") + "\n" + README_BLOCK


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
    git("update-ref", "-m", "commit: plan Section 169", "refs/heads/main", c, head)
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
