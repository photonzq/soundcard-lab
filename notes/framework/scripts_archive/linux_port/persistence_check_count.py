"""persistence_render_check.py read the persistence's trace count from the scope's line (#scope-info), where the page
no longer writes it: since 3e4dfe2 (ui_audit.md, MAIN-3) the count "persistence of N traces" has a box of its own in
the heading, #scope-persist, and the scope's line says "triggered". The check now reads that box (found failing in the
Linux machine's run of all checks; it fails the same on Windows). Exact text replacement in the file's own line ends.
Run from the repository root:

    python notes/framework/scripts_archive/linux_port/persistence_check_count.py
"""
import sys

PATH = "frontend/checks/persistence_render_check.py"
OLD = ("        info = await cdp.js(\"document.getElementById('scope-info').textContent\")\n"
       "        PR.check(\"the scope's line counts the traces\", \"persistence of\" in info, info)\n")
NEW = ("        info = await cdp.js(\"document.getElementById('scope-persist').textContent\")\n"
       "        PR.check(\"the heading's persistence box counts the traces (#scope-persist, MAIN-3)\", \"persistence of\" in info, info)\n")


def main():
    t = open(PATH, encoding="utf-8", newline="").read()
    eol = "\r\n" if "\r\n" in t else "\n"
    old, new = OLD.replace("\n", eol), NEW.replace("\n", eol)
    if t.count(old) != 1:
        sys.exit(f"{t.count(old)} matches; nothing written")
    open(PATH, "w", encoding="utf-8", newline="").write(t.replace(old, new))
    print(f"{PATH}: 1 edit")


if __name__ == "__main__":
    main()
