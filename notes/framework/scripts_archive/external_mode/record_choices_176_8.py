"""Records the user's choices on plan Section 176 (the FRA page with both forms, entered by unticking every output, the
SNR row from Eq. 575's right side, the manual when the mode is built) as the late subsection 176.8 (section176_8.md),
with no numbered item: what unticking asks of the build and the three points it leaves open. Commits through a
temporary index: the plan and the index are HEAD's versions with this work's lines alone, with the draft, this script
and scipy_welch_defaults.py; the working files get the same edits afterwards, other sessions' lines kept. main moves
only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/external_mode/record_choices_176_8.py
"""
import os
import subprocess
import tempfile

PLAN = "notes/framework/framework_plan.md"
DIR = "notes/framework/scripts_archive/external_mode"
DRAFT = f"{DIR}/section176_8.md"
SCRIPT = f"{DIR}/record_choices_176_8.py"
TEXTS = [DRAFT, SCRIPT, f"{DIR}/scipy_welch_defaults.py"]
INDEX = "notes/framework/scripts_archive/README.md"
ROW_AFTER = "| `external_mode/insert_section176.py` |"
ROWS = (
    "| `external_mode/section176_8.md` | The text of 176.8, the user's choices on Section 176 (the FRA page with both "
    "forms, entered by unticking every output, the SNR row from Eq. 575, the manual when the mode is built), what "
    "unticking asks of the build and the three points it leaves open; added at the end of Section 176 by "
    "`record_choices_176_8.py`. | Historical |\n"
    "| `external_mode/scipy_welch_defaults.py` | Prints the installed SciPy's version, the signature of `welch` and its "
    "overlap default, which 176.8 cites, first run inline. | Printed text |\n"
    "| `external_mode/record_choices_176_8.py` | The user's choices on Section 176 as 176.8, through a temporary index "
    "with HEAD's plan and index and this work's lines alone. | Historical |\n"
)
MESSAGE = (
    "Plan 176.8: the user's choices on the external-excitation mode for H1 and H2: the FRA page with both forms "
    "(running free, a record per hit), entered by unticking every output with the Minimum dwell setting the segments, "
    "the SNR row from Eq. 575's right side, the manual when the mode is built; what unticking asks of the build (five "
    "places refuse an empty output mask today) and three points it leaves open for the user; nothing built"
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


SUBSECTION = text_of(DRAFT)
long_lines = [n for n, line in enumerate(SUBSECTION.split("\n"), 1) if len(line) > 120 and not line.startswith("|")]
assert not long_lines, f"{DRAFT}: prose lines over 120 characters: {long_lines}"


def edit_plan(text):
    if "\n### 176.8 " not in text:
        start = text.index("\n### 176.7 ")
        nxt = text.find("\n## ", start + 1)  # a section after 176, if any, stays after
        if nxt < 0:
            text = text.rstrip("\n") + "\n\n" + SUBSECTION.rstrip("\n") + "\n"
        else:
            text = text[:nxt].rstrip("\n") + "\n\n" + SUBSECTION.rstrip("\n") + "\n" + text[nxt:]
    return text


def edit_index(text):
    if "`external_mode/record_choices_176_8.py`" not in text:
        assert text.count(ROW_AFTER) == 1, "the row of insert_section176.py is not as expected"
        start = text.index(ROW_AFTER)
        end = text.index("\n", start) + 1
        text = text[:end] + ROWS + text[end:]
    return text


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    assert git("config", "user.email").decode().strip().endswith(".invalid"), "the repository's own identity is not set"
    assert not git("ls-tree", head, "--", SCRIPT).strip(), f"{SCRIPT}: already on main"
    meant = {
        PLAN: edit_plan(git("show", f"{head}:{PLAN}").decode("utf-8")).encode("utf-8"),
        INDEX: edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8"),
    }
    for path in TEXTS:
        meant[path] = text_of(path).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="section176-choices-")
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
