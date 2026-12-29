"""Inserts plan Section 175 (section175.md, the evaluation of a third two-input estimate for the stepped sine) at the
plan's end, after Section 174, which another session landed in a03cf1a0, and commits it with this script and the
index's rows through a temporary index: the plan is HEAD's version with the section appended, so that no other
session's uncommitted line goes with it; the working plan and the working index get the same edits afterwards.
main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/ratio_estimator/insert_section175.py
"""
import os
import subprocess
import tempfile

PLAN = "notes/framework/framework_plan.md"
DRAFT = "notes/framework/scripts_archive/ratio_estimator/section175.md"
SCRIPT = "notes/framework/scripts_archive/ratio_estimator/insert_section175.py"
INDEX = "notes/framework/scripts_archive/README.md"
OLD_ROW_TAIL = "what it touches and the user's choices; to be inserted into the plan after Section 174. | Draft |"
NEW_ROW_TAIL = ("what it touches and the user's choices; inserted after Section 174 by `insert_section175.py`. "
                "| Historical |")
ROW_AFTER = "| `ratio_estimator/commit_section175_draft.py` |"
ROW = ("| `ratio_estimator/insert_section175.py` | Section 175 at the plan's end, after Section 174, with this script "
       "and these rows, through a temporary index with HEAD's plan and the section alone. | Historical |\n")
MESSAGE = (
    "Plan Section 175 inserted after Section 174: a third two-input estimate for the stepped sine, the two inputs "
    "demodulated and divided (Eqs. 572-574, Tables 401-402, Figures 500-507), the text drafted in 4ff8dd80, as "
    "claimed to the session of Section 174; the design choices are the user's"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def text_of(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.decode("utf-8").replace("\r\n", "\n")


def edit_working(path, edit):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    new = edit(text.replace("\r\n", "\n"))
    open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))


SECTION = text_of(DRAFT)


def edit_plan(text):
    if "\n## 175. " not in text:
        assert "\n## 174. " in text, "Section 174 is not in the plan"
        text = text.rstrip("\n") + "\n\n" + SECTION.rstrip("\n") + "\n"
    return text


def edit_index(text):
    if OLD_ROW_TAIL in text:
        text = text.replace(OLD_ROW_TAIL, NEW_ROW_TAIL)
    if "`ratio_estimator/insert_section175.py`" not in text:
        assert text.count(ROW_AFTER) == 1, "the row of commit_section175_draft.py is not as expected"
        start = text.index(ROW_AFTER)
        end = text.index("\n", start) + 1
        text = text[:end] + ROW + text[end:]
    return text


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    assert git("config", "user.email").decode().strip().endswith(".invalid"), "the repository's own identity is not set"
    assert not git("ls-tree", head, "--", SCRIPT).strip(), f"{SCRIPT}: already on main"
    meant = {
        PLAN: edit_plan(git("show", f"{head}:{PLAN}").decode("utf-8")).encode("utf-8"),
        INDEX: edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8"),
        SCRIPT: text_of(SCRIPT).encode("utf-8"),
    }
    fd, index = tempfile.mkstemp(prefix="section175-insert-")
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
    edit_working(PLAN, edit_plan)  # other sessions' uncommitted lines kept
    edit_working(INDEX, edit_index)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        print(f"{path}: the working file equals the committed version: {text_of(path).encode('utf-8') == meant[path]}")


if __name__ == "__main__":
    main()
