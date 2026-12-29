"""Plan Section 58.3 (option A of 58.1 tried live on the package built from 861555be; 58.1's second defect read
wrongly, since the engine refuses Auto phase for a demodulator that is off before its state is read; three ways on for
the user), put into framework_plan.md before Section 59, with the live check's script and the archive's index rows,
committed through a temporary index: main's tree with HEAD's plan and index plus these insertions alone. The working
files get the same insertions afterwards. Main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/lockin_reply_lines/commit_section58_3.py
"""
import os
import subprocess
import tempfile

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
DIR = "notes/framework/scripts_archive/lockin_reply_lines/"
TEXT = DIR + "section58_3.md"
NEW = [TEXT, DIR + "autophase_live_check.py", DIR + "commit_section58_3.py"]
BEFORE = "## 59. The lock-in's phase offsets on the knob, turned live\n"
SECTION_HEAD = "### 58.3 "
ROW_AFTER = "| `lockin_reply_lines/commit_section58_2.py` |"
ROWS = (
    "| `lockin_reply_lines/autophase_live_check.py` | Auto phase's reply lines tried live: an engine and a gateway of "
    "their own instance, the Lock-in page in a headless Edge, nothing played; demodulator 1 set with four poles of "
    "`--tau` s and Auto phase pressed at once (the line, its colour and the Phase offset field every half second), then "
    "Auto phase for the demodulator switched off. Arguments: the repository root and the release folder (bin/). "
    "| Reusable |\n"
    "| `lockin_reply_lines/section58_3.md` | The text of plan Section 58.3: option A tried live; the off demodulator's "
    "case of 58.1 read wrongly (the engine refuses it, \"no such demodulator\"); three ways on. | Historical |\n"
    "| `lockin_reply_lines/commit_section58_3.py` | Section 58.3, the live check and these rows, committed through a "
    "temporary index. | Historical |\n"
)
MESSAGE = (
    "Plan 58.3: Auto phase's countdown tried live on the package built from 861555be, and 58.1's second defect read "
    "wrongly: the engine refuses Auto phase for a demodulator that is off (\"no such demodulator\") before its state "
    "is read, so the stored offset never became 0 and the gateway's new branch is never reached; three ways on for "
    "the user, notes only"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def text_of(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.replace(b"\r\n", b"\n")


def edit_plan(text):
    if SECTION_HEAD in text:
        return text
    assert text.count(BEFORE) == 1, "the heading of Section 59 is not as expected"
    i = text.index(BEFORE)
    return text[:i] + text_of(TEXT).decode("utf-8").rstrip("\n") + "\n\n" + text[i:]


def edit_index(text):
    if "`lockin_reply_lines/section58_3.md`" in text:
        return text
    assert text.count(ROW_AFTER) == 1, "the row of commit_section58_2.py is not as expected"
    start = text.index(ROW_AFTER)
    end = text.index("\n", start) + 1
    return text[:end] + ROWS + text[end:]


def edit_working(path, edit):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    new = edit(text.replace("\r\n", "\n"))
    open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    for path in NEW:
        assert not git("ls-tree", head, "--", path).strip(), f"{path}: already on main"
    meant = {path: text_of(path) for path in NEW}
    meant[PLAN] = edit_plan(git("show", f"{head}:{PLAN}").decode("utf-8")).encode("utf-8")
    meant[INDEX] = edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="plan-index-")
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
    edit_working(PLAN, edit_plan)
    edit_working(INDEX, edit_index)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        print(f"{path}: the working file equals the committed version: {text_of(path) == meant[path]}")


if __name__ == "__main__":
    main()
