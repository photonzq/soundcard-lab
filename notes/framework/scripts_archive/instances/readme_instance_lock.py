"""Adds the rows of plan Section 161's build (cases A and D1) after the row of readme_section_161.py in the index's
section for scripts_archive/instances/.

    python readme_instance_lock.py README

README is the index's path (the working file, or a copy of HEAD's text for the commit). The anchor must occur once.
"""
import sys

ANCHOR_START = "| `instances/readme_section_161.py` |"
ROWS = (
    "| `instances/edit_instance_lock.py` | Plan Section 161's cases A and D1 as the user chose them: the instance's lock "
    "in the platform layer (`plat_lock_take`, `plat_lock_held`, `plat_lock_taken_by`: flock on a file in /dev/shm on "
    "Linux, a named mutex and an event on Windows) and `engine_dir`; the engine's `plat_init` before the FFT wisdom, its "
    "claim and exit code 3; the launcher's test in `pick_instance`, its wait for its engine's lock before the gateway "
    "and its new pick on code 3; `platform_checks`' lock checks; the package checks' case of a second engine on an "
    "instance in use (Linux 13, Windows 11); interfaces.md Section 3. Arguments: the repository root, or `--file PATH "
    "KEY` for one file of a copy. | Historical |\n"
    "| `instances/build_target_private.cmd` | Builds one target, such as `platform_checks`, in a build folder that "
    "`build_package_private.cmd` made, with Visual Studio's environment. Arguments: the build folder and the target. | "
    "Reusable |\n"
    "| `instances/linux_lock_run.sh` | The change on the Linux test computer before its commit: the edit applied to an "
    "export, `build.sh --run-checks` in a scratch home, then the package built and `package_check_linux.py` run on a port "
    "of its own; nothing installed. Arguments: the work folder and the port. | Historical |\n"
    "| `instances/section_161_5.md` | The text of plan Sections 161.4 and 161.5 as inserted. | Historical |\n"
    "| `instances/plan_section_161_5.py` | Inserts Sections 161.4 and 161.5 after Section 161.3's recommendation. "
    "Argument: the plan's path. | Historical |\n"
    "| `instances/commit_instance_lock.py` | Commits the change and then the notes in two commits through a private "
    "index, as `instances/commit_section_161.py` does, the notes' commit behind `plan_numbers_check.py`. Arguments: "
    "`code` or `notes`, the repository root and the private index's path. | Historical |\n"
    "| `instances/readme_instance_lock.py` | These rows. Argument: this index's path. | Historical |\n"
)


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if "`instances/edit_instance_lock.py`" in t:
        sys.exit(f"{path}: the rows are there already")
    if t.count(ANCHOR_START) != 1:
        sys.exit(f"{path}: the anchor row occurs {t.count(ANCHOR_START)} times")
    start = t.index(ANCHOR_START)
    end = t.index("\n", start) + 1
    t = t[:end] + ROWS + t[end:]
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("rows added to", path)


if __name__ == "__main__":
    main()
