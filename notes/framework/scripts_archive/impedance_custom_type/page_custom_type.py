"""Impedance page: U2's type Custom with its resistance beside the list (impedance_plan.md, Section 8.3; the user's
choices: the field beside the list, nothing below it moves).

- frontend/web/impedance.html: the type's label, list, resistance field and unit in one row across the form's columns;
  the list gains Custom;
- frontend/web/impedance.css: the row; the list at the field column's place and width, narrowed to its word with
  Custom, the field and its unit after it;
- frontend/web/impedance.js: Custom shows the field (the row's class), a change of the field sends input_ohm when it
  is a number above 0 and otherwise keeps the gateway's value, the state fills it; the label's title says entered
  for Custom, stated for the others;
- frontend/checks/impedance_page_check.js: those, checked;
- notes/framework/scripts_archive/frontend_edits/info_tips_texts_impedance.py: the Fixture tip names Custom; then run
  info_tips_apply.py . <that file> --only imp-fixture-help.
Each replacement must find its text exactly once; refuses to run twice. Run from the repository root.
"""
from pathlib import Path

EDITS = []


def edit(path, old, new):
    EDITS.append((path, old, new))


HTML = "frontend/web/impedance.html"
CSS = "frontend/web/impedance.css"
JS = "frontend/web/impedance.js"
CHK = "frontend/checks/impedance_page_check.js"
TIPS = "notes/framework/scripts_archive/frontend_edits/info_tips_texts_impedance.py"

edit(HTML,
     '                <label for="imp-input-type" id="imp-input-type-label">Input U2\'s type</label>\n'
     '                <select id="imp-input-type">\n'
     '                    <option value="mic">Mic (3 kΩ)</option>\n'
     '                    <option value="line">Line (60 kΩ)</option>\n'
     '                    <option value="instrument">Instrument (1 MΩ)</option>\n'
     '                </select>\n',
     '                <div class="imp-type-row" id="imp-type-row">\n'
     '                    <label for="imp-input-type" id="imp-input-type-label">Input U2\'s type</label>\n'
     '                    <select id="imp-input-type">\n'
     '                        <option value="mic">Mic (3 kΩ)</option>\n'
     '                        <option value="line">Line (60 kΩ)</option>\n'
     '                        <option value="instrument">Instrument (1 MΩ)</option>\n'
     '                        <option value="custom" title="A real resistance entered beside the list, for reference: '
     'measuring the Open (series) or the Load (shunt) finds U2\'s input better">Custom</option>\n'
     '                    </select>\n'
     '                    <input id="imp-input-ohm" type="number" min="0.001" step="any" aria-label="U2\'s input '
     'resistance for Custom, in ohms" title="U2\'s input resistance for Custom, in ohms: real only, for reference">\n'
     '                    <span class="imp-input-ohm-unit">Ω</span>\n'
     '                </div>\n')

edit(CSS,
     "#imp-level-label { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }\n",
     "#imp-level-label { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }\n"
     "/* U2's type and, for Custom, its resistance beside the list (impedance_plan.md, Section 8.3): one row across the\n"
     "   form's two columns, the label where the labels are and the list at the field column's place and width (4 px of\n"
     "   gap plus 4 px of margin make the form's 8 px). With Custom the list narrows to its word and the resistance and its\n"
     "   unit follow it in the same row, so that nothing below moves: the field's line height and vertical padding are cut so\n"
     "   that it is no taller than the list (a number field of the page's line height stands about 3.5 px above a list). */\n"
     ".form > .imp-type-row { grid-column: 1 / -1; display: flex; align-items: center; gap: 4px; }\n"
     ".imp-type-row label { flex: 1 1 auto; min-width: 0; margin-right: 4px; white-space: nowrap; overflow: hidden;\n"
     "    text-overflow: ellipsis; }\n"
     ".form .imp-type-row select { flex: none; width: 150px; }\n"
     ".form .imp-type-row.custom select { width: 6em; }\n"
     ".form .imp-type-row input { flex: none; width: 4.6em; line-height: normal; padding-top: 0; padding-bottom: 0; }\n"
     ".imp-type-row input, .imp-type-row .imp-input-ohm-unit { display: none; }\n"
     ".imp-type-row.custom input, .imp-type-row.custom .imp-input-ohm-unit { display: inline-block; }\n")

