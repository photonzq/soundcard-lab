"""Notes for the Generator page's filter editor after the user's choice that its block list takes the height its blocks
need and that its status lines keep no room: interfaces.md Section 25.5's sentence on the status lines, and a note under
ui_audit.md GEN-18, which the choice reverses. Each edit is applied to the working tree and, when --stage is given, to a
blob made from HEAD's version of the file, which is then staged alone (git hash-object -w, git update-index
--cacheinfo), so that another session's uncommitted lines in the same file stay out of the commit. Both files keep their
CRLF line ends.

Run:  python notes_genfilter_grow.py REPOSITORY_ROOT [--stage | --stage-only | --stage-readme]
"""
import subprocess
import sys
from pathlib import Path

EDITS = {
    "notes/framework/interfaces.md": [
        ("As built, the editor also has Revert, which takes back the applied blocks. Its status lines keep their room: applied,\n"
         "design and note one line each, problems and the gateway's reply two lines each, the roots' list two lines that scroll;\n"
         "each stays in the layout, cut, with its text as title. It opens beside",
         "As built, the editor also has Revert, which takes back the applied blocks. Its status lines (applied, design,\n"
         "problems, the roots' list, note and the gateway's reply) keep no room (the user's choice, reversing ui_audit.md,\n"
         "GEN-18): each takes none while empty and grows to its full text, wrapped, its text also as title (`.gf-line`,\n"
         "`generator.css`). The block list takes the height its blocks need and does not scroll on its own; the dialog as a\n"
         "whole scrolls when it is taller than the window, with Apply, Revert, Off and Close kept at its bottom over the blocks\n"
         "scrolling under them (the dialog's bottom padding moved into their row).\nIt opens beside"),
    ],
    "notes/framework/ui_audit.md": [
        ("  appear, wrap and change height while typing, moving the field being typed in and the buttons.\n"
         "  **Fixed** in e35f8c1, 3e4dfe2.\n",
         "  appear, wrap and change height while typing, moving the field being typed in and the buttons.\n"
         "  **Fixed** in e35f8c1, 3e4dfe2. **Reversed** at the user's request: the lines keep no room and the block list grows\n"
         "  to its blocks' height, the dialog scrolling as a whole (interfaces.md, Section 25.5).\n"),
    ],
}


# this folder's rows in scripts_archive/README.md, appended at its end in the working tree; --stage-readme stages HEAD's
# README with these rows appended, without other sessions' uncommitted rows
README = "notes/framework/scripts_archive/README.md"
ROWS_HEADING = "## The Generator's filter editor: the block list grows, no room kept for messages (`genfilter_grow/`)"


def stage_readme(root):
    work = (root / README).read_bytes().decode("utf-8").replace("\r\n", "\n")
    block = work[work.index("\n" + ROWS_HEADING):].strip("\n")
    head = git(root, "show", f"HEAD:{README}").decode("utf-8")
    if ROWS_HEADING in head:
        raise SystemExit("HEAD's README has the rows already")
    blob = (head.rstrip("\n") + "\n\n" + block + "\n").encode("utf-8")
    sha = git(root, "hash-object", "-w", "--stdin", data=blob).decode().strip()
    mode = git(root, "ls-files", "-s", "--", README).decode().split()[0]
    subprocess.run(["git", "update-index", "--cacheinfo", f"{mode},{sha},{README}"], cwd=root, check=True)
    print("staged HEAD's README plus this folder's rows", sha[:10])


def apply(text, edits, name):
    crlf = "\r\n" in text  # the working tree has CRLF; HEAD's blob, as git stores it, LF
    text = text.replace("\r\n", "\n")
    for old, new in edits:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f"{name}: {n} matches for {old[:70]!r}")
        text = text.replace(old, new)
    return text.replace("\n", "\r\n") if crlf else text


def git(root, *args, data=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=root, input=data, capture_output=True, check=True)
    return r.stdout


def main():
    root = Path(sys.argv[1])
    if "--stage-readme" in sys.argv[2:]:
        stage_readme(root)
        return
    stage = "--stage" in sys.argv[2:] or "--stage-only" in sys.argv[2:]
    for rel, edits in EDITS.items():
        path = root / rel
        if "--stage-only" not in sys.argv[2:]:  # the working tree already edited: stage alone
            path.write_bytes(apply(path.read_bytes().decode("utf-8"), edits, rel).encode("utf-8"))
            print("edited", rel)
        if stage:
            head = git(root, "show", f"HEAD:{rel}").decode("utf-8")
            blob = apply(head, edits, rel + " (HEAD)").encode("utf-8")
            sha = git(root, "hash-object", "-w", "--stdin", data=blob).decode().strip()
            mode = git(root, "ls-files", "-s", "--", rel).decode().split()[0]
            subprocess.run(["git", "update-index", "--cacheinfo", f"{mode},{sha},{rel}"], cwd=root, check=True)
            print("staged HEAD plus this edit for", rel, sha[:10])


if __name__ == "__main__":
    main()
