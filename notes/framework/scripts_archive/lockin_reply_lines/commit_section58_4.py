"""The commit of way (2) of plan Section 58.3 as built (Section 58.4): the gateway's unreachable branch for
LOCKIN_AP_NONE removed and its stand-in check replaced by one that answers as the engine does; the engine's refusal of
Auto phase, Off and Restart for a demodulator of the bank that is off worded "demodulator is off"; interfaces.md, the
manual's Chapter 8 and source map corrected; the plan's subsection, the scripts and their rows in the archive's index.
Through a temporary index: main's tree with these paths alone replaced. The plan and the index are HEAD's versions with
the insertions; the other edited files are committed as the working files only if HEAD still holds what 58212187
committed for them. Main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/lockin_reply_lines/commit_section58_4.py
"""
import os
import subprocess
import tempfile

BASE = "58212187"  # the commit that last wrote the edited files
PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
DIR = "notes/framework/scripts_archive/lockin_reply_lines/"
TEXT = DIR + "section58_4.md"
NEW = [TEXT, DIR + "commit_section58_4.py"]
EDITED = [
    "engine/apps/engine_main.cpp",
    "gateway/src/lockin.cpp",
    "gateway/checks/lockin_check.cpp",
    "frontend/checks/lockin_units_check.js",
    "notes/framework/interfaces.md",
    "notes/manual/ch08_lockin_page.md",
    "notes/manual/source_map.md",
]
BEFORE = "## 59. The lock-in's phase offsets on the knob, turned live\n"
SECTION_HEAD = "### 58.4 "
OLD_TITLE = ("## The Lock-in page's Auto phase line and statistics bubble (`lockin_reply_lines/`, plan Sections 58.1, "
             "58.2 and 103.5)\n")
NEW_TITLE = ("## The Lock-in page's Auto phase line and statistics bubble (`lockin_reply_lines/`, plan Sections 58.1 to "
             "58.4 and 103.5)\n")
ROW_AFTER = "| `lockin_reply_lines/commit_section58_3.py` |"
ROWS = (
    "| `lockin_reply_lines/section58_4.md` | The text of plan Section 58.4, way (2) of 58.3 as built: the gateway's "
    "unreachable branch removed, the engine's refusal for a demodulator that is off worded \"demodulator is off\", the "
    "checks and the live run. | Historical |\n"
    "| `lockin_reply_lines/commit_section58_4.py` | Those changes, the subsection and these rows, committed through a "
    "temporary index. | Historical |\n"
)
MESSAGE = (
    "Lock-in: the engine refuses Auto phase, Off and Restart for a demodulator of the bank that is off as \"demodulator "
    "is off\" (\"no such demodulator\" beyond the bank), the user's way (2) of plan 58.3; the gateway's unreachable "
    "branch of 58.2 removed and its check now answering as the engine does; interfaces.md, the manual's Chapter 8 and "
    "plan Section 58.4"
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
    if NEW_TITLE not in text:
        assert text.count(OLD_TITLE) == 1, "the index's lockin_reply_lines title is not as expected"
        text = text.replace(OLD_TITLE, NEW_TITLE)
    if "`lockin_reply_lines/section58_4.md`" not in text:
        assert text.count(ROW_AFTER) == 1, "the row of commit_section58_3.py is not as expected"
        start = text.index(ROW_AFTER)
        end = text.index("\n", start) + 1
        text = text[:end] + ROWS + text[end:]
    return text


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
    for path in EDITED:
        assert git("rev-parse", f"{head}:{path}") == git("rev-parse", f"{BASE}:{path}"), \
            f"{path}: changed on main since {BASE}; merge by hand"
    for path in NEW:
        assert not git("ls-tree", head, "--", path).strip(), f"{path}: already on main"
    meant = {path: text_of(path) for path in NEW + EDITED}
    meant[PLAN] = edit_plan(git("show", f"{head}:{PLAN}").decode("utf-8")).encode("utf-8")
    meant[INDEX] = edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="lockin-index-")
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
