"""The Linux test computer's run script of the import (linux_import_run.sh) and this script, archived with their
README rows after commit_import_pages.py's, committed through a temporary index on top of main, main moved with the
old HEAD as guard; the README is written back only if the working file still equals HEAD's blob or already equals
what was committed.

    python commit_linux_run.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/import_results"
OWN = [f"{HERE}/linux_import_run.sh", f"{HERE}/commit_linux_run.py"]
README = "notes/framework/scripts_archive/README.md"
ANCHOR = ("| `import_results/commit_import_pages.py` | The pages' half, the gateway's later changes, the notes and these "
          "rows, committed through a temporary index. | Historical |\n")
ROWS = """\
| `import_results/linux_import_run.sh` | On the Linux test computer, one step after another in an export of the \
commit: `build.sh --run-checks` with a scratch HOME, the runnable package by \
`../live_analysis_gaps/linux_package_run.sh`, and the Android APK by `android/build_apk.sh --build --debuggable`, \
signed with the debug key of the app on the phone. | Logs and the APK in the work folder |
| `import_results/commit_linux_run.py` | That script and these rows, committed through a temporary index. \
| Historical |
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    blobs = {}
    for f in OWN:
        data = Path(f).read_bytes().replace(b"\r\n", b"\n")
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        blobs[f] = data
    before = git("show", f"{head}:{README}")
    text = before.decode("utf-8")
    if "`import_results/linux_import_run.sh`" in text or text.count(ANCHOR) != 1:
        sys.exit("README: the rows are there already, or the anchor row is not there once")
    blobs[README] = text.replace(ANCHOR, ANCHOR + ROWS).encode("utf-8")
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
    git("update-ref", "-m", "commit: the import's Linux run script", "refs/heads/main", c, head)
    p = Path(README)
    work = p.read_bytes()
    norm = work.replace(b"\r\n", b"\n")
    if norm != blobs[README]:
        if norm != before:
            print(f"{README}: the working file differs from HEAD's blob before the commit: left as it is")
        else:
            p.write_bytes(blobs[README].replace(b"\n", b"\r\n") if b"\r\n" in work else blobs[README])
    r = subprocess.run(["git", "reset", "-q", "--", *blobs.keys()], capture_output=True)
    print("index:", "refreshed" if r.returncode == 0 else r.stderr.decode(errors="replace").strip())
    print("main ->", c[:8])


if __name__ == "__main__":
    main()