edit(JS,
     "function showPhantom(type) {\n"
     "    $(\"phantom\").style.visibility = type === \"mic\" ? \"\" : \"hidden\";\n"
     "}\n",
     "function showPhantom(type) {\n"
     "    $(\"phantom\").style.visibility = type === \"mic\" ? \"\" : \"hidden\";\n"
     "}\n"
     "// U2's type Custom: its resistance beside the list, shown while Custom is chosen (impedance_plan.md, Section 8.3)\n"
     "function showCustom(type) {\n"
     "    setClass($(\"type-row\"), type === \"custom\" ? \"imp-type-row custom\" : \"imp-type-row\");\n"
     "}\n")
edit(JS,
     "$(\"input-type\").addEventListener(\"change\", () => {\n"
     "    showPhantom($(\"input-type\").value);\n"
     "    settings({input_type: $(\"input-type\").value});\n"
     "});\n",
     "$(\"input-type\").addEventListener(\"change\", () => {\n"
     "    showPhantom($(\"input-type\").value);\n"
     "    showCustom($(\"input-type\").value);\n"
     "    settings({input_type: $(\"input-type\").value});\n"
     "});\n"
     "// Custom's resistance: a number above 0 ohms is sent; anything else keeps the gateway's value (Section 8.3)\n"
     "$(\"input-ohm\").addEventListener(\"change\", () => {\n"
     "    const el = $(\"input-ohm\");\n"
     "    if (!numberOk(el, imp?.cfg?.input_ohm)) return;\n"
     "    const ohm = Number(el.value);\n"
     "    if (!(ohm > 0)) {\n"
     "        if (imp?.cfg?.input_ohm) el.value = String(imp.cfg.input_ohm);\n"
     "        el.setCustomValidity?.(\"A resistance above 0 Ω is needed: the field keeps its value.\");\n"
     "        el.reportValidity?.();\n"
     "        el.addEventListener(\"input\", () => el.setCustomValidity?.(\"\"), {once: true});\n"
     "        return;\n"
     "    }\n"
     "    settings({input_ohm: ohm});\n"
     "});\n")
edit(JS,
     "    setVal($(\"input-type\"), c.input_type);\n"
     "    showPhantom(c.input_type);\n",
     "    setVal($(\"input-type\"), c.input_type);\n"
     "    showPhantom(c.input_type);\n"
     "    showCustom(c.input_type);\n"
     "    setVal($(\"input-ohm\"), c.input_ohm);\n")
edit(JS,
     "    put($(\"input-type-label\"), typeUsed ? \"Input U2's type\" : \"U2's type (unused)\",\n"
     "        typeUsed ? `Its stated resistance stands in for the ${measuredBy} step, which is not used.` :\n"
     "        `The ${measuredBy} step measures U2's input itself; the stated resistance is only compared with what it found.`);\n",
     "    const how = c.input_type === \"custom\" ? \"entered\" : \"stated\";  // Custom's is the user's (Section 8.3)\n"
     "    put($(\"input-type-label\"), typeUsed ? \"Input U2's type\" : \"U2's type (unused)\",\n"
     "        typeUsed ? `Its ${how} resistance stands in for the ${measuredBy} step, which is not used.` :\n"
     "        `The ${measuredBy} step measures U2's input itself; the ${how} resistance is only compared with what it found.`);\n")

