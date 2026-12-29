"""The commit of the FRA page's picture bar, as the user chose it (plan Section 170.10, "As proposed"): every plot's
"Settings:" line, the measurement picked last in full, and its "Shown:" line, what the plot draws and how its view is
set (fra.js: measurementText, which now also writes the result bar's line, and the plots' captureInfo); the page
check's 13 new checks and its stand-in's selectedOptions; Section 170.10 as built; interfaces.md Section 9.15; this
folder's scripts and their rows. Through a temporary index (main's tree with these paths alone replaced); main moves
only if no other commit came first.

The code files are committed as the working files only if HEAD still holds what their last commits wrote. The shared
notes are HEAD's blobs with this work's hunks alone put in, so that another session's uncommitted edit of them stays
out: the plan's Section 170.10 as the working file has it, inserted before Section 171; interfaces.md's one replaced
line; the archive index's new section at its end. The working files get the same hunks afterwards where they lack
them.

Run from the repository's root:
    python notes/framework/scripts_archive/fra_picture_bar/commit_picture_bar.py
"""
import os
import subprocess
import tempfile

# the commit that last wrote each code file
BASES = {
    "frontend/web/fra.js": "89276197",
    "frontend/checks/fra_page_check.js": "89276197",
}
PLAN = "notes/framework/framework_plan.md"
INTERFACES = "notes/framework/interfaces.md"
INDEX = "notes/framework/scripts_archive/README.md"
NEW_TEXT = ["notes/framework/scripts_archive/fra_picture_bar/line_lengths.py",
            "notes/framework/scripts_archive/fra_picture_bar/commit_picture_bar.py"]

SECTION_START = "### 170.10 The FRA page's bar"
SECTION_END = "## 171. The pages in Safari"
OLD_LINE = "  (framework_plan.md, Section 170.7);\n"
NEW_LINES = (
    "  (framework_plan.md, Section 170.7). On the FRA page every plot's \"Settings:\" is the measurement picked last, the\n"
    "  result bar's line with the method, the band, a stepped run's points and settle, a sweep's tail, an impulse's gate\n"
    "  and the sample rate added (`measurementText` in `fra.js`), or a file's or a curve fit's own line; its \"Shown:\" names\n"
    "  the measurements the plot draws as the list does, the reference and the curve fit's overlay, and the plot's own\n"
    "  settings: the magnitude's scale, smoothing, unit, loop margins and limits, the phase's view and wrap, the group\n"
    "  delay's view and smoothing, the harmonics' source, the loop plot's range and critical point, the time response's\n"
    "  kind, DC and span, the impulse's gate and view, the room's band and the STI's level sources (framework_plan.md,\n"
    "  Section 170.10);\n"
)
ROWS = (
    "\n## The FRA page's picture bar (`fra_picture_bar/`, plan Section 170.10)\n\n"
    "| Script | What it does | Output |\n"
    "|---|---|---|\n"
    "| `fra_picture_bar/line_lengths.py` | Prints a note's lines longer than 120 characters, counted as characters and "
    "not as bytes, which is how awk in Git's shell counts them; first typed inline for Section 170.10 and interfaces.md "
    "Section 9.15. Arguments: files, each with `:FIRST-LAST` or without, and `--limit`. | Tool |\n"
    "| `fra_picture_bar/commit_picture_bar.py` | The FRA page's picture bar as the user chose it: `fra.js`'s "
    "`measurementText` and the plots' `captureInfo`, the page check's checks, Section 170.10 as built, interfaces.md "
    "Section 9.15, these scripts and rows, committed through a temporary index from HEAD's blobs with this work's hunks "
    "alone in the shared notes. | Historical |\n"
)

MESSAGE = (
    "FRA page: every plot's picture bar gives \"Settings:\", the measurement picked last in full (its method, band and "
    "points, inputs, output and level, timing, an impulse's gate and the sample rate), and \"Shown:\", the measurements "
    "the plot draws and how its view is set, as the user chose (plan Section 170.10); one function writes the result "
    "bar's line and the Settings line; fra_page_check.js checks both lines of a stepped run and an impulse (555 pass); "
    "interfaces.md Section 9.15"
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


def section_of(text):
    """Section 170.10 as the working plan has it, from its heading to Section 171's."""
    assert text.count(SECTION_START) == 1 and text.count(SECTION_END) == 1, "the plan's headings are not as expected"
    start, end = text.index(SECTION_START), text.index(SECTION_END)
    assert start < end
    return text[start:end]


def edit_plan(text, section):
    if SECTION_START in text:
        return text
    assert text.count(SECTION_END) == 1, "Section 171's heading is not as expected"
    end = text.index(SECTION_END)
    return text[:end] + section + text[end:]


def edit_interfaces(text):
    if NEW_LINES in text:
        return text
    assert text.count(OLD_LINE) == 1, "interfaces.md's line of Section 170.7 is not as expected"
    return text.replace(OLD_LINE, NEW_LINES)


def edit_index(text):
    if "`fra_picture_bar/commit_picture_bar.py`" in text:
        return text
    return text.rstrip("\n") + "\n" + ROWS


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
    for path, base in BASES.items():
        assert git("rev-parse", f"{head}:{path}") == git("rev-parse", f"{base}:{path}"), \
            f"{path}: changed on main since {base}; merge by hand"
    for path in NEW_TEXT:
        assert not git("ls-tree", head, "--", path).strip(), f"{path}: already on main; merge by hand"
    section = section_of(text_of(PLAN).decode("utf-8"))
    meant = {path: text_of(path) for path in NEW_TEXT + list(BASES)}
    meant[PLAN] = edit_plan(git("show", f"{head}:{PLAN}").decode("utf-8"), section).encode("utf-8")
    meant[INTERFACES] = edit_interfaces(git("show", f"{head}:{INTERFACES}").decode("utf-8")).encode("utf-8")
    meant[INDEX] = edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="fra-bar-index-")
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
    # the working files after the commit: the same hunks where they lack them, other sessions' lines kept
    edit_working(PLAN, lambda t: edit_plan(t, section))
    edit_working(INTERFACES, edit_interfaces)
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
