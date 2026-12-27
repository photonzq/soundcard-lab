"""Appends the index's section for scripts_archive/norm_wav/ (a stream's normalized copy, plan Section 164.4) at the end
of scripts_archive/README.md.

    python readme_norm_wav.py README

README is the index's path (the working file, or a copy of HEAD's text for the commit). The section must not be there.
"""
import sys

SECTION = """
## A stream's normalized copy kept with its recording (`norm_wav/`, plan Section 164.4)

| Script | What it did | Status |
|---|---|---|
| `norm_wav/edit_norm_wav.py` | The normalized copy as the user chose it: the suffix `.norm.wav` among a recording's files and `rec_normalize` (one gain to a peak of -1 dBFS, 24-bit PCM in WAV or RF64, the gain in a LIST INFO comment) and `rec_norm_note` in `record_files.h/.cpp`; the `files` action `normalize` and the listing's `norm` fields in `record_web.h/.cpp` and `files.cpp`; Normalize, its progress and its link in `files.js` and `files.html`; their checks in `files_page_check.js`. Arguments: the repository root and, optionally, keys, or `--file PATH KEY` for one key of one file. | Historical |
| `norm_wav/edit_interfaces_norm.py` | interfaces.md for the copy: Section 15.5's files of a recording, the `files` message's action `normalize`, and the listing's `norm`, `norm_note`, `norm_making` and `norm_done`. Argument: the note's path. | Historical |
| `norm_wav/windows_norm_run.ps1` | The copy built on Windows before its commit: an export of HEAD with the changed files laid over it, the package built in a folder of its own (`instances/build_package_private.cmd`), then `norm_wav_check` and `files_check` built and run; logs in the work folder. Arguments: the repository, a work folder without spaces and the changed files. | Reusable |
| `norm_wav/linux_norm_run.sh` | The same on the Linux test computer: `build.sh --run-checks` in an export with the changed files laid over it, with a scratch HOME. Argument: the work folder. | Reusable |
| `norm_wav/commit_section_164.py` | Commits plan Section 164 and its references [M24]-[M27] as they stood in the working copy, at the user's word, leaving another session's uncommitted Section 165 and its references out. Arguments: the repository root and the private index's path. | Historical |
| `norm_wav/edit_plan_164_4.py` | Plan Section 164.4: the user's direction and choices for the copy, its design and what was built, with its checks; no numbered item. Arguments: the plan's path, the code's commit and the checks' results. | Historical |
| `norm_wav/commit_norm_wav.py` | Commits the code with its checks and interfaces.md, then the plan's 164.4, the scripts and these rows, each shared file built from HEAD's text by this work's scripts, as `webgl_review/commit_correctness_fixes.py` does. Arguments: `code` or `notes` (with the code's commit and the results), the repository root and the private index's path. | Historical |
| `norm_wav/readme_norm_wav.py` | These rows. Argument: this index's path. | Historical |
"""


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if "(`norm_wav/`," in t:
        sys.exit(f"{path}: the section is there already")
    t = t.rstrip("\n") + "\n" + SECTION
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("appended to", path)


if __name__ == "__main__":
    main()
