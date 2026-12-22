"""The user's choice after the fourth full run (plan Section 37.5): fra_periodic_live_check.py compares the floors of 1
and 8 periods 20 dB under its level, where noise sets the floor through a cable as through the air; the record in the
plan (and the case's time corrected: the two runs take about 8 s), this script's row in the archive README, and the
commit through a temporary index (main's tree with these paths alone replaced). The check comes from the working file
(line endings made LF), refused if main's version changed since the change began; the plan and the README are main's
versions with these edits, applied to the working files right before the commit.

Run from the repository's root:  python notes/framework/scripts_archive/linux_port/commit_periodic_quiet.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import wrap  # noqa: E402

CHECK = "frontend/checks/fra_periodic_live_check.py"
BASE_BLOB = "c7bfd253effe21097f9a9545a4e35261a356d083"  # main's version this change started from
SELF = "notes/framework/scripts_archive/linux_port/commit_periodic_quiet.py"

CASE_OLD = "(two more runs, about 3 s)"
CASE_NEW = "(two more runs, about 8 s)"
AFTER = "Recommendation: the second case. It keeps the check able to find an average that does not average,"

BUILT = (
    "The user chose the second case. `fra_periodic_live_check.py` now compares the floors of 1 and 8 periods from two "
    "more runs of the periodic white noise 20 dB under `--rms` (`QUIET_DB`), and checks the impulse's peak over its "
    "floor at `--rms` alone; the runs at `--rms` keep their other checks, and the sound grows from about 10 s to about "
    "18 s. Run again on the loop with b2fe5cc8's programs, it passed in full: at $-22$ dBFS rms the floor fell by "
    "0.3 dB, from $-119.4$ dB to $-119.7$ dB, and at $-42$ dBFS rms by 6.1 dB, from $-110.7$ dB to $-116.8$ dB."
)


def edit_plan(text):
    assert "The user chose the second case. `fra_periodic_live_check.py` now compares" not in text
    assert text.count(CASE_OLD) == 1
    text = text.replace(CASE_OLD, CASE_NEW)
    i = text.index(AFTER)
    j = text.index("\n\n", i)  # the end of the recommendation's paragraph
    return text[:j] + "\n\n" + wrap(BUILT) + text[j:]


ROW = (
    "| `linux_port/commit_periodic_quiet.py` | `../framework_plan.md`, Section 37.5, after the fourth run: "
    "`fra_periodic_live_check.py` compares the floors of 1 and 8 periods 20 dB under its level, the record of the "
    "change and its run on the loop, and the commit through a temporary index. | Historical |"
)


def edit_readme(text):
    assert "linux_port/commit_periodic_quiet.py" not in text
    lines = text.split("\n")
    last = max(i for i, line in enumerate(lines) if line.startswith("| `linux_port/"))
    return "\n".join(lines[:last + 1] + [ROW] + lines[last + 1:])


SHARED = {
    "notes/framework/framework_plan.md": edit_plan,
    "notes/framework/scripts_archive/README.md": edit_readme,
}
MESSAGE = (
    "fra_periodic_live_check.py: the floors of 1 and 8 periods compared 20 dB under the check's level, as the user "
    "chose after the fourth Linux run (plan Section 37.5). At its own -22 dBFS rms the loop's floor repeats with the "
    "stimulus and no average lowers it; 20 dB under it noise sets the floor through a cable as through the air. Two "
    "more runs (about 8 s), the impulse's peak over its floor checked at --rms alone. On the Linux loop: at -22 dBFS "
    "rms the floor fell 0.3 dB, at -42 dBFS rms 6.1 dB; all checks passed"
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
    now = git("rev-parse", f"{head}:{CHECK}").decode().strip()
    if now != BASE_BLOB:
        raise SystemExit(f"{CHECK} changed on main since this change began ({BASE_BLOB[:8]} -> {now[:8]}): redo it")
    for path, edit in SHARED.items():  # the working files first, other sessions' lines kept
        raw = open(path, "rb").read()
        assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
        text = raw.decode("utf-8")
        crlf = "\r\n" in text
        new = edit(text.replace("\r\n", "\n"))
        open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
    meant = {CHECK: content(CHECK), SELF: content(SELF)}
    for path, edit in SHARED.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="periodic-quiet-index-")
    os.close(fd)
    os.remove(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        git("read-tree", head, env=env)
        for path, data in meant.items():
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
            listed = git("ls-tree", head, "--", path).decode().split()
            mode = listed[0] if listed else "100644"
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
