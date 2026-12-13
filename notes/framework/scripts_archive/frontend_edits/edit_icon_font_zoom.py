"""The fallback icon font gains Zoom (U+E71E), Undo (U+E7A7) and Home (U+E80F) for the zoom buttons of the plots
(interfaces.md, Section 9.8): make_icon_font.py's lists, style.css's unicode-range and comment, interfaces.md Section 9
and the README's tools row say twelve code points."""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new, count in pairs:
        assert s.count(old) == count, (rel, old[:70], s.count(old))
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, "edited")


edit("frontend/tools/make_icon_font.py", [
    ("It holds the nine private-use code points", "It holds the twelve private-use code points", 1),
    ("The argument is a folder holding the nine SVG files", "The argument is a folder holding the twelve SVG files", 1),
    ("<folder with the nine SVGs and LICENSE>", "<folder with the twelve SVGs and LICENSE>", 1),
    ('help="folder with the nine Fluent SVGs', 'help="folder with the twelve Fluent SVGs', 1),
    ('''    (0xE946, "Info", "ic_fluent_info_16_regular.svg"),
)''', '''    (0xE946, "Info", "ic_fluent_info_16_regular.svg"),
    # the zoom buttons of the plots (interfaces.md, Section 9.8)
    (0xE71E, "Zoom", "ic_fluent_search_16_regular.svg"),
    (0xE7A7, "Undo", "ic_fluent_arrow_undo_16_regular.svg"),
    (0xE80F, "Home", "ic_fluent_home_16_regular.svg"),
)''', 1),
    ('''    0xE946: (0, 128, 1920, 2048),
}''', '''    0xE946: (0, 128, 1920, 2048),
    0xE71E: (128, 128, 1920, 1920),
    0xE7A7: (256, 0, 1920, 2048),
    0xE80F: (128, 128, 1920, 2046),
}''', 1),
])

edit("frontend/web/style.css", [
    ('''where neither is installed, "SCM Icons" from fonts/: the nine code points the pages use''',
     '''where neither is installed, "SCM Icons" from fonts/: the twelve code points the pages use''', 1),
    ("Its unicode-range is those nine,", "Its unicode-range is those twelve,", 1),
    ("    unicode-range: U+E713, U+E720, U+E74F, U+E767, U+E8BB, U+E921-E923, U+E946;",
     "    unicode-range: U+E713, U+E71E, U+E720, U+E74F, U+E767, U+E7A7, U+E80F, U+E8BB, U+E921-E923, U+E946;", 1),
])

edit("notes/framework/interfaces.md", [
    ('''Icons", "Segoe MDL2 Assets", "SCM Icons"` (`--icons`): "SCM Icons" (`fonts/scm-icons.woff2`) holds the nine code points''',
     '''Icons", "Segoe MDL2 Assets", "SCM Icons"` (`--icons`): "SCM Icons" (`fonts/scm-icons.woff2`) holds the twelve code points''', 1),
    ('''ChromeClose U+E8BB (`dismiss`) and Setting U+E713 (`settings`), with the Segoe icon fonts' metrics''',
     '''ChromeClose U+E8BB (`dismiss`), Setting U+E713 (`settings`), and for the zoom of the plots (Section 9.8) Zoom U+E71E
(`search`), Undo U+E7A7 (`arrow_undo`) and Home U+E80F (`home`), with the Segoe icon fonts' metrics''', 1),
    ('''built by `frontend/tools/make_icon_font.py`; its `unicode-range` is those
nine.''', '''built by `frontend/tools/make_icon_font.py`; its `unicode-range` is those
twelve.''', 1),
])
edit("frontend/README.md", [
    ("from nine SVGs of Fluent UI System Icons", "from twelve SVGs of Fluent UI System Icons", 1),
])
