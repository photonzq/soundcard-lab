"""app.js: the headings' linear Top controls refreshed at each draw on the linear axis, so that while Auto holds the
box shows the top the draw just worked out (the render showed "–", the refresh having run before the first draw).
Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend" / "web" / "app.js"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
pairs = [
    ("""    if (staleSince) P.stale(staleText());
    P.frame(ax.unit, yUnit);
}""",
     """    if (staleSince) P.stale(staleText());
    P.frame(ax.unit, yUnit);
    if (lin) refreshSpectralScales();  // the heading's linear Top: Auto's top as just drawn (Section 96)
}"""),
    ("""    sgPinMark(P);
    drawColourBar(P);""",
     """    sgPinMark(P);
    drawColourBar(P);
    if (sg.scale && sg.scale.lin) refreshSpectralScales();  // the heading's linear Top, as the spectrum's"""),
]
for a, b in pairs:
    if s.count(a) != 1:
        sys.exit("not found once: " + a[:60])
    s = s.replace(a, b)
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("edited")
