"""X-Y window (frontend/web/xy.js): one owner for the side panel's message line. The hello (once a second) wrote the
main page's state there and every draw cleared it for the units note, so that a closed main page made the line blink.
Both notes are kept apart and showNote writes the main page's state first. Run from the repository root.

    python edit_xy_message_owner.py"""
from pathlib import Path

p = Path("frontend/web/xy.js")
raw = p.read_bytes().decode()
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def sub(old, new):
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new)


sub('''let hoverAt = null;         // the pointer over the plot area, CSS pixels from the canvas's left and top
''', '''let hoverAt = null;         // the pointer over the plot area, CSS pixels from the canvas's left and top
let openerNote = "";        // the side panel's message about the main page (hello), shown before unitsNote
let unitsNote = "";         // its message about equal scales the units do not allow (draw)
''')
sub('''function say(id, text) {
    const el = $(id);
    if (el.textContent !== text) el.textContent = text;
}
''', '''function say(id, text) {
    const el = $(id);
    if (el.textContent !== text) el.textContent = text;
}

// The side panel's one message line: the main page's state first, since without it no new trace comes.
function showNote() {
    say("xy-message", openerNote || unitsNote);
}
''')
sub('''        drawn = null;
        say("xy-cursor", "");
    };''', '''        drawn = null;
        say("xy-cursor", "");
        unitsNote = "";
        showNote();
    };''')
sub('''    say("xy-message", home.unitsDiffer ? "Equal scales need one unit on both axes; these axes keep their own." : "");
''', '''    unitsNote = home.unitsDiffer ? "Equal scales need one unit on both axes; these axes keep their own." : "";
    showNote();
''')
sub('''function hello() {
    if (window.opener && !window.opener.closed) {
        try { window.opener.postMessage({type: "scm-xy-hello"}, location.origin); } catch (_) { /* opener gone */ }
    } else if (trace || !window.opener) {
        say("xy-message", window.opener === null ? "This window was not opened from the main page: open it from the " +
            "main page's scope (its X–Y button)." : "The main page is closed: no new traces come.");
    }
''', '''function hello() {
    if (window.opener && !window.opener.closed) {
        openerNote = "";
        try { window.opener.postMessage({type: "scm-xy-hello"}, location.origin); } catch (_) { /* opener gone */ }
    } else {
        openerNote = window.opener ? "The main page is closed: no new traces come." :
            "This window was not opened from the main page: open it from the main page's scope (its X–Y button).";
    }
    showNote();
''')
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode())
print(f"patched {p}")
