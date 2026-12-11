"""interfaces.md Section 9 and its references after the fallback fonts of ui_audit.md (decision 3, SHR-7, SHR-8, SHR-10)
were shipped: the text stack with "SCM Text" (Selawik), the icon stack with "SCM Icons", the measurements, the
references [U11] and [U12]. A changed paragraph is wrapped again at 120 characters. Argument: the repository root.
"""
import re
import sys
import textwrap

PATH = sys.argv[1] + "/notes/framework/interfaces.md"

OLD_TEXT = ("The page uses the Windows system font: Segoe UI Variable is the system font of Windows [U5], so the font list is "
            "`\"Segoe UI Variable Text\", \"Segoe UI\", system-ui, sans-serif`.")
NEW_TEXT = (
    "The page uses the Windows system font: Segoe UI Variable is the system font of Windows [U5], so the font list is "
    "`\"Segoe UI Variable Text\", \"Segoe UI\", \"SCM Text\", system-ui, sans-serif`, the variable `--sans` of "
    "`style.css`, which the Impedance page's schematic also takes. \"SCM Text\" is Selawik, Microsoft's open "
    "replacement for Segoe UI [U11], for systems without the Segoe fonts: the release's WOFF2 files of the regular, "
    "semibold and bold weights, unchanged, in `frontend/web/fonts/` with the licence beside them. Its "
    "`unicode-range` is Selawik's character map, all of which Segoe UI and Segoe UI Variable hold, so Windows never "
    "fetches it, and `font-display: block` keeps the text from being drawn first in another font. Over the text the "
    "ten pages show at first (10 611 characters, 528 labels), against Segoe UI Variable at optical size 14 with "
    "tabular figures and its kerning (Selawik has none), Selawik's regular is 0.32 % wider, its bold 0.25 % and its "
    "semibold 1.71 %, which is therefore drawn at 98.31 % (`size-adjust`); one label in twenty is still wider by "
    "1.3 % (regular) or 1.1 % (semibold) or more, at most 4.8 %. Selawik's digits are tabular without a `tnum` "
    "feature. The metric overrides give it Segoe UI's ascent and descent, 2210 and 514 units of 2048 (Selawik's own "
    "are 2027 and 431), and no line gap. Characters outside Selawik's map, among them the Greek letters and U+2212, "
    "come from the system's font. The figures come from `scripts_archive/ui_fixes/font_widths.py`. The icon glyphs "
    "take `\"Segoe Fluent Icons\", \"Segoe MDL2 Assets\", \"SCM Icons\"` (`--icons`): \"SCM Icons\" "
    "(`fonts/scm-icons.woff2`) holds the nine code points the pages use, each with the outline of a Fluent UI System "
    "Icons icon [U12] in the 16 px regular style: Info U+E946 (`info`), Mute U+E74F (`speaker_mute`), Volume U+E767 "
    "(`speaker_2`), Microphone U+E720 (`mic`), ChromeMinimize U+E921 (`line_horizontal_1`), ChromeMaximize U+E922 "
    "(`square`), ChromeRestore U+E923 (`square_multiple`), ChromeClose U+E8BB (`dismiss`) and Setting U+E713 "
    "(`settings`), with the Segoe icon fonts' metrics (2048 units per em, every advance 2048, ascent 2048, descent 0), "
    "built by `frontend/tools/make_icon_font.py`; its `unicode-range` is those nine. The gateway serves `fonts/` with "
    "`Cache-Control: max-age=86400`.")

