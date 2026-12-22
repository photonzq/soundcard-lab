"""The commit of plan Section 37.5's record of the fourth full run on the Linux test computer (at b2fe5cc8), with
periodic_floor_levels.sh and these scripts, on main in the shared checkout, through a temporary index: main's tree with
these paths alone replaced. The plan and the archive README, which other sessions also edit, are main's versions with
notes_full_test_b2fe5cc8.py's edits applied, and the working files get the same edits right before the commit. Then
main moves with its old value as a guard, the real index of these paths is reset to it, and every committed blob is
compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/linux_port/commit_full_test_b2fe5cc8.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_full_test_b2fe5cc8 as notes  # noqa: E402

LP = "notes/framework/scripts_archive/linux_port/"
OWN = [LP + "periodic_floor_levels.sh", LP + "notes_full_test_b2fe5cc8.py", LP + "commit_full_test_b2fe5cc8.py"]
SHARED = {
    "notes/framework/framework_plan.md": notes.edit_plan,
    "notes/framework/scripts_archive/README.md": notes.edit_readme,
}
MESSAGE = (
    "Plan Section 37.5: the fourth full run on the Linux test computer, at b2fe5cc8. The build without a compiler "
    "warning and all its checks; the end-to-end suite 65 of 67 with options_check passing with the programs' paths; the "
    "package 114 of 114. Every failure of the third run passes. One check failed: fra_periodic_live_check.py's floor "
    "fell by 0.24 dB with 8 periods where it asks 3 dB. With the interface's gains raised, the floor (80.7 dB under the "
    "impulse's peak) repeats with the stimulus and the noise lies under it; at -42 dBFS rms the noise sets it again, "
    "it falls by 6.3 dB and the check passes (periodic_floor_levels.sh). The cases for the user (push as it is, compare "
    "the floors 20 dB under the level, or turn the input gain down) and the recommendation, the second"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    return open(path, "rb").read().replace(b"\r\n", b"\n")


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    for path, edit in SHARED.items():  # the working files first, other sessions' lines kept
        raw = open(path, "rb").read()
        assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
        text = raw.decode("utf-8")
        crlf = "\r\n" in text
        new = edit(text.replace("\r\n", "\n"))
        open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
    meant = {p: content(p) for p in OWN}
    for path, edit in SHARED.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="full-test-b2fe5cc8-index-")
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
    commit = git("commit-tree", tree, "-p", head, "-m", MESSAGE).decode().strip()
    git("update-ref", "refs/heads/main", commit, head)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in SHARED:
        print(f"{path}: the working file equals the committed version: {content(path) == meant[path]}")


if __name__ == "__main__":
    main()