edit(CHK,
     "deliver(stateMsg());\n"
     "check(\"IMP-9: a line input hides it by visibility, its room kept (1 = yes)\",\n"
     "      $(\"phantom\").style.visibility === \"hidden\" && !$(\"phantom\").hidden ? 1 : 0, 1, 0);\n",
     "deliver(stateMsg());\n"
     "check(\"IMP-9: a line input hides it by visibility, its room kept (1 = yes)\",\n"
     "      $(\"phantom\").style.visibility === \"hidden\" && !$(\"phantom\").hidden ? 1 : 0, 1, 0);\n"
     "// U2's type Custom (impedance_plan.md, Section 8.3): its resistance beside the list while Custom is chosen\n"
     "check(\"Custom: a line input shows no resistance field (1 = row without the class custom)\",\n"
     "      $(\"type-row\").className === \"imp-type-row\" ? 1 : 0, 1, 0);\n"
     "socket.sent.length = 0;\n"
     "$(\"input-type\").value = \"custom\";\n"
     "$(\"input-type\").dispatch(\"change\");\n"
     "checkText(\"Custom chosen: the settings sent\", JSON.stringify(socket.sent.at(-1) || {}),\n"
     "          JSON.stringify({type: \"impedance\", action: \"settings\", input_type: \"custom\"}));\n"
     "check(\"Custom chosen: the row shows the resistance field at once (1 = class custom)\",\n"
     "      $(\"type-row\").className === \"imp-type-row custom\" ? 1 : 0, 1, 0);\n"
     "const customState = stateMsg();\n"
     "customState.impedance.cfg.input_type = \"custom\";\n"
     "customState.impedance.cfg.input_ohm = 60000;\n"
     "deliver(customState);\n"
     "checkText(\"Custom in the state: the field holds the gateway's resistance\", String($(\"input-ohm\").value), \"60000\");\n"
     "check(\"Custom in the state: no phantom-power line (1 = hidden by visibility)\",\n"
     "      $(\"phantom\").style.visibility === \"hidden\" ? 1 : 0, 1, 0);\n"
     "socket.sent.length = 0;\n"
     "$(\"input-ohm\").value = \"12000\";\n"
     "$(\"input-ohm\").dispatch(\"change\");\n"
     "checkText(\"12000 entered: input_ohm sent\", JSON.stringify(socket.sent.at(-1) || {}),\n"
     "          JSON.stringify({type: \"impedance\", action: \"settings\", input_ohm: 12000}));\n"
     "socket.sent.length = 0;\n"
     "$(\"input-ohm\").value = \"-5\";\n"
     "$(\"input-ohm\").dispatch(\"change\");\n"
     "check(`-5 entered: nothing sent (${socket.sent.length} sent)`, socket.sent.length, 0, 0);\n"
     "checkText(\"-5 entered: the field gets the gateway's value back\", String($(\"input-ohm\").value), \"60000\");\n"
     "$(\"input-ohm\").value = \"\";\n"
     "$(\"input-ohm\").dispatch(\"change\");\n"
     "check(`an empty field: nothing sent (${socket.sent.length} sent)`, socket.sent.length, 0, 0);\n"
     "deliver(stateMsg());\n"
     "check(\"Line again in the state: the field hidden (1 = row without the class custom)\",\n"
     "      $(\"type-row\").className === \"imp-type-row\" ? 1 : 0, 1, 0);\n")

edit(TIPS,
     "nH), $R$ in Ω and $\\omega=2\\pi f$. This is the dashed, uncorrected trace on |Z| and Phase. Input U2's type does not\n"
     "correct $Z$: its stated resistance $R_\\mathrm{in2}$ (Mic 3 kΩ, Line 60 kΩ, Instrument 1 MΩ) stands in, as the input's\n"
     "loading $1/R_\\mathrm{in2}$, for the Open (series) or the Load (shunt) while that step is not used, skipped or not yet\n"
     "measured.\"\"\"\n",
     "nH), $R$ in Ω and $\\omega=2\\pi f$. This is the dashed, uncorrected trace on |Z| and Phase. Input U2's type does not\n"
     "correct $Z$: its stated resistance $R_\\mathrm{in2}$ (Mic 3 kΩ, Line 60 kΩ, Instrument 1 MΩ), or with Custom the\n"
     "resistance entered in Ω beside the list, stands in, as the input's loading $1/R_\\mathrm{in2}$, for the Open (series)\n"
     "or the Load (shunt) while that step is not used, skipped or not yet measured. Custom's value is real, without the\n"
     "input's capacitance, and serves for reference: measuring the Open (series) or the Load (shunt) finds U2's input\n"
     "itself, its capacitance included, and is the more precise. Custom starts at the resistance of the type chosen before\n"
     "it, and a change of the value alone does not mark the calibration's steps as measured with other settings.\"\"\"\n")


def main():
    if 'value="custom"' in Path(HTML).read_text(encoding="utf-8"):
        raise SystemExit("the change is there already: nothing written")
    texts = {}
    for path, old, new in EDITS:
        if path not in texts:
            raw = Path(path).read_bytes().decode("utf-8")
            texts[path] = [raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"]
        t = texts[path][0]
        if t.count(old) != 1:
            raise SystemExit(f"{path}: the text to replace occurs {t.count(old)} times, expected 1; nothing written:\n{old}")
        texts[path][0] = t.replace(old, new)
    for path, (t, nl) in texts.items():
        Path(path).write_bytes(t.replace("\n", nl).encode("utf-8"))
        print(f"{path}: edited")


if __name__ == "__main__":
    main()
