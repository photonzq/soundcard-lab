"""The commit of the user's choices of plan Section 58.1 as built (Section 58.2: the Lock-in page shows Auto phase's
waiting and cancelled lines in the caution colour, option A; the gateway refuses Auto phase for a demodulator that is
off and keeps its stored offset, case (ii)) and of the statistics bubble's sentence (Section 103.5): the page, the
gateway, their checks, interfaces.md, ui_audit.md, the manual's Chapter 8 and source map, the plan's two subsections,
the scripts and their rows in the archive's index. Through a temporary index: main's tree with these paths alone
replaced. The plan and the index are HEAD's versions with the insertions; the other edited files are committed as the
working files only if HEAD still holds what 51a12223 committed for them. Main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/lockin_reply_lines/commit_section58_2.py
"""
import os
import subprocess
import tempfile

BASE = "51a12223"  # the commit that last wrote the edited files
PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
DIR = "notes/framework/scripts_archive/lockin_reply_lines/"
NEW = [DIR + n for n in ("section58_2.md", "section103_5.md", "quick_looks.py", "commit_section58_2.py")]
EDITED = [
    "frontend/web/lockin.js",
    "frontend/web/lockin.html",
    "frontend/checks/lockin_units_check.js",
    "gateway/src/lockin.cpp",
    "gateway/checks/lockin_check.cpp",
    "notes/framework/interfaces.md",
    "notes/framework/ui_audit.md",
    "notes/manual/ch08_lockin_page.md",
    "notes/manual/source_map.md",
]
INSERTS = [  # (the subsection's file, the heading it goes before, its own heading)
    (DIR + "section58_2.md", "## 59. The lock-in's phase offsets on the knob, turned live\n", "### 58.2 "),
    (DIR + "section103_5.md",
     "## 104. Unpublished transforms, clip rescans, history moves and repeated readout measurements left out\n",
     "### 103.5 "),
]

OLD_TITLE = ("## The Lock-in page's Auto phase line and statistics bubble (`lockin_reply_lines/`, plan Section "
             "58.1)\n")
NEW_TITLE = ("## The Lock-in page's Auto phase line and statistics bubble (`lockin_reply_lines/`, plan Sections 58.1, "
             "58.2 and 103.5)\n")
ROW_AFTER = "| `lockin_reply_lines/commit_section58_1.py` |"
ROWS = (
    "| `lockin_reply_lines/quick_looks.py` | Two quick looks first typed inline: the statistics bubble's text with its "
    "MathML collapsed, and what the gateway's message check expects after its autophase step (left as it was by "
    "Section 58.2). | Historical |\n"
    "| `lockin_reply_lines/section58_2.md` | The text of plan Section 58.2, the user's choices of 58.1 as built: the page "
    "shows Auto phase's waiting and cancelled lines in the caution colour (option A), the gateway refuses Auto phase "
    "for a demodulator that is off and keeps its stored offset (case (ii)), and the checks. | Historical |\n"
    "| `lockin_reply_lines/section103_5.md` | The text of plan Section 103.5, the statistics bubble's sentence that "
    "outputs taken while settling count, corrected. | Historical |\n"
    "| `lockin_reply_lines/commit_section58_2.py` | Those changes, the subsections, the scripts and these rows, "
    "committed through a temporary index. | Historical |\n"
)

MESSAGE = (
    "Lock-in page: Auto phase's waiting and cancelled lines shown in the caution colour, as the user chose (option A "
    "of plan 58.1), and Auto phase for a demodulator that is off refused by the gateway, which keeps its stored phase "
    "offset (case (ii)); the statistics bubble no longer says that outputs taken while settling count; checks, "
    "interfaces.md, ui_audit.md, the manual's Chapter 8 and plan Sections 58.2 and 103.5"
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
    for path, before, head in INSERTS:
        if head in text:
            continue
        assert text.count(before) == 1, f"the heading before which {head.strip()} goes is not as expected"
        i = text.index(before)
        text = text[:i] + text_of(path).decode("utf-8").rstrip("\n") + "\n\n" + text[i:]
    return text


def edit_index(text):
    if NEW_TITLE not in text:
        assert text.count(OLD_TITLE) == 1, "the index's lockin_reply_lines title is not as expected"
        text = text.replace(OLD_TITLE, NEW_TITLE)
    if "`lockin_reply_lines/section58_2.md`" not in text:
        assert text.count(ROW_AFTER) == 1, "the row of commit_section58_1.py is not as expected"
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
