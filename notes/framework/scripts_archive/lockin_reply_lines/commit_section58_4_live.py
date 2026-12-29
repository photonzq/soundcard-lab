"""Plan Section 58.4's last sentence, "Not tried live yet.", replaced by the live run on the package built from 7a6bd92c
(autophase_live_check.py), in the plan and in section58_4.md, with this script's row in the archive's index; committed
through a temporary index: main's tree with HEAD's plan and index plus these edits alone. The working files get the
same edits afterwards. Main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/lockin_reply_lines/commit_section58_4_live.py
"""
import os
import subprocess
import tempfile

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
DIR = "notes/framework/scripts_archive/lockin_reply_lines/"
TEXT = DIR + "section58_4.md"
SCRIPT = DIR + "commit_section58_4_live.py"
OLD = ("The engine and the check, built in the release folders of the build script with\nVisual Studio's tools, gave no "
       "compiler warning. Not tried live yet.\n")
NEW = ("The engine and the check, built in the release folders of the build script with\nVisual Studio's tools, gave no "
       "compiler warning. Tried live on the package built from 7a6bd92c with\n`autophase_live_check.py`: the reply "
       "line counted down from \"10 s left\" to \"1 s left\" in the caution colour and\ncleared at 10.8 s, the Phase "
       "offset field then reading −71.457°; with demodulator 1 switched off, Auto phase\ngave \"demodulator 1: "
       "refused: demodulator is off\" in the error colour, and the stored offset stayed −71.457°.\n")
ROW_AFTER = "| `lockin_reply_lines/commit_section58_4.py` |"
ROW = ("| `lockin_reply_lines/commit_section58_4_live.py` | Section 58.4's live run, in the plan and in "
       "`section58_4.md`, committed through a temporary index. | Historical |\n")
MESSAGE = ("Plan 58.4: the Lock-in page's Auto phase countdown and the engine's \"demodulator is off\" refusal tried live "
           "on the package built from 7a6bd92c")


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def text_of(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.replace(b"\r\n", b"\n")


def edit_text(text):
    if NEW in text:
        return text
    assert text.count(OLD) == 1, "58.4's last sentence is not as expected"
    return text.replace(OLD, NEW)


def edit_index(text):
    if "`lockin_reply_lines/commit_section58_4_live.py`" in text:
        return text
    assert text.count(ROW_AFTER) == 1, "the row of commit_section58_4.py is not as expected"
    start = text.index(ROW_AFTER)
    end = text.index("\n", start) + 1
    return text[:end] + ROW + text[end:]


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
    assert not git("ls-tree", head, "--", SCRIPT).strip(), f"{SCRIPT}: already on main"
    meant = {SCRIPT: text_of(SCRIPT)}
    meant[TEXT] = edit_text(git("show", f"{head}:{TEXT}").decode("utf-8")).encode("utf-8")
    meant[PLAN] = edit_text(git("show", f"{head}:{PLAN}").decode("utf-8")).encode("utf-8")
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
    edit_working(PLAN, edit_text)
    edit_working(TEXT, edit_text)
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
