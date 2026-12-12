"""Files page: the recordings' and snapshots' tables in a fixed layout within their panel, a long name cut with an
ellipsis and shown whole on hover (the user's choice, ui_audit.md, LAY-9; interfaces.md, Section 9.6): the name takes
the room left, the streams or files half the table (wrapped: they hold their export links), Size 11 characters of the
monospaced font (6.5em), the links 9em. Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, o[:60]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("frontend/web/files.css", [
("""/* The Files page's names (recordings, snapshots) are never broken at their hyphens (usability review 4.4). */
#rec-files td:first-child, #snap-files td:first-child { white-space: nowrap; }
/* The Files page's tables keep their columns while a recording grows (ui_audit.md, FIL-7): the Size column at least
   eleven characters of the monospaced font ("12345.6 MB"), the action cells (Zip, Delete) in the text font, on one
   line, at the right. */
#rec-files td.num, #snap-files td.num { width: 11ch; }
#rec-files td.act, #snap-files td.act { text-align: right; white-space: nowrap; }""",
"""/* The Files page's tables in a fixed layout within their panel (ui_audit.md, FIL-7, LAY-9): the columns of the
   colgroup that files.js writes, the name taking the room left, the streams or files half the table (wrapped: they
   hold their export links), Size eleven characters of the monospaced font ("12345.6 MB", 6.5em), the actions (Zip,
   Delete) 9em, on one line, at the right. A name is never broken at its hyphens (usability review 4.4); a name longer
   than its column is cut with an ellipsis and shown whole on hover (the user's choice, LAY-9; interfaces.md,
   Section 9.6). */
#rec-files, #snap-files { table-layout: fixed; }
#rec-files col.f-what, #snap-files col.f-what { width: 50%; }
#rec-files col.f-size, #snap-files col.f-size { width: 6.5em; }
#rec-files col.f-act, #snap-files col.f-act { width: 9em; }
#rec-files td:first-child, #snap-files td:first-child { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
#rec-files td.num, #snap-files td.num { white-space: nowrap; overflow: hidden; }
#rec-files td.act, #snap-files td.act { text-align: right; white-space: nowrap; }"""),
])
COLS = '<colgroup><col><col class=\\"f-what\\"><col class=\\"f-size\\"><col class=\\"f-act\\"></colgroup>'
patch("frontend/web/files.js", [
("""    rebuild($("rec-files"), recs.length ? "<tr><th>Recording</th>""",
 f"""    rebuild($("rec-files"), recs.length ? "{COLS}<tr><th>Recording</th>"""),
("""    rebuild($("snap-files"), snaps.length ? "<tr><th>Snapshot</th>""",
 f"""    rebuild($("snap-files"), snaps.length ? "{COLS}<tr><th>Snapshot</th>"""),
])
