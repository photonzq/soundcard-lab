r"""The colour maps plasma and turbo, as the user asked: both copied unchanged from
matplotlib's lib/matplotlib/_cm_listed.py as the other four are, plasma from the BIDS colormap project (CC0) and
turbo by Anton Mikhailov (Copyright 2019 Google LLC, Apache License 2.0; matplotlib's table checked against the
original's turbo_srgb_floats at eight entries, all equal).

frontend/tools/make_colormaps.py: the two maps and their credits (the generated colormaps.js keeps turbo's copyright
line, as the licence asks). licenses/turbo-colormap-LICENSE.txt: turbo's notice and the licence's text, from a local
copy of the standard text with the canonical square brackets of its appendix; licenses/README.txt, the root
CMakeLists.txt (installed with the others) and both package checks (required). frontend/web/index.html: the
Spectrogram's list, which the scope's persistence also uses, with an information icon on the two kinds of map;
frontend/web/xy.html: the X-Y window's list and its information text. interfaces.md: the Section 9 row, references
[U8] and a new [U13]; frontend/README.md: the Spectrogram's list. Each anchor must occur exactly once.

    python edit_colormaps_plasma_turbo.py <repository root> <a local copy of the Apache License 2.0 text>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
APACHE = Path(sys.argv[2])


def patch(rel, edits):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:90]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"patched {rel}")


patch("frontend/tools/make_colormaps.py", [
    ("""- cividis: J. R. Nunez, C. R. Anderton, R. S. Renslow, PLOS ONE 13(7): e0199239 (2018),
  doi:10.1371/journal.pone.0199239, released under CC0; derived from viridis.""",
     """- cividis: J. R. Nunez, C. R. Anderton, R. S. Renslow, PLOS ONE 13(7): e0199239 (2018),
  doi:10.1371/journal.pone.0199239, released under CC0; derived from viridis.
- plasma: N. J. Smith and S. van der Walt, with viridis, magma and inferno, released under CC0 (as above).
- turbo: Anton Mikhailov, Copyright 2019 Google LLC, Apache License 2.0
  (gist.github.com/mikhailov-work/6a308c20e494d9e0ccc29036b28faa7a, turbo_colormap.c, 256 sRGB entries;
  matplotlib's table equals its turbo_srgb_floats); the licence's text is licenses/turbo-colormap-LICENSE.txt."""),
    ('''MAPS = ("viridis", "magma", "inferno", "cividis")''', '''MAPS = ("viridis", "magma", "inferno", "cividis", "plasma", "turbo")'''),
    ('''        "// e0199239 (2018), doi:10.1371/journal.pone.0199239, CC0. Sources: notes/framework/interfaces.md, Section 9.",''',
     '''        "// e0199239 (2018), doi:10.1371/journal.pone.0199239, CC0. plasma: N. J. Smith and S. van der Walt, CC0.",
        "// turbo: Copyright 2019 Google LLC. SPDX-License-Identifier: Apache-2.0. Author: Anton Mikhailov.",
        "// (licenses/turbo-colormap-LICENSE.txt). Sources: notes/framework/interfaces.md, Section 9.",'''),
])

text = APACHE.read_bytes().decode("utf-8").replace("\r\n", "\n")
for old, new in [('boilerplate notice, with the fields enclosed by brackets "{}"',
                  'boilerplate notice, with the fields enclosed by brackets "[]"'),
                 ("Copyright {yyyy} {name of copyright owner}", "Copyright [yyyy] [name of copyright owner]")]:
    text = text.replace(old, new)
assert "Version 2.0, January 2004" in text and "END OF TERMS AND CONDITIONS" in text
assert "Copyright [yyyy] [name of copyright owner]" in text, "not the licence's standard text"
notice = """The colour map turbo, in web/colormaps.js (its 256 entries as matplotlib's lib/matplotlib/_cm_listed.py holds
them, the same as the original's turbo_srgb_floats):

    Copyright 2019 Google LLC.
    SPDX-License-Identifier: Apache-2.0
    Author: Anton Mikhailov
    https://gist.github.com/mikhailov-work/6a308c20e494d9e0ccc29036b28faa7a

It is used under the Apache License, Version 2.0, whose text follows.

"""
out = ROOT / "licenses" / "turbo-colormap-LICENSE.txt"
out.write_bytes((notice + text).encode("utf-8"))
print(f"wrote {out.relative_to(ROOT)}")

patch("licenses/README.txt", [
    ("""zlib-ng-LICENSE.md      zlib-ng 2.2.4 (zlib licence): the deflate compression of the scope's persistence pictures.""",
     """zlib-ng-LICENSE.md      zlib-ng 2.2.4 (zlib licence): the deflate compression of the scope's persistence pictures.
turbo-colormap-LICENSE.txt
                        The colour map turbo (Apache License 2.0, Google LLC; Anton Mikhailov): one of the colour
                        maps of the spectrogram and of the persistence pictures."""),
    ("""viridis, magma and inferno (N. J. Smith, S. van der Walt, E. Firing) and cividis (J. R. Nunez, C. R. Anderton,
R. S. Renslow) are copied from matplotlib, and their authors released them under CC0.""",
     """viridis, magma, inferno and plasma (N. J. Smith, S. van der Walt, E. Firing) and cividis (J. R. Nunez,
C. R. Anderton, R. S. Renslow) are copied from matplotlib, and their authors released them under CC0."""),
])

