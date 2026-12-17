"""The line of the delay kept in a fixed room of two lines (render_align_panel.py showed one line cut before the time
it was taken): the style, the line's wording "Delay kept: ...", and the page check's reference with it. Run from the
repository's root."""
import pathlib


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path}: expected one {old[:70]!r}, found {n}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


edit("frontend/web/fra.css", [(
    '''/* The delay kept for stepped runs with one input (framework_plan.md, Section 89): one line, cut with an ellipsis (its
   title holds it whole), and the button that forgets it at the line's end. */
.fra-align-line { display: flex; align-items: center; gap: 6px; margin: 4px 0; }
.fra-align-line > span { flex: 1 1 auto; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.fra-align-line > button { flex: none; }
''',
    '''/* The delay kept for stepped runs with one input (framework_plan.md, Section 89): a fixed room of two lines, whichever
   its text, so that nothing below moves when a delay is kept or forgotten (its title holds the text whole), and the
   button that forgets it at the line's end. */
.fra-align-line { display: flex; align-items: flex-start; gap: 6px; margin: 4px 0; min-height: 32px; }
.fra-align-line > span { flex: 1 1 auto; min-width: 0; display: -webkit-box; -webkit-box-orient: vertical;
                         -webkit-line-clamp: 2; overflow: hidden; }
.fra-align-line > button { flex: none; }
''')])
edit("frontend/web/fra.js", [(
    '''        text = "Delay " + (Number.isFinite(a.ms) ?''',
    '''        text = "Delay kept: " + (Number.isFinite(a.ms) ?''')])
edit("frontend/checks/fra_page_check.js", [
    ('''                  `Delay 107.026 ms (5137.25 frames), quality 0.987, ${t}`);''',
     '''                  `Delay kept: 107.026 ms (5137.25 frames), quality 0.987, ${t}`);'''),
    ('''              $("align-text").textContent.startsWith("Delay 5140.50 frames, quality 0.500, ") &&''',
     '''              $("align-text").textContent.startsWith("Delay kept: 5140.50 frames, quality 0.500, ") &&'''),
])
edit("notes/framework/scripts_archive/fra_align_delay/render_align_panel.py", [(
    '''                      "Delay 107.026 ms (5137.25 frames), quality 0.987, 10:42:17")''',
    '''                      "Delay kept: 107.026 ms (5137.25 frames), quality 0.987, 10:42:17")''')])
