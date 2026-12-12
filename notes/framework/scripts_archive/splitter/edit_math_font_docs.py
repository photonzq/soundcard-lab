"""The installation instructions: the math font is suggested for the computer whose browser shows the pages, which is
not the one running the program when the pages are opened from another computer (engine/README.md, Linux set-up
step 5; packaging/README-linux.txt; BUILDING.md's paragraph on opening the pages from another computer).
Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, o[:60]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("engine/README.md", [(
"""choice when none is. The program ships no math font.
""",
"""choice when none is. The program ships no math font. The font is needed on the computer whose browser shows the pages:
opened from another computer (over an SSH tunnel or with `--host`), the pages take that computer's fonts, Cambria Math
on Windows, and the Linux machine running the program needs none.
""")])
patch("packaging/README-linux.txt", [(
"""  Suggested: a math font for the formulas in the pages' explanations (fonts-lmodern on Ubuntu and Debian, stix-fonts
  on Fedora, otf-latinmodern-math on Arch). Without one the browser draws them with the system's fonts, and their
  brackets do not stretch.""",
"""  Suggested: a math font for the formulas in the pages' explanations (fonts-lmodern on Ubuntu and Debian, stix-fonts
  on Fedora, otf-latinmodern-math on Arch). Without one the browser draws them with the system's fonts, and their
  brackets do not stretch. The font is needed on the computer whose browser shows the pages: opened from another
  computer, the pages take that computer's fonts (Cambria Math on Windows).""")])
patch("BUILDING.md", [(
"""then open `http://127.0.0.1:8765/` there). Over Wi-Fi,""",
"""then open `http://127.0.0.1:8765/` there). The pages then take the fonts of the computer whose browser shows them: on
a Linux computer that shows them, a full math font is suggested for the formulas (`engine/README.md`, Linux set-up
step 5; on Ubuntu and Debian `sudo apt install -y fonts-lmodern`), and a Windows computer has one, Cambria Math. Over
Wi-Fi,""")])
