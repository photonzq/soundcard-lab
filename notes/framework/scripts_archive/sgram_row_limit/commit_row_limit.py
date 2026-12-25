"""Commits the spectrogram's row limit and combining (framework_plan.md, Section 156.8) through a temporary index on top
of main: HEAD's tree with the working files listed below (CRLF turned to LF, as the repository keeps text), so that
nothing else of the shared checkout goes in. A file is refused if HEAD's blob differs from the blob this change was made
on (the shared checkout's other sessions), or if it holds NUL bytes (a stale read of Drive).

    python commit_row_limit.py MESSAGE_FILE            a commit object on top of HEAD, main left as it is (to check)
    python commit_row_limit.py MESSAGE_FILE --update   the same, and main moved to it (guarded by the old HEAD)

Run from the repository's root.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

FILES = [
    "gateway/src/processing.h", "gateway/src/processing.cpp", "gateway/src/main_page.cpp",
    "gateway/src/state_defaults.inc", "gateway/src/preset.cpp", "gateway/checks/main_check.cpp",
    "gateway/checks/preset_check.cpp", "gateway/checks/data/main_gateway.json", "frontend/scm_client/processing.py",
    "frontend/web/index.html", "frontend/web/fftdialog.js", "frontend/web/app.js", "frontend/checks/page_logic_check.js",
    "notes/framework/interfaces.md", "notes/framework/preset_file_format.md",
    "notes/framework/scripts_archive/sgram_row_limit/edit_row_limit.py",
    "notes/framework/scripts_archive/sgram_row_limit/commit_row_limit.py",
]
OPTIONAL = ["notes/framework/framework_plan.md", "notes/framework/scripts_archive/README.md",
            "notes/framework/scripts_archive/sgram_row_limit/notes_section156_8.py"]
BASE = "58df73ca"  # main when the change was made


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    update = "--update" in sys.argv
    head = git("rev-parse", "HEAD").decode().strip()
    files = FILES + [f for f in OPTIONAL if "--with-notes" in sys.argv]
    for f in files:
        if f in OPTIONAL or f.endswith(("edit_row_limit.py", "commit_row_limit.py")):
            continue
        a = subprocess.run(["git", "rev-parse", f"{BASE}:{f}"], capture_output=True).stdout.strip()
        b = subprocess.run(["git", "rev-parse", f"{head}:{f}"], capture_output=True).stdout.strip()
        if a != b:
            sys.exit(f"{f}: changed on main since {BASE}; merge by hand")
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f in files:
        data = Path(f).read_bytes().replace(b"\r\n", b"\n")
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    os.remove(idx)
    print("commit", c, "on", head[:8])
    print(git("diff", "--stat", head, c).decode())
    if update:
        git("update-ref", "-m", "commit: spectrogram row limit", "refs/heads/main", c, head)
        print("main ->", c[:8])


if __name__ == "__main__":
    main()
