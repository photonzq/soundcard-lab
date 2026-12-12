"""Adds the section "5. A math font for the formulas (suggested)" to the Linux set-up of engine/README.md (ui_audit.md,
LCK-19, IMP-23, SHR-11; the user's choice: ship no math font, suggest installing one, fall back to the system's).
The package names were read from the distributions' package pages: Debian's fonts-lmodern (latinmodern-math.otf with a
fontconfig entry), Fedora's stix-fonts (STIXTwoMath-Regular.otf), Arch's otf-latinmodern-math (Extra); Ubuntu offers
the same fonts-lmodern. Skips when the section is there. Run from the repository root:

    python notes/framework/scripts_archive/ui_fixes/readme_math_font.py
"""
import textwrap

PATH = "engine/README.md"
PARA = ("The pages write their formulas (the equations in the information bubbles and the Impedance page's correction "
        "equation) in MathML, which the browser lays out with a math font: a font with an OpenType MATH table, which also "
        "holds the taller brackets, braces and radicals a formula needs. Windows has one, Cambria Math. A Linux desktop "
        "often has only Noto Sans Math, with which the browser draws the formulas but does not stretch their brackets and "
        "braces to their contents, so a correction equation reads poorly. Installing a full math font is suggested, not "
        "required: the pages name Cambria Math, STIX Two Math, Latin Modern Math and Noto Sans Math in that order and use "
        "the first one installed, and the browser's own choice when none is. The program ships no math font.")
HEAD = "### 5. A math font for the formulas (suggested)"


def main():
    t = open(PATH, encoding="utf-8", newline="").read()
    if HEAD in t:
        print("already there")
        return
    eol = "\r\n" if "\r\n" in t else "\n"
    block = [HEAD, "", *textwrap.wrap(PARA, 120, break_on_hyphens=False), "",
             "Ubuntu and Debian (Latin Modern Math):", "", "```bash", "sudo apt install -y fonts-lmodern", "```", "",
             "Fedora (STIX Two Math):", "", "```bash", "sudo dnf install -y stix-fonts", "```", "",
             "Arch Linux and Manjaro (Latin Modern Math):", "", "```bash", "sudo pacman -S --needed otf-latinmodern-math",
             "```", "", "Restart the browser after installing; `fc-list | grep -i math` lists the math fonts the system has.",
             ""]
    anchor = ("codec, to try a value before writing it into the file. To undo, delete both files and restart."
              + eol + eol + "## Building and checking on Linux")
    assert t.count(anchor) == 1, t.count(anchor)
    new = anchor.replace(eol + eol + "## Building", eol + eol + eol.join(block) + eol + "## Building")
    open(PATH, "w", encoding="utf-8", newline="").write(t.replace(anchor, new))
    print("written")


if __name__ == "__main__":
    main()
