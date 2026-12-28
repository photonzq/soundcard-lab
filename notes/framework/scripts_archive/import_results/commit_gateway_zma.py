"""The gateway's half of the ZMA import (plan Section 169, as the user chose: the file processed in the gateway as the
device's result), committed as a milestone: the four gateway files whole from the working tree, after checking that
HEAD's blobs of them are still those of the commit the work started from, the archived scripts, and the archive's
README rows inserted into HEAD's blob of the README after the rows of Section 169; through a temporary index on top
of main, main moved with the old HEAD as guard. The README is written back only if the working file still equals
HEAD's blob before the commit.

    python commit_gateway_zma.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

START = "0aa6444f"  # main when the work started
HERE = "notes/framework/scripts_archive/import_results"
CODE = ["gateway/src/impedance.cpp", "gateway/src/impedance_calc.cpp", "gateway/src/impedance_calc.h",
        "gateway/checks/impedance_check.cpp"]
OWN = [f"{HERE}/edit_impedance_gateway.py", f"{HERE}/edit_impedance_check.py", f"{HERE}/build_impedance_check.cmd",
       f"{HERE}/commit_gateway_zma.py"]
README = "notes/framework/scripts_archive/README.md"

ANCHOR = ("| `import_results/commit_section169.py` | Section 169, the figure, the scripts and these rows, committed "
          "through a temporary index. | Historical |\n")
ROWS = """\
| `import_results/edit_impedance_gateway.py` | The gateway's edits for a ZMA file imported as the device's result: \
the CSV header, the Files page's trace, the T/S capture, the state's device, the reset and the action \
`device_import`, each an exact replacement found once. | Historical |
| `import_results/edit_impedance_check.py` | Section 9 of `gateway/checks/impedance_check.cpp`: the ZMA reader's \
checks and the import action's through the service. | Historical |
| `import_results/build_impedance_check.cmd` | Builds the gateway and its impedance check alone in the release build \
folder that `build.ps1` configured. | `impedance_check.exe` |
| `import_results/commit_gateway_zma.py` | The gateway's half of the ZMA import committed as a milestone through a \
temporary index. | Historical |
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def readme_edit(text):
    if "`import_results/commit_gateway_zma.py`" in text:
        sys.exit("README: the rows are there already")
    if text.count(ANCHOR) != 1:
        sys.exit("README: the row of commit_section169.py is not there once")
    return text.replace(ANCHOR, ANCHOR + ROWS)


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    for f in CODE:
        if git("rev-parse", f"{START}:{f}") != git("rev-parse", f"{head}:{f}"):
            sys.exit(f"{f}: changed on main since {START}; merge by hand")
    blobs = {}
    for f in CODE + OWN:
        data = Path(f).read_bytes().replace(b"\r\n", b"\n")
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        blobs[f] = data
    before = git("show", f"{head}:{README}")
    blobs[README] = readme_edit(before.decode("utf-8")).encode("utf-8")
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
    git("update-ref", "-m", "commit: gateway ZMA import", "refs/heads/main", c, head)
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
