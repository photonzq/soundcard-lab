"""The trigger level's decimals follow the scope's vertical range (the owner's decision on usability review Section 9).

app.js: levelDecimals, levelText and levelSteps; the trigger level, the window edges and the hysteresis shown with the
decimals of the range (at least those the value itself carries), their fields' step set to match, the off-scale
markers' labels and the dragged value rounded the same way. index.html: the fields' first step. The notes:
interfaces.md Section 9 and usability_review.md Section 9.

Every replacement must match exactly once. Run once: python trigger_level_decimals.py <repository root>
"""
import sys
from pathlib import Path

APP = [
    ("function drawScope() {\n",
     "// The trigger level's decimals (the owner's decision, usability review 9): they follow the vertical range in force,\n"
     "// so that half the range holds at least a thousand steps: 3 decimals on +-1 FS, 4 on +-0.5 to +-0.1, 5 on +-0.05\n"
     "// and +-0.01, 6 on +-0.001, at most 7. A value set more finely keeps its own decimals, so that showing it never\n"
     "// rounds a setting. The range is the Vertical range chosen, or with Auto the range last drawn.\n"
     "function levelRange() {\n"
     "    const v = parseFloat($(\"vrange\").value);\n"
     "    return v > 0 ? v : (lastScopeY.ymax - lastScopeY.ymin) / 2;\n"
     "}\n"
     "\n"
     "function rangeDecimals() {\n"
     "    return Math.min(7, Math.max(3, Math.ceil(3 - Math.log10(levelRange()) - 1e-9)));\n"
     "}\n"
     "\n"
     "// the fewest decimals (up to 7) that give v back, allowing for a value that went through single precision\n"
     "function valueDecimals(v) {\n"
     "    for (let k = 0; k < 7; k++) if (Math.abs(v - Math.round(v * 10 ** k) / 10 ** k) < 5e-9 + 1e-7 * Math.abs(v)) return k;\n"
     "    return 7;\n"
     "}\n"
     "\n"
     "const levelDecimals = v => Math.max(rangeDecimals(), Number.isFinite(v) ? valueDecimals(v) : 0);\n"
     "const levelText = v => fixedText(v, levelDecimals(v));\n"
     "\n"
     "// The fields' step, so that their arrows move by one shown digit and the browser takes the value shown as valid.\n"
     "function levelSteps() {\n"
     "    for (const id of [\"tlevel\", \"twlow\", \"twhigh\", \"thyst\"]) {\n"
     "        const step = String(10 ** -levelDecimals(num(id, 0)));\n"
     "        if ($(id).step !== step) $(id).step = step;\n"
     "    }\n"
     "}\n"
     "\n"
     "function drawScope() {\n"),
    ("    lastScopeY = {ymin, ymax};\n",
     "    lastScopeY = {ymin, ymax};\n    levelSteps();\n"),
    ("    follow(\"ttype\", sc.type); follow(\"thyst\", sc.hysteresis); follow(\"twwhen\", sc.window_when);\n",
     "    follow(\"ttype\", sc.type); follow(\"thyst\", levelText(sc.hysteresis)); follow(\"twwhen\", sc.window_when);\n"),
    ("        follow(\"tlevel\", fixedText(sc.level, 3));\n"
     "        follow(\"twlow\", fixedText(sc.low, 3)); follow(\"twhigh\", fixedText(sc.high, 3));\n",
     "        follow(\"tlevel\", levelText(sc.level));\n"
     "        follow(\"twlow\", levelText(sc.low)); follow(\"twhigh\", levelText(sc.high));\n"),
    ("        $(\"tlevel\").value = fixedText(m.scope.level, 3);\n",
     "        $(\"tlevel\").value = levelText(m.scope.level);\n"),
    ("        $(\"thyst\").value = m.scope.hysteresis;\n",
     "        $(\"thyst\").value = levelText(m.scope.hysteresis);\n"),
    ("        $(\"twlow\").value = fixedText(m.scope.low, 3); $(\"twhigh\").value = fixedText(m.scope.high, 3);",
     "        $(\"twlow\").value = levelText(m.scope.low); $(\"twhigh\").value = levelText(m.scope.high);"),
    ("        const w = 9 + textWidth(`${fixedText(v, 3)} ${off}`);\n",
     "        const w = 9 + textWidth(`${levelText(v)} ${off}`);\n"),
    ("        c.fillText(`${fixedText(mk.v, 3)} ${mk.off}`, mk.x + 9, y0 + dir * 1);\n",
     "        c.fillText(`${levelText(mk.v)} ${mk.off}`, mk.x + 9, y0 + dir * 1);\n"),
    ("    let val = Math.round(v * 1000) / 1000;  // three decimals of full scale, shown as such (interfaces.md, Section 9)\n",
     "    // a dragged level has the decimals of the range (interfaces.md, Section 9): the pointer is no finer than that\n"
     "    const d = rangeDecimals(), k = 10 ** d;\n"
     "    let val = Math.round(v * k) / k;\n"),
    ("    $(id).value = fixedText(val, 3);\n}\n",
     "    $(id).value = fixedText(val, d);\n    levelSteps();\n}\n"),
]

INDEX = [
    ('<input id="thyst" data-trig="edge window pulse" type="number" min="0" max="1" step="0.001" value="0">',
     '<input id="thyst" data-trig="edge window pulse" type="number" min="0" max="1" step="0.001" value="0.000">'),
]

IFACE = [
    ("programs), ASCII wherever possible, and three decimals for the trigger level. The page meets them as follows.",
     "programs), ASCII wherever possible, and for the trigger level decimals that follow the vertical range (at first "
     "three; the owner chose on 2026-12-08 that small ranges get more). The page meets them as follows."),
    ("  | Trigger level, window low and high (fields and dragging) | 3 decimals of full scale, step 0.001 |",
     "  | Trigger level, window low and high, hysteresis (fields, off-scale markers and dragging) | Decimals that "
     "follow the vertical range, so that half the range holds at least 1000 steps: 3 on ±1 FS, 4 on ±0.5 to ±0.1, 5 on "
     "±0.05 and ±0.01, 6 on ±0.001, at most 7 (with Auto, the range drawn); a value set more finely keeps its own "
     "decimals; the field's step is one shown digit; a drag rounds to the range's decimals |"),
]

REVIEW = [
    ("All items are fixed except the trigger level's decimals, which are the owner's decision. What was done:",
     "All items are fixed. What was done:"),
    ("- **`interfaces.md`** has the `spectrum` row's",
     "- **Trigger level decimals:** by the owner's decision they follow the vertical range (3 on ±1 FS up to 6 on "
     "±0.001 FS, `interfaces.md` Section 9); a value set more finely keeps its own.\n"
     "- **`interfaces.md`** has the `spectrum` row's"),
]


def apply(path, pairs):
    raw = path.read_bytes().decode("utf-8")  # as stored: read_text would turn CRLF into LF unseen
    nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: {n} matches for {old[:80]!r}")
        s = s.replace(old, new)
    path.write_bytes(s.replace("\n", nl).encode("utf-8"))
    print(f"{path.name}: {len(pairs)} replacements")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    apply(root / "frontend" / "web" / "app.js", APP)
    apply(root / "frontend" / "web" / "index.html", INDEX)
    apply(root / "notes" / "framework" / "interfaces.md", IFACE)
    apply(root / "notes" / "framework" / "usability_review.md", REVIEW)
