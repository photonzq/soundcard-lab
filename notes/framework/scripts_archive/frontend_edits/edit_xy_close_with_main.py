"""X-Y window (frontend/web/xy.js): the window closes with the main page, as the design chosen says (framework_plan.md,
Section 76). At its hello, once a second, a main page that is closed (window.opener.closed) makes the window close
itself; a browser may close a window a page opened. A reload of the main page does not close it: the opener stays the
same tab, not closed, and the reloaded page takes the hellos up again. The message "The main page is closed" stays for
a browser that keeps the window open. Run from the repository root.

    python edit_xy_close_with_main.py"""
from pathlib import Path

p = Path("frontend/web/xy.js")
raw = p.read_bytes().decode()
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
for old, new in [
    ('''    } else {
        openerNote = window.opener ? "The main page is closed: no new traces come." :''',
     '''    } else {
        // the main page is closed (not reloaded: a reload keeps the opener open): this window closes with it, and
        // the message stays where the browser keeps the window open
        if (window.opener) window.close();
        openerNote = window.opener ? "The main page is closed: no new traces come." :'''),
    ('''// open. It says hello to its opener once a second; the main page forwards traces while the hellos come.''',
     '''// open. It says hello to its opener once a second; the main page forwards traces while the hellos come. It closes
// with the main page, and stays open across a reload of it.'''),
]:
    assert s.count(old) == 1, old
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode())
print(f"patched {p}")
