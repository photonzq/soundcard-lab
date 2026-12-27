"""One-off edit: the user's choice after plan Section 161.6 ("just say engine seems not started, not as an error"), as
built, as a paragraph at the end of 161.6; with --readme, the scripts index gains the rows of this work's scripts after
the rows of 161.6's. No numbered item.

    python plan_section_161_6_choice.py PLAN HASH
    python plan_section_161_6_choice.py --readme README

PLAN and README are paths (the working file, or a copy of HEAD's text for the commit); HASH the commit of the code.
Each old text must occur exactly once.
"""
import sys

ANCHOR = """  engine that never publishes its directory, such as one whose device does not open.

## 162. """

CHOICE = """  engine that never publishes its directory, such as one whose device does not open.

**The user's choice, as built** in `{h}`: "just say engine seems not started, not as an error". Until the gateway has
found an engine, a look that finds no engine directory sets the status "engine seems not started" at the level
`warning`, with "no engine directory" as its detail (`connect_engine` in `gateway/src/gw_core.cpp`), so that a normal
start logs `[gateway] status (warning): engine seems not started` and then `[gateway] status (ok): engine found`. A page
shows the status in the caution colour, not the error colour; a status of the level `ok` it would not show at all.
Once an engine has been found, a missing directory means that the engine has gone, and the gateway says "no engine
running (no engine directory)" as an error, as it does for the other failures to connect. The gateway builds on Windows
with no compiler warning. No check runs the gateway's own loop, which would find any engine running on the computer and
attach to it, so the new status is checked by reading the code.

## 162. """

ROWS_ANCHOR = ("| `instances/commit_section_161_6.py` | Commits 161.6, its scripts and these rows through a private "
               "index, each shared file built from HEAD's text by `plan_section_161_6.py`, as "
               "`commit_instance_lock.py` does. Arguments: the repository root and the private index's path. "
               "| Historical |\n")
ROWS = ("| `instances/edit_status_not_started.py` | The user's choice after 161.6 in `gateway/src/gw_core.cpp`: until "
        "the gateway has found an engine, a missing engine directory is the status \"engine seems not started\" at the "
        "level warning, not \"no engine running\" as an error. Argument: the file's path. | Historical |\n"
        "| `instances/plan_section_161_6_choice.py` | That choice as built, as a paragraph at the end of plan Section "
        "161.6; with `--readme`, these rows. Arguments: the plan's path and the code's commit, or `--readme` and this "
        "index's path. | Historical |\n"
        "| `instances/commit_status_not_started.py` | Commits the change, then the paragraph, the scripts and these "
        "rows, through a private index, each shared file built from HEAD's text by this work's scripts and checked "
        "against the working file; this index, which may hold other work's uncommitted rows, is checked for these "
        "rows standing in it once. Arguments: `code` or `notes` (with the code's commit), the repository root and "
        "the private index's path. | Historical |\n")


def edit(path, old, new):
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if t.count(old) != 1:
        sys.exit(f"{path}: not once ({t.count(old)}): {old[:70]}")
    t = t.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("edited", path)


def main():
    if sys.argv[1] == "--readme":
        edit(sys.argv[2], ROWS_ANCHOR, ROWS_ANCHOR + ROWS)
    else:
        edit(sys.argv[1], ANCHOR, CHOICE.format(h=sys.argv[2][:8]))


if __name__ == "__main__":
    main()