patch("CMakeLists.txt", [
    ('''    "${SCM_LICENSES}/NumPy-LICENSE.txt"
    DESTINATION licenses)''',
     '''    "${SCM_LICENSES}/NumPy-LICENSE.txt"
    "${SCM_LICENSES}/turbo-colormap-LICENSE.txt"
    DESTINATION licenses)'''),
])
for checker in ("packaging/package_check_windows.py", "packaging/package_check_linux.py"):
    patch(checker, [('''"licenses/zlib-ng-LICENSE.md"):''', '''"licenses/zlib-ng-LICENSE.md", "licenses/turbo-colormap-LICENSE.txt"):''')])

OPTIONS = """                    <option value="cividis">cividis</option>
                    <option value="plasma">plasma</option>
                    <option value="turbo">turbo</option>"""
patch("frontend/web/index.html", [
    ("""                <label for="sg-cmap">Colour map</label>
                <select id="sg-cmap" data-persist>
                    <option value="viridis" selected>viridis</option>
                    <option value="magma">magma</option>
                    <option value="inferno">inferno</option>
                    <option value="cividis">cividis</option>""",
     """                <label for="sg-cmap">Colour map<button type="button" class="info" id="sg-cmap-about-i" data-info="sg-cmap-about" aria-label="Information">&#xE946;</button><span id="sg-cmap-about" class="info-pop" popover="manual">viridis, magma, inferno, cividis and plasma grow steadily lighter from the bottom of the colour scale to its top, so that lightness reads as level; cividis also stays readable with red-green colour blindness. turbo is a rainbow, higher in contrast, whose lightness rises to the middle of the scale and falls again: its two ends look alike in lightness, and its bright middle can look like a band or an edge that the data do not have. The scope's persistence uses this colour map too.</span></label>
                <select id="sg-cmap" data-persist>
                    <option value="viridis" selected>viridis</option>
                    <option value="magma">magma</option>
                    <option value="inferno">inferno</option>
""" + OPTIONS),
])
patch("frontend/web/xy.html", [
    ("""                            <option value="cividis">cividis</option>""",
     """                            <option value="cividis">cividis</option>
                            <option value="plasma">plasma</option>
                            <option value="turbo">turbo</option>"""),
    ("""or a colour map, with pixels below a fifth of the brightest fading into the background.</span></h2>""",
     """or a colour map, with pixels below a fifth of the brightest fading into the background. turbo, a rainbow, is lightest in the middle of its scale and dark at both ends, so that its most visited pixels do not look the brightest; the other maps grow steadily lighter.</span></h2>"""),
])

patch("notes/framework/interfaces.md", [
    ("""| Spectrogram colour maps | `viridis` (default), `magma`, `inferno`, `cividis`: 256 RGB entries each |""",
     """| Spectrogram colour maps | `viridis` (default), `magma`, `inferno`, `cividis`, `plasma`, `turbo`: 256 RGB entries each; the scope's persistence and the X–Y window's use them too |"""),
    ("""cividis by J. R. Nuñez, C. R. Anderton and R. S. Renslow, derived from viridis, released under CC0 [U7] |""",
     """cividis by J. R. Nuñez, C. R. Anderton and R. S. Renslow, derived from viridis, released under CC0 [U7]; plasma by N. J. Smith and S. van der Walt, CC0 [U6]; turbo by A. Mikhailov, Copyright 2019 Google LLC, Apache License 2.0 [U13], whose notice and text ship as `licenses/turbo-colormap-LICENSE.txt` (matplotlib's table equals the original's at the eight entries compared, 0, 1, 64, 127, 128, 192, 254 and 255). The five others grow lighter from bottom to top; turbo, a rainbow, is lightest at its middle and dark at both ends |"""),
    ("""- [U8] matplotlib 3.10.6, `lib/matplotlib/_cm_listed.py` (the installed copy; the tables `_viridis_data`,
  `_magma_data`, `_inferno_data`, `_cividis_data`). https://github.com/matplotlib/matplotlib""",
     """- [U8] matplotlib 3.10.6, `lib/matplotlib/_cm_listed.py` (the installed copy; the tables `_viridis_data`,
  `_magma_data`, `_inferno_data`, `_cividis_data`, `_plasma_data`, `_turbo_data`). https://github.com/matplotlib/matplotlib"""),
    ("""  https://github.com/microsoft/fluentui-system-icons/tree/e4d15eae757a9b04c9b22186c0b1806f7a7134cc/assets
- [X1]""",
     """  https://github.com/microsoft/fluentui-system-icons/tree/e4d15eae757a9b04c9b22186c0b1806f7a7134cc/assets
- [U13] A. Mikhailov, "Turbo Colormap Look-up Table", `turbo_colormap.c` (gist created 15 August 2019; "Copyright 2019
  Google LLC.", "SPDX-License-Identifier: Apache-2.0"; `turbo_srgb_floats`, 256 sRGB entries), and "Turbo, An Improved
  Rainbow Colormap for Visualization", Google Research blog, 20 August 2019.
  https://gist.github.com/mikhailov-work/6a308c20e494d9e0ccc29036b28faa7a
- [X1]"""),
])

patch("frontend/README.md", [
    ("""newest row at the right, frequency up), history (5 to 60 s), colour map (viridis, magma, inferno, cividis) and the""",
     """newest row at the right, frequency up), history (5 to 60 s), colour map (viridis, magma, inferno, cividis, plasma,
  turbo) and the"""),
])
