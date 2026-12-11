"""One-off: advance widths at 14 px (no kerning) of a few labels in Segoe UI (Windows) and Selawik (the pages'
"SCM Text" fallback, frontend/web/fonts), to compare with the label columns. Prints only."""
import sys
from pathlib import Path
from fontTools.ttLib import TTFont

FONTS = Path(r"C:/Windows/Fonts")
WEB = Path(sys.argv[1])
LABELS = ["Upper tone, start (Hz)", "Lower tone, start (Hz)", "Upper tone, from (Hz)", "Lower tone, from (Hz)",
          "Phase relative to peak", "Taper per edge (ms)", "Rates differ: output 44100 Hz, input 48000 Hz."]


def width(font, text, px):
    cmap = font.getBestCmap()
    hmtx = font["hmtx"].metrics
    upm = font["head"].unitsPerEm
    return sum(hmtx[cmap[ord(ch)]][0] for ch in text) * px / upm


fonts = {"Segoe UI": TTFont(FONTS / "segoeui.ttf")}
for f in sorted((WEB / "fonts").glob("*")):
    if f.suffix.lower() in (".woff2", ".ttf") and "selaw" in f.name.lower() and "b" not in f.stem.lower()[-2:]:
        try:
            fonts[f"Selawik ({f.name})"] = TTFont(f)
        except Exception as e:  # noqa: BLE001
            print("cannot read", f, e)
for text in LABELS:
    print(f"{text!r:52} " + ", ".join(f"{name} {width(font, text, 14):6.1f} px" for name, font in fonts.items()))
