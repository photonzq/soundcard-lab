"""One-off edit of three checks that failed in plan Section 155.12's live runs for reasons of their own, as the user
asked them fixed:

- frontend/checks/all_pages_render_check.py counted ten page links in the header against the eleven it lists (LINKS,
  PAGES; the Correlation page among them): the count is now held to len(LINKS), and the docstring says eleven.
- frontend/checks/page_render_check.py held the header to ten links: now eleven.
- frontend/checks/preset_live_check.py matched the patterns ? and * against every input listed, ASIO drivers included,
  while the gateway looks for a preset's device among the ASIO drivers only for the mode "asio" and among the system's
  endpoints only for the others (load_audio in gateway/src/preset.cpp): with one endpoint and an ASIO driver listed the
  check loaded * and expected a note naming a second input that the gateway rightly never considered. The patterns
  are now matched against the inputs of the mode's kind, and a single input is said as such.

Argument: the repository root (the three files are edited in place), or with --file PATH KEY one file under KEY
(all_pages, page, preset), for a copy of HEAD's text.
"""
import sys
from pathlib import Path

EDITS = {
    "all_pages": ("frontend/checks/all_pages_render_check.py", [
        ("Then for each of the ten pages it checks that the page loads (HTTP 200),",
         "Then for each of the eleven pages it checks that the page loads (HTTP 200),"),
        ("that the header holds the ten page links with this page marked and its output indicator set,",
         "that the header holds the eleven page links with this page marked and its output indicator set,"),
        ('            check_number(f"{path}: header has the ten page links", hd["count"], 10, 0)',
         '            check_number(f"{path}: header has the eleven page links", hd["count"], len(LINKS), 0)'),
    ]),
    "page": ("frontend/checks/page_render_check.py", [
        ('        check("header: ten page links, this one marked, Stop to their right",\n'
         '              hdr["links"] == 10 and',
         '        check("header: eleven page links, this one marked, Stop to their right",\n'
         '              hdr["links"] == 11 and'),
    ]),
    "preset": ("frontend/checks/preset_live_check.py", [
        ('        names = [d["name"] for d in page.state["devices"]["inputs"]]\n'
         '        mode = a0["sections"]["audio_interface"]["input"]["mode"]\n',
         '        mode = a0["sections"]["audio_interface"]["input"]["mode"]\n'
         '        # The gateway looks for a preset\'s device among the ASIO drivers for the mode "asio" and among the '
         'system\'s\n'
         '        # endpoints for the others (load_audio in gateway/src/preset.cpp); the patterns are matched against '
         'those.\n'
         '        names = [d["name"] for d in page.state["devices"]["inputs"]\n'
         '                 if (d.get("backend", "system") == "asio") == (mode == "asio")]\n'),
        ('            print(f"  * not loaded: the first input listed, {star[0] if star else None!r}, is not the one in '
         'use "\n'
         '                  f"({len(star)} inputs)")',
         '            why = ("only one input of the mode\'s kind is listed" if len(star) <= 1 else\n'
         '                   f"the first input listed, {star[0]!r}, is not the one in use")\n'
         '            print(f"  * not loaded: {why} ({len(star)} inputs)")'),
    ]),
}


def edit(path, pairs):
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if t.count(a) != 1:
            sys.exit(f"{path}: not once ({t.count(a)}): {a[:70]}")
        t = t.replace(a, b)
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("edited", path)


def main():
    if sys.argv[1] == "--file":
        edit(sys.argv[2], EDITS[sys.argv[3]][1])
        return
    root = Path(sys.argv[1])
    for rel, pairs in EDITS.values():
        edit(root / rel, pairs)


if __name__ == "__main__":
    main()
