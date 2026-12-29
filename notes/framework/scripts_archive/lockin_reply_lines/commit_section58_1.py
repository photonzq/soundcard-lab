"""Plan Section 58.1 (the Lock-in page hid Auto phase's waiting line; Auto phase pressed for a demodulator that is off
zeroes its stored offset; options A and B and cases (i) and (ii) for the user), put into framework_plan.md before
Section 59, with the archive's index rows, committed through a temporary index: main's tree with HEAD's plan and index
plus these insertions alone, so that no other session's uncommitted lines in the working files go in. The working
files get the same insertions afterwards. Main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/lockin_reply_lines/commit_section58_1.py
"""
import os
import subprocess
import tempfile

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
TEXT = "notes/framework/scripts_archive/lockin_reply_lines/section58_1.md"
NEW = [TEXT, "notes/framework/scripts_archive/lockin_reply_lines/commit_section58_1.py"]
BEFORE = "## 59. The lock-in's phase offsets on the knob, turned live\n"
SECTION_HEAD = "### 58.1 "

INDEX_SECTION = (
    "\n## The Lock-in page's Auto phase line and statistics bubble (`lockin_reply_lines/`, plan Section 58.1)\n\n"
    "| Script | What it does | Output |\n"
    "|---|---|---|\n"
    "| `lockin_reply_lines/section58_1.md` | The text of plan Section 58.1 (the page hid Auto phase's waiting line; Auto "
    "phase pressed for a demodulator that is off zeroes its stored offset; options A and B, cases (i) and (ii)), as "
    "`commit_section58_1.py` puts it into the plan. | Historical |\n"
    "| `lockin_reply_lines/commit_section58_1.py` | Section 58.1, the scripts and these rows, committed through a "
    "temporary index. | Historical |\n"
)

MESSAGE = (
    "Plan 58.1: the Lock-in page hides Auto phase's waiting line, since its reply test keeps refusals alone, and Auto "
    "phase pressed for a demodulator that is off zeroes its stored phase offset; options A and B and cases (i) and "
    "(ii) for the user, notes only"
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
    section = text_of(TEXT).decode("utf-8").rstrip("\n") + "\n\n"
    i = text.index(BEFORE)
    return text[:i] + section + text[i:]


def edit_index(text):
    if "`lockin_reply_lines/section58_1.md`" in text:
        return text
    return text.rstrip("\n") + "\n" + INDEX_SECTION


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
