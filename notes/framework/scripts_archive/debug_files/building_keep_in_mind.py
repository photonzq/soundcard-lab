"""BUILDING.md, "A package to redistribute": the debug files' paragraph ends with a note of its own, as the user asked,
that the Windows PDB files hold the build computer's source folders (the user's name among them), and so do the crash
reports read with them; and the archive index's row. Each edit is made on HEAD's text and must match once; a file
whose working copy differs from HEAD is not touched. Run from the repository root.
"""
import subprocess
import sys
from pathlib import Path

EDITS = {
    "BUILDING.md": [
        ("release that is handed out, not in it; the Linux ones name the sources as `/src`, the PDB files keep the build\n"
         "computer's folders (`notes/framework/framework_plan.md`, Section 43.3).\n",
         "release that is handed out, not in it (`notes/framework/framework_plan.md`, Section 43.3).\n"
         "\n"
         "**Keep in mind:** the Windows PDB files contain the build computer's source folders, with the name of the user\n"
         "who built them (`C:\\Users\\<name>\\...`), and so do the crash reports read with them, which print each frame's\n"
         "source file. Keep them private, or build the ones that are handed out where those folder names may be seen. The\n"
         "Linux debug files name the sources only as `/src`, the build folder as `/build` and the home folder as `~`.\n"),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("| `debug_files/debug_files_notes.py` | Section 43.3, item 5, Section 43.4 and Table 84 as built, and these "
         "rows. Run from the repository root. | Historical |\n",
         "| `debug_files/debug_files_notes.py` | Section 43.3, item 5, Section 43.4 and Table 84 as built, and these "
         "rows. Run from the repository root. | Historical |\n"
         "| `debug_files/building_keep_in_mind.py` | BUILDING.md's note that the Windows PDB files hold the build "
         "computer's source folders, and this row. Run from the repository root. | Historical |\n"),
    ],
}


def main():
    new = {}
    for path, edits in EDITS.items():
        head = subprocess.run(["git", "--no-optional-locks", "show", f"HEAD:{path}"], capture_output=True,
                              check=True).stdout.decode("utf-8").replace("\r\n", "\n")
        work = Path(path).read_bytes()
        if b"\x00" in work or work.decode("utf-8").replace("\r\n", "\n") != head:
            sys.exit(f"{path}: the working file differs from HEAD; nothing written")
        text = head
        for old, rep in edits:
            n = text.count(old)
            if n != 1:
                sys.exit(f"{path}: {n} matches for {old[:70]!r}; nothing written")
            text = text.replace(old, rep)
        new[path] = (text, b"\r\n" in work)
    for path, (text, crlf) in new.items():
        Path(path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("written", path)


if __name__ == "__main__":
    main()
