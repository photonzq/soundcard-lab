"""Plan Section 38.12 as built, committed through a temporary index on top of main, main moved with the old HEAD as
guard: the files the three edit scripts make from HEAD's blobs (each run on a copy in a temporary folder; a working
file must equal that, or still be HEAD's blob, which is then written over), the two new files of packaging/ and the
scripts whole from the working tree, and the README rows after commit_section38_12.py's.

    python commit_build_number.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/build_number"
NEW = ["packaging/scm_version.cmake", "packaging/version.rc.in"]
OWN = [f"{HERE}/{n}" for n in ("edit_build_number.py", "edit_build_number_checks.py", "edit_build_number_notes.py",
                               "linux_package_apk_run.sh", "commit_build_number.py")]
SCRIPTED = {
    "edit_build_number.py": ["CMakeLists.txt", "engine/CMakeLists.txt", "gateway/CMakeLists.txt",
                             "launcher/CMakeLists.txt", "gateway/src/gw_core.cpp", "frontend/web/settings.js",
                             "android/build_apk.sh"],
    "edit_build_number_checks.py": ["gateway/checks/main_check.cpp", "frontend/checks/settings_check.js"],
    "edit_build_number_notes.py": ["notes/framework/framework_plan.md", "notes/framework/interfaces.md",
                                   "BUILDING.md"],
}
README = "notes/framework/scripts_archive/README.md"
ANCHOR = ("| `build_number/commit_section38_12.py` | Section 38.12, the scripts and these rows, committed through a "
          "temporary index. | Historical |\n")
ROWS = """\
| `build_number/edit_build_number.py` | Section 38.12 as chosen: the version module in the top-level, engine and \
gateway CMake files, the Windows version resources, the state's `program`, the Settings line, the APK's version. | \
Historical |
| `build_number/edit_build_number_checks.py` | `main_check.cpp` reads the state's `program`, `settings_check.js` the \
Settings line. | Historical |
| `build_number/edit_build_number_notes.py` | Section 38.12's choices and what was built, interfaces.md (the state's \
`program`, the gateway's version) and BUILDING.md (the version). | Historical |
| `build_number/linux_package_apk_run.sh` | On the Linux test computer, the package and the APK of an export with \
`SCM_BUILD_NUMBER` and `SCM_COMMIT` given, the package installed under its archive's name. | Logs, package and APK |
| `build_number/commit_build_number.py` | These, committed through a temporary index. | Historical |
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
    blobs, before = {}, {}
    for f in NEW + OWN:
        data = norm(Path(f).read_bytes())
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        blobs[f] = data
    tmp = Path(tempfile.mkdtemp(prefix="scm-build-number-"))
    try:
        for script, files in SCRIPTED.items():
            for f in files:
                (tmp / f).parent.mkdir(parents=True, exist_ok=True)
                (tmp / f).write_bytes(git("show", f"{head}:{f}"))
            r = subprocess.run([sys.executable, f"{HERE}/{script}", str(tmp)], capture_output=True)
            if r.returncode:
                sys.exit(f"{script}: {r.stderr.decode(errors='replace')}{r.stdout.decode(errors='replace')}")
            for f in files:
                made = norm((tmp / f).read_bytes())
                work = norm(Path(f).read_bytes())
                if work != made and work != norm(git("show", f"{head}:{f}")):
                    sys.exit(f"{f}: the working file is neither HEAD's blob nor HEAD's with this work's edits")
                blobs[f] = made
                before[f] = git("show", f"{head}:{f}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    before[README] = git("show", f"{head}:{README}")
    readme = before[README].decode("utf-8")
    if "`build_number/commit_build_number.py`" in readme or readme.count(ANCHOR) != 1:
        sys.exit("README: the rows are there already, or the anchor row is not there once")
    blobs[README] = readme.replace(ANCHOR, ANCHOR + ROWS).encode("utf-8")
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        mode = (git("ls-tree", head, "--", f).decode().split() or ["100644"])[0]
        if f.endswith(".sh") and mode == "100644" and f.startswith(HERE):
            mode = "100755"
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    os.remove(idx)
    print("commit", c, "on", head[:8])
    print(git("diff", "--stat", head, c).decode())
    if "--update" not in sys.argv:
        return
    git("update-ref", "-m", "commit: one build number", "refs/heads/main", c, head)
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
