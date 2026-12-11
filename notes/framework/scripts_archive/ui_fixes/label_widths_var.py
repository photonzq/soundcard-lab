"""One-off: the same labels in Segoe UI Variable at weight 400 and optical size 14 (Windows 11's text font), 14 px,
advance widths without kerning. Prints only."""
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
f = TTFont(r"C:/Windows/Fonts/SegUIVar.ttf")
axes = {a.axisTag: (a.minValue, a.defaultValue, a.maxValue) for a in f["fvar"].axes}
print("axes", axes)
loc = {"wght": 400}
if "opsz" in axes:
    loc["opsz"] = min(max(14, axes["opsz"][0]), axes["opsz"][2])
for tag in ("GPOS", "GSUB", "GDEF"):
    if tag in f:
        del f[tag]
g = instancer.instantiateVariableFont(f, loc)
cmap, hmtx, upm = g.getBestCmap(), g["hmtx"].metrics, g["head"].unitsPerEm
for t in ["Upper tone, start (Hz)", "Upper tone, from (Hz)", "Lower tone, start (Hz)", "Lower tone, from (Hz)",
          "Phase relative to peak", "Taper per edge (ms)", "Upper tone start (Hz)", "Upper tone from (Hz)", "Start, upper tone (Hz)", "Upper tone at start (Hz)"]:
    print(f"{t!r:28} {sum(hmtx[cmap[ord(c)]][0] for c in t) * 14 / upm:6.1f} px")
