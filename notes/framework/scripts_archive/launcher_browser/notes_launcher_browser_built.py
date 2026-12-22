"""Plan Section 141.5: the user's choice (case A, the launcher's own environment, without a new flag) as built, and
the archive README's rows. Each edit of a shared file is a function of its text, so that
commit_launcher_browser_built.py applies the same edits to the committed versions; the working files get them right
before the commit. The checks' figures are filled in from the Linux run's logs by the commit's caller (CHECKS below).

Run:  python notes_launcher_browser_built.py --preview OUT.md   (the subsection alone, for the checks)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import bullets, wrap  # noqa: E402

HEAD = "### 141.5 The user chose case A without a new flag: the page opens only where the launcher has a display"

S_A = (
    "The user chose case A, the launcher's own environment, and no new flag. As built in `launcher/launcher.cpp` "
    "(`open_browser`, Linux only):"
)

ITEMS = [
    "The launcher runs `xdg-open` only when `DISPLAY` or `WAYLAND_DISPLAY` is set and not empty. Otherwise it runs "
    "nothing and prints, before its Page line, \"No desktop session here (neither DISPLAY nor WAYLAND_DISPLAY is set): "
    "open http://127.0.0.1:8765/ in a browser.\", the words of `start.sh` with the page's address.",
    "When a display is named but no `xdg-open` lies on `PATH`, it says \"xdg-open was not found (package xdg-utils), "
    "so the page is not opened: open <address> in a browser.\" Before, the child's `execlp` failed silently.",
    "The `xdg-open` it starts gets `/dev/null` as its input as well as its output, so that a browser in text mode "
    "cannot take the terminal's input.",
    "The usage text says on Linux that the page is opened only in a desktop session and that the address is printed "
    "elsewhere; the Windows text and the Windows launcher are unchanged. `packaging/README-linux.txt` (Starting) says "
    "what happens over SSH, by cron or as a service.",
]

CHECKS = (
    "`packaging/package_check_linux.py` gained runs 7 to 9, each started without `--no-browser` and with a stand-in "
    "`xdg-open` first on `PATH` that only writes its arguments to a file, so that no browser opens: with "
    "`WAYLAND_DISPLAY` set the stand-in gets the page's address; with neither variable it is not called and the line "
    "above is printed; with `WAYLAND_DISPLAY` set but no `xdg-open` on `PATH` the launcher says so. Each run then ends "
    "with Shut down in the pages' Settings, and nothing of the package is left running. On the Linux test computer the "
    "package built from main with these files ({warnings}), and its check passed {passed} of {total} "
    "(`scripts_archive/launcher_browser/linux_check_run.sh`). Nothing was tried on a real desktop: the Linux test "
    "computer's desktop session has no shell running (Section 141.2)."
)


def subsection(checks):
    return "\n\n".join([HEAD, wrap(S_A), bullets(ITEMS), wrap(checks)])


def edit_plan_with(checks):
    def edit(text):
        assert "\n### 141.5" not in text, "Subsection 141.5 is already in the plan"
        start = text.index("\n### 141.4 The cases for the user\n")
        nxt = text.find("\n## 142.", start)
        block = "\n" + subsection(checks) + "\n"
        if nxt < 0:
            return text.rstrip("\n") + "\n" + block
        return text[:nxt].rstrip("\n") + "\n" + block + text[nxt:]
    return edit


ROWS = [
    "| `launcher_browser/linux_check_run.sh` | On the Linux test computer: the package built from an export of main "
    "with this change's files laid over it, and `packaging/package_check_linux.py` on it (runs 7 to 9: the page "
    "opened only in a desktop session); nothing installed. Argument: the work folder. | The work folder's `logs/` |",
    "| `launcher_browser/notes_launcher_browser_built.py` | Plan Section 141.5 (the user's choice as built, the "
    "checks) and these rows; each edit a function of the text. `--preview OUT.md` writes the subsection alone. | "
    "Historical |",
    "| `launcher_browser/commit_launcher_browser_built.py` | The commit of the launcher's change, the README, the "
    "package check, Section 141.5 and these scripts through a temporary index: the code files from the working files "
    "(refused if main's versions changed since the change began), the plan and this README as main's versions with "
    "these edits alone. | Historical |",
]

AFTER = "| `launcher_browser/commit_launcher_browser.py` |"


def edit_readme(text):
    assert "launcher_browser/linux_check_run.sh" not in text
    i = text.index(AFTER)
    j = text.index("\n", i)
    return text[:j + 1] + "\n".join(ROWS) + "\n" + text[j + 1:]


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        demo = CHECKS.format(warnings="no compiler warning", passed="N", total="N")
        Path(sys.argv[2]).write_text(subsection(demo) + "\n", encoding="utf-8", newline="\n")
        print("preview written")
    else:
        print(__doc__)
