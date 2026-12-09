"""Compact information buttons: the Info glyph alone, without the button frame, about 14 px square
(frontend/web/style.css). Argument: the repository root."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "frontend" / "web" / "style.css"
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
old = """/* Information icons (interfaces.md, Section 9.3): a button showing the Info glyph (U+E946) of the
   same icon font, and its bubble, the browser's popover with its default frame and colours.
   header.js places the bubble at the icon. Its text is the small text of the type ramp, in
   the normal weight and wrapping also where it sits inside a heading or a one-line plot heading. */
button.info {
    font-family: "Segoe Fluent Icons", "Segoe MDL2 Assets";
    font-size: 12px;
    font-weight: normal;
    line-height: 16px;
    min-width: 24px;
    margin-left: 4px;
    vertical-align: baseline;
}
"""
new = """/* Information icons (interfaces.md, Section 9.3): the Info glyph (U+E946) of the same icon font as a compact button
   without a frame, about 14 px square, in the secondary text colour and the accent colour under the pointer; the
   keyboard focus ring stays. Its bubble is the browser's popover with its default frame and colours. header.js places
   the bubble at the icon. Its text is the small text of the type ramp, in the normal weight and wrapping also where it
   sits inside a heading or a one-line plot heading. */
button.info {
    font-family: "Segoe Fluent Icons", "Segoe MDL2 Assets";
    font-size: 12px;
    font-weight: normal;
    line-height: 12px;
    min-width: 0;
    padding: 1px;
    border: none;
    background: transparent;
    color: var(--text2);
    margin-left: 3px;
    vertical-align: -1px;
    cursor: help;
}

button.info:enabled:hover, button.info:enabled:active {
    background: transparent;
    color: var(--accent-dark2, #385C9E);
}

button.info:focus-visible {
    outline-offset: 1px;
}
"""
if s.count(old) != 1:
    raise SystemExit("the info button rule has changed: stop")
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("style updated; CRLF" if crlf else "style updated; LF")
