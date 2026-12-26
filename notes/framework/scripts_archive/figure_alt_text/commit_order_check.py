"""The commit of the reading-order test: plan_numbers_check.py, its cases and this script from the working files, their
rows in the archive README, through a temporary index (main's tree with these paths alone replaced), as the archived
commit scripts of the other folders do. Main moves only if no other commit came first, and plan_numbers_check.py is
committed only if main still holds the version it was written from.

Run from the repository's root:  python notes/framework/scripts_archive/figure_alt_text/commit_order_check.py
"""
import os
import subprocess
import tempfile

A = "notes/framework/scripts_archive/figure_alt_text/"
README = "notes/framework/scripts_archive/README.md"
BASE_CHECK = "e691e5df82f1ab9a779f9ee24487bc2c856b2998"  # plan_numbers_check.py as committed in 2e3f9c87

OLD_ROW = (
    "| `figure_alt_text/plan_numbers_check.py` | The plan's numbering at a commit: the headings from a given "
    "section on, each equation, table and figure number defined once with none missing among the last fifteen, "
    "and every image whose alt text names another figure than the caption below it. It found the images of "
    "Figures 49 to 53 in Section 27 naming the next figure each. Arguments: the repository's root, the commit and "
    "the first section to list. | Check |"
)
NEW_ROW = (
    "| `figure_alt_text/plan_numbers_check.py` | The plan's numbering at a commit: the headings from a given "
    "section on, each equation, table and figure number defined once with none missing among the last fifteen "
    "and those fifteen in reading order, and every image whose alt text names another figure than the caption "
    "below it. It found the images of Figures 49 to 53 in Section 27 naming the next figure each. A number out of "
    "order is one left out of the longest run that rises in reading order, reported with the numbers around it, "
    "the higher of two that stand in each other's place. The order is checked among the last fifteen only: older "
    "parts of the plan break it where late subsections took new numbers (on main 51a9e0ef, 24 equations, 15 "
    "tables and 15 figures in Sections 44 to 108, among them Eq. 432 in Section 44.7 and Table 111 and Figure 154 "
    "in Section 47). Arguments: the repository's root, the commit and the first section to list. | Check |"
)
AFTER = "| `figure_alt_text/commit_alt_text.py` |"
ADDED = (
    "| `figure_alt_text/plan_numbers_check_cases.py` | The reading-order test of `plan_numbers_check.py`: the plan "
    "at a commit as it is, and with three made-up defects (a caption for the next free figure above the highest "
    "figure's image, one for the next free table before the lowest of the last fifteen tables, the two highest "
    "equations' tags swapped), each stored as a tree in a throwaway repository in the system's temporary folder "
    "and read by `plan_numbers_check.py`. It prints each kind's numbers reported out of order against those "
    "expected; on main 51a9e0ef both cases agree. Arguments: the repository's root and the commit. | Check |\n"
    "| `figure_alt_text/commit_order_check.py` | The commit of the reading-order test: `plan_numbers_check.py`, its "
    "cases and this script from the working files, these rows, through a temporary index; main moves only if no other "
    "commit came first. | Historical |\n"
)


def edit_readme(text):
    if "`figure_alt_text/plan_numbers_check_cases.py`" in text:
        return text
    assert text.count(OLD_ROW) == 1, "the row of plan_numbers_check.py is not as expected"
    text = text.replace(OLD_ROW, NEW_ROW)
    start = text.index(AFTER)
    end = text.index("\n", start) + 1
    return text[:end] + ADDED + text[end:]


OWN = [A + "plan_numbers_check.py", A + "plan_numbers_check_cases.py", A + "commit_order_check.py"]
MESSAGE = (
    "plan_numbers_check.py: the last fifteen equations, tables and figures checked for reading order. A number left "
    "out of the longest run that rises in reading order is reported with the numbers around it, the higher of two that "
    "stand in each other's place, as a late subsection that took the next free number would show. The whole plan is "
    "not checked: on main 51a9e0ef 24 equations, 15 tables and 15 figures in Sections 44 to 108 stand out of order "
    "where late subsections took new numbers. plan_numbers_check_cases.py runs it on the plan as it is and on three "
    "made-up defects in a throwaway repository; both cases agree with what is expected"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.replace(b"\r\n", b"\n")


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    on_main = git("rev-parse", f"{head}:{A}plan_numbers_check.py").decode().strip()
    assert on_main == BASE_CHECK, f"main's plan_numbers_check.py is {on_main[:8]}, not the version it was written from"
    meant = {path: content(path) for path in OWN}
    meant[README] = edit_readme(git("show", f"{head}:{README}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="order-check-index-")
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
    raw = open(README, "rb").read()  # the working README now, other sessions' lines kept
    assert b"\0" not in raw, f"{README}: the working file reads with NUL bytes"
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    new = edit_readme(text.replace("\r\n", "\n"))
    open(README, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        print(f"{path}: the working file equals the committed version: {content(path) == meant[path]}")


if __name__ == "__main__":
    main()
