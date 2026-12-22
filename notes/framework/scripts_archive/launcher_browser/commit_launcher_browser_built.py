"""The commit of plan Section 141.5 as built: the Linux launcher opens the page only when DISPLAY or WAYLAND_DISPLAY
is set (case A), says so otherwise and when xdg-open is missing, with packaging/README-linux.txt and
packaging/package_check_linux.py's runs 7 to 9, on main in the shared checkout, through a temporary index: main's tree
with these paths alone replaced. The code files come from the working files (line endings made LF), which held this
change's hunks alone when it was made; the commit refuses if main's versions of them are no longer the ones the change
started from. The plan and the archive README, which other sessions also edit, are main's versions with
notes_launcher_browser_built.py's edits applied, the checks' figures given on the command line from the Linux run's
logs; the working files get the same edits right before the commit. Then main moves with its old value as a guard,
the real index of these paths is reset to it, and every committed blob is compared with what was meant.

Run from the repository's root:
  python notes/framework/scripts_archive/launcher_browser/commit_launcher_browser_built.py WARNINGS PASSED TOTAL
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_launcher_browser_built as notes  # noqa: E402

LB = "notes/framework/scripts_archive/launcher_browser/"
BASE_BLOBS = {  # main's versions this change started from
    "launcher/launcher.cpp": "93051c44f7c0798328a1032c085c763234a63b45",
    "packaging/README-linux.txt": "f4f5e4e8edcc9c56187d3fbe251fe227079a5259",
    "packaging/package_check_linux.py": "ab932ef1fdce7d30b591b54ac0533939c4774b6a",
}
OWN = list(BASE_BLOBS) + [LB + "linux_check_run.sh", LB + "notes_launcher_browser_built.py",
                          LB + "commit_launcher_browser_built.py"]
MESSAGE = (
    "Linux launcher: the page is opened in a browser only in a desktop session, as the user chose (plan Section 141.5, "
    "case A, no new flag). open_browser runs xdg-open only when DISPLAY or WAYLAND_DISPLAY is set; otherwise it says "
    "\"No desktop session here (neither DISPLAY nor WAYLAND_DISPLAY is set): open <address> in a browser.\" and runs "
    "nothing. A missing xdg-open is said too (package xdg-utils) instead of failing silently, and xdg-open's input is "
    "/dev/null. The usage text (Linux only) and README-linux.txt say so; the Windows launcher is unchanged. "
    "package_check_linux.py runs 7 to 9 check the three cases with a stand-in xdg-open on PATH, so that no browser "
    "opens; on the Linux test computer the package built {warnings} and its check passed {passed} of {total}"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    return open(path, "rb").read().replace(b"\r\n", b"\n")


def main():
    warnings, passed, total = (int(v) for v in sys.argv[1:4])
    built = "with no compiler warning" if warnings == 0 else f"with {warnings} compiler warnings"
    checks = notes.CHECKS.format(warnings="no compiler warning" if warnings == 0 else f"{warnings} compiler warnings",
                                 passed=passed, total=total)
    shared = {"notes/framework/framework_plan.md": notes.edit_plan_with(checks),
              "notes/framework/scripts_archive/README.md": notes.edit_readme}
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    for path, blob in BASE_BLOBS.items():
        now = git("rev-parse", f"{head}:{path}").decode().strip()
        if now != blob:
            raise SystemExit(f"{path} changed on main since this change began ({blob[:8]} -> {now[:8]}): redo it")
    for path, edit in shared.items():  # the working files first, other sessions' lines kept
        raw = open(path, "rb").read()
        assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
        text = raw.decode("utf-8")
        crlf = "\r\n" in text
        new = edit(text.replace("\r\n", "\n"))
        open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
    meant = {p: content(p) for p in OWN}
    for path, edit in shared.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="launcher-browser-built-index-")
    os.close(fd)
    os.remove(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        git("read-tree", head, env=env)
        for path, data in meant.items():
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
            listed = git("ls-tree", head, "--", path).decode().split()
            mode = listed[0] if listed else "100644"  # the archive's scripts are run with bash or python
            git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    finally:
        if os.path.exists(index):
            os.remove(index)
    message = MESSAGE.format(warnings=built, passed=passed, total=total)
    commit = git("commit-tree", tree, "-p", head, "-m", message).decode().strip()
    git("update-ref", "refs/heads/main", commit, head)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in shared:
        print(f"{path}: the working file equals the committed version: {content(path) == meant[path]}")


if __name__ == "__main__":
    main()
