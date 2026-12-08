"""Writes frontend/web/colormaps.js: the spectrogram's colour maps, 256 RGB entries each (values from 0 to 1), copied
from matplotlib's lib/matplotlib/_cm_listed.py of the installed matplotlib, unchanged. The page converts each value
to 8 bits as round(255 v). Sources of the maps (notes/framework/interfaces.md, Section 9):

- viridis, magma, inferno: N. J. Smith and S. van der Walt (viridis also E. Firing), released under CC0
  (github.com/BIDS/colormap, LICENSE.txt and colormaps.py).
- cividis: J. R. Nunez, C. R. Anderton, R. S. Renslow, PLOS ONE 13(7): e0199239 (2018),
  doi:10.1371/journal.pone.0199239, released under CC0; derived from viridis.

    python frontend/tools/make_colormaps.py"""
from pathlib import Path

import matplotlib
from matplotlib import _cm_listed

MAPS = ("viridis", "magma", "inferno", "cividis")
OUT = Path(__file__).resolve().parents[1] / "web" / "colormaps.js"


def main():
    lines = [
        "// The spectrogram's colour maps: 256 RGB entries each, values from 0 to 1, copied unchanged from",
        f"// matplotlib {matplotlib.__version__}, lib/matplotlib/_cm_listed.py, by frontend/tools/make_colormaps.py.",
        "// viridis, magma, inferno: N. J. Smith and S. van der Walt (viridis also E. Firing), CC0",
        "// (github.com/BIDS/colormap). cividis: J. R. Nunez, C. R. Anderton, R. S. Renslow, PLOS ONE 13(7):",
        "// e0199239 (2018), doi:10.1371/journal.pone.0199239, CC0. Sources: notes/framework/interfaces.md, Section 9.",
        '"use strict";',
        "const COLORMAPS = {",
    ]
    for name in MAPS:
        data = getattr(_cm_listed, f"_{name}_data")
        assert len(data) == 256, name
        rows = ",".join("[" + ",".join(repr(float(v)) for v in rgb) + "]" for rgb in data)
        lines.append(f"    {name}: [{rows}],")
    lines.append("};")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
