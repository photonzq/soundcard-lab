"""The movable separators between the plots and the side bars (interfaces.md, Section 9.5): splitter.js loaded on every
page before header.js, and its rules in style.css. Run from the repository's root."""
from pathlib import Path

WEB = Path("frontend/web")
for html in sorted(WEB.glob("*.html")):
    raw = html.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
    tag = '<script src="/static/header.js"></script>'
    if tag not in s or "splitter.js" in s:
        continue
    assert s.count(tag) == 1, html
    s = s.replace(tag, '<script src="/static/splitter.js"></script>\n' + tag)
    html.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", html)

css = WEB / "style.css"
raw = css.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
anchor = """aside {
    width: 320px;
    flex: none;
    display: flex;
    flex-direction: column;
    gap: 6px;
    overflow-y: auto;
    scrollbar-gutter: stable;
}
"""
assert s.count(anchor) == 1
rules = """
/* The movable separator between the plots and a side bar (splitter.js; interfaces.md, Section 9.5): it lies in the 6 px
   gap of the row (its negative margins give the gap back), shows the resize cursor, and a 2 px line in the accent
   colour while it is hovered or has the keyboard's focus. While it is dragged only the guide line moves; the side bar
   takes its width when the button is released. */
.splitter {
    flex: none;
    width: 6px;
    margin: 0 -6px;
    position: relative;
    cursor: col-resize;
    touch-action: none;
    outline: none;
}
.splitter::after {
    content: "";
    position: absolute;
    top: 0;
    bottom: 0;
    left: 2px;
    width: 2px;
}
.splitter:hover::after, .splitter:focus-visible::after { background: var(--accent-dark1); }
.splitter-guide {
    position: fixed;
    width: 2px;
    background: var(--accent-dark1);
    pointer-events: none;
    z-index: 1000;
}
body.splitter-dragging { cursor: col-resize; user-select: none; }
"""
s = s.replace(anchor, anchor + rules)
css.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", css)
