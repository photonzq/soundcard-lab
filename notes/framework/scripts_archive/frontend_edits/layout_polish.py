"""Minor layout fixes found on the screenshots of layout_shots.py:
  - the header's output icon sat 3 px above Stop output and the links (style.css: the icon is centred in the header's
    end, level with Stop output, which keeps its baseline with the links);
  - the Generator page's diagram was wider than its half of the window, so it scrolled even at 1600 px: narrower
    blocks, filter boxes, gap and sum block, whose last line is shorter (generator.js), and the diagram's panel may
    take up to 60 % (style.css);
  - the lock-in's Filter list cut off its labels (lockin.html: "dB/oct");
  - the Files page's size line ended a sentence twice ("engine.." in record.js);
  - the Calibration page's list of saved files collapsed to an empty sliver (style.css: a least width);
  - the Sweeps page's Units list sat 6 px left of the other fields (sweeps.html: the same column as the settings, as
    the FRA page does);
  - the FRA page's Units explanation still described the level sweep's axes, which moved to the Sweeps page.
Each old text must occur once; files keep their line ends; a part already applied is skipped.
Run from the repository root:  python layout_polish.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"
WEB = Path("frontend/web")

EDITS = {
    WEB / "style.css": [
        ("    line-height: 20px;\n    cursor: default;\n}\n.output-icon.output-none",
         "    line-height: 20px;\n    cursor: default;\n"
         "    align-self: center;  /* level with Stop output: the icon font draws its glyph above the text's baseline */\n"
         "}\n.output-icon.output-none"),
        ("main.generator > .diagram-panel {\n    flex: none;\n    max-width: 50%;",
         "main.generator > .diagram-panel {\n    flex: none;\n    max-width: 60%;  /* the whole diagram at 1280 px, without scrolling */"),
        (".filter-box .none {",
         "#cal-files { min-width: 10em; }  /* the Calibration page's saved files: not a sliver while the list is empty */\n\n"
         ".filter-box .none {"),
    ],
    WEB / "generator.js": [
        ("const G = {head: 26, row: 62, bw: 250, bh: 54, fgap: 20, fw: 230, gap: 44, bus: 52,",
         "const G = {head: 26, row: 62, bw: 230, bh: 54, fgap: 20, fw: 200, gap: 40, bus: 52,"),
        ("const sumW = Math.max(lastBus + 16 - sumX, 220);", "const sumW = Math.max(lastBus + 16 - sumX, 180);"),
        ('sumLines[1].textContent = "Limit: set when the engine starts";',
         'sumLines[1].textContent = "Limit: set at engine start";  // fits the narrower sum block'),
    ],
    WEB / "lockin.html": [
        ('<option value="1">1 pole (6 dB/octave)</option>', '<option value="1">1 pole (6 dB/oct)</option>'),
        ('<option value="2">2 poles (12 dB/octave)</option>', '<option value="2">2 poles (12 dB/oct)</option>'),
        ('<option value="3">3 poles (18 dB/octave)</option>', '<option value="3">3 poles (18 dB/oct)</option>'),
        ('<option value="4" selected>4 poles (24 dB/octave)</option>',
         '<option value="4" selected>4 poles (24 dB/oct)</option>'),
    ],
    WEB / "record.js": [
        ('t = "Size: not known until every stream chosen is open in the engine.";',
         't = "Size: not known until every stream chosen is open in the engine";  // the sentence ends below'),
    ],
    WEB / "sweeps.html": [
        ('                <div class="form">\n                    <label for="sw-units">Units',
         '                <div class="fra-settings"><div class="form">\n                    <label for="sw-units">Units'),
        ('                    <select id="sw-units"></select>\n                </div>\n',
         '                    <select id="sw-units"></select>\n                </div></div>\n'),
    ],
    WEB / "fra.html": [
        (" The level sweep's axes are at the connectors: the output in dBV or dBu (dBV under sound pressure), the input in "
         "dBV, dBu or dB SPL. Stimulus levels may be typed",
         " Stimulus levels may be typed"),
    ],
}


def main():
    for path, reps in EDITS.items():
        raw = open(path, encoding="utf-8", newline="").read()
        crlf = CRLF in raw
        t = raw.replace(CRLF, LF)
        for old, new in reps:
            if old not in t and new in t:  # applied already (the new text may be part of the old one)
                continue
            n = t.count(old)
            if n != 1:
                raise SystemExit(f"{path}: found {n} times: {old[:70]!r}")
            t = t.replace(old, new)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(t.replace(LF, CRLF) if crlf else t)
        print("done:", path)


if __name__ == "__main__":
    main()
