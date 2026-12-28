"""notes/manual/manual_outline.md after the user's last round of answers: Section 8 completed with M9a (the manual
kept current in the feature's own change), the user's own answer to M10 (the source in this repository, the HTML
planned for a separate repository published on github.io, the PDF not named and so built locally), M11a (the main
page's chapters first) and M12a (the screenshots in the light theme). Then the commit through a temporary index
(main's tree with these paths alone replaced); main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/manual_outline/notes_choices_round3.py               (the commit)
    python notes/framework/scripts_archive/manual_outline/notes_choices_round3.py --preview OUT.md
"""
import os
import re
import subprocess
import sys
import tempfile
import textwrap

OUTLINE = "notes/manual/manual_outline.md"
INDEX = "notes/framework/scripts_archive/README.md"
SELF = "notes/framework/scripts_archive/manual_outline/notes_choices_round3.py"
WIDTH = 120

INTRO_OLD = "The user answered M1 to M8 as follows; M9 to M12 are asked next."
INTRO_NEW = "The user answered M1 to M12 as follows."
LAST_OLD = "- The manual is written page by page, each page's chapter of Part II with its chapters of Part III (M8b).\n"
ADDED = [
    "The manual is kept current in the same change as the feature, as the notes are (M9a): the session that lands a "
    "feature also updates its section of the manual and, by M4a, the page's bubble.",
    "This repository holds the manual's source; its HTML is planned for a separate repository published on github.io "
    "(M10, the user's own answer). The PDF, which the answer does not name, is built locally and kept out of git until "
    "the user says otherwise. The separate repository is the user's to create, and each upload of the HTML to it is a "
    "publication that gets the pre-publication sweep, as the pushes of this repository do.",
    "The first chapters written are the main page's: Chapter 5 with Chapters 19 and 21 (M11a).",
    "The screenshots are taken in the light theme, the pages' default (M12a).",
]

ROW_AFTER = "| `manual_outline/notes_choices_round2.py` |"
ROW = ("| `manual_outline/notes_choices_round3.py` | The outline after the user's last round of answers: Section 8 "
       "completed with M9a, the user's answer to M10 (the source here, the HTML planned for a separate repository on "
       "github.io, the PDF built locally), M11a and M12a; and the commit through a temporary index. `--preview OUT.md` "
       "writes the outline alone. | Historical |\n")

MESSAGE = (
    "Manual outline: the user's last answers in Section 8: the manual kept current in each feature's change (M9a), "
    "the source in this repository with the HTML planned for a separate repository on github.io (M10), the main "
    "page's chapters first (M11a), the screenshots in the light theme (M12a)"
)

UNSAFE_START = re.compile(r"^(\d+[.)] |[-+*] |#|>|\|)")


def bullet(text):
    for width in range(WIDTH, WIDTH - 10, -1):
        lines = textwrap.wrap(text, width=width, initial_indent="- ", subsequent_indent="  ",
                              break_long_words=False, break_on_hyphens=False)
        if not any(UNSAFE_START.match(line[2:]) for line in lines[1:]):
            return "\n".join(lines) + "\n"
    raise SystemExit("no safe wrapping found")


def edit_outline(text):
    if INTRO_NEW in text:
        return text
    assert text.count(INTRO_OLD) == 1 and text.count(LAST_OLD) == 1, "Section 8 is not as expected"
    lines = text.split("\n")
    i = next(k for k, line in enumerate(lines) if line.startswith("The user answered M1 to M8"))
    j = i
    while lines[j + 1].strip():
        j += 1
    joined = " ".join(line.strip() for line in lines[i:j + 1]).replace(INTRO_OLD, INTRO_NEW)
    lines[i:j + 1] = textwrap.wrap(joined, width=WIDTH, break_long_words=False, break_on_hyphens=False)
    text = "\n".join(lines)
    return text.replace(LAST_OLD, LAST_OLD + "".join(bullet(t) for t in ADDED))


def edit_index(text):
    if "`manual_outline/notes_choices_round3.py`" in text:
        return text
    assert text.count(ROW_AFTER) == 1, "the row of notes_choices_round2.py is not as expected"
    start = text.index(ROW_AFTER)
    end = text.index("\n", start) + 1
    return text[:end] + ROW + text[end:]


SHARED = {OUTLINE: edit_outline, INDEX: edit_index}


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.replace(b"\r\n", b"\n")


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
    meant = {SELF: content(SELF)}
    for path, edit in SHARED.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="manual-index-")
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
    for path, edit in SHARED.items():  # the working files after the commit, other sessions' lines kept
        edit_working(path, edit)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        print(f"{path}: the working file equals the committed version: {content(path) == meant[path]}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        new = edit_outline(git("show", f"HEAD:{OUTLINE}").decode("utf-8"))
        open(sys.argv[2], "w", encoding="utf-8", newline="\n").write(new)
        edit_index(git("show", f"HEAD:{INDEX}").decode("utf-8"))
        long = [(i + 1, len(line)) for i, line in enumerate(new.split("\n")) if len(line) > WIDTH]
        print("preview written; lines over", WIDTH, ":", long or "none")
    else:
        main()