LITERAL = [
    ("of the Windows icon font, `\"Segoe Fluent Icons\", \"Segoe MDL2 Assets\"`, at 10 px; no colour of their own | "
     "Microsoft, Segoe Fluent Icons font [U9] |",
     "of the Windows icon font, `\"Segoe Fluent Icons\", \"Segoe MDL2 Assets\", \"SCM Icons\"` (`--icons`), at 10 px; "
     "no colour of their own | Microsoft, Segoe Fluent Icons font [U9]; Fluent UI System Icons [U12] |"),
    ("Info glyph (U+E946) of the Windows icon font, Segoe Fluent Icons or Segoe MDL2\n   Assets, as the plot",
     "Info glyph (U+E946) of the Windows icon font, Segoe Fluent Icons or Segoe MDL2\n   Assets (or SCM Icons where "
     "neither is installed), as the plot"),
]

REFS_AFTER = "https://github.com/microsoft/microsoft-ui-xaml/blob/43873f24f230a3825ce324b708fd7f32acdfd5ea/controls/dev/CommonStyles/HyperlinkButton_themeresources.xaml"
REFS = [
    ("- [U11] Microsoft, Selawik 1.01: the release's `selawk.woff2`, `selawksb.woff2` and `selawkb.woff2` "
     "(`Selawik_Release.zip`, tag 1.01, published 2015-12-08), shipped unchanged, and `LICENSE.txt` at commit "
     "`89362e84731d1f5777fa078fd4d5ebbd339e4378`: SIL Open Font License 1.1, copyright 2015 Microsoft Corporation, "
     "with Reserved Font Name Selawik."),
    "  https://github.com/microsoft/Selawik/releases/tag/1.01",
    "  https://github.com/microsoft/Selawik/blob/89362e84731d1f5777fa078fd4d5ebbd339e4378/LICENSE.txt",
    ("- [U12] Microsoft, Fluent UI System Icons: `assets/Info/SVG/ic_fluent_info_16_regular.svg` and the files of the "
     "same style of `Speaker Mute`, `Speaker 2`, `Mic`, `Line Horizontal 1`, `Square`, `Square Multiple`, `Dismiss` "
     "and `Settings`, and `LICENSE` (MIT, copyright 2020 Microsoft Corporation), at commit "
     "`e4d15eae757a9b04c9b22186c0b1806f7a7134cc` (the repository has no releases)."),
    "  https://github.com/microsoft/fluentui-system-icons/tree/e4d15eae757a9b04c9b22186c0b1806f7a7134cc/assets",
]


def main():
    with open(PATH, encoding="utf-8", newline="") as f:
        src = f.read()
    eol = "\r\n" if "\r\n" in src else "\n"
    for old, new in LITERAL:
        old, new = old.replace("\n", eol), new.replace("\n", eol)
        if src.count(old) != 1:
            sys.exit("not found once: " + old[:60])
        src = src.replace(old, new)
    lines = src.split(eol)
    # the Section 9 paragraph that starts with the font sentence
    k = [i for i, l in enumerate(lines) if l.startswith("The page uses the Windows system font:")]
    if len(k) != 1:
        sys.exit("the font paragraph not found once")
    s = k[0]
    e = s
    while e < len(lines) and lines[e].strip():
        e += 1
    joined = " ".join(l.strip() for l in lines[s:e])
    pat = re.compile(r"\s+".join(re.escape(w) for w in OLD_TEXT.split()))
    if len(pat.findall(joined)) != 1:
        sys.exit("the font sentence not found once")
    joined = pat.sub(lambda m: NEW_TEXT, joined)
    lines[s:e] = textwrap.wrap(joined, width=120, break_long_words=False, break_on_hyphens=False)
    r = [i for i, l in enumerate(lines) if l.strip() == REFS_AFTER]
    if len(r) != 1:
        sys.exit("reference [U10] not found once")
    out = []
    for ref in REFS:
        if ref.startswith("- "):
            out += textwrap.wrap(ref, width=120, subsequent_indent="  ", break_long_words=False,
                                 break_on_hyphens=False)
        else:
            out.append(ref)
    lines[r[0] + 1:r[0] + 1] = out
    with open(PATH, "w", encoding="utf-8", newline="") as f:
        f.write(eol.join(lines))


if __name__ == "__main__":
    main()
