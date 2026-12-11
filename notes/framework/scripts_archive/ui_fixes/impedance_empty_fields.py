"""An empty number field on the Impedance page sends nothing (ui_audit.md, IMP-28): it was read as 0 and clamped by the
gateway without a word. A number field gives text it cannot read as empty too. The field gets the gateway's value back
and says why in the browser's own validation bubble at the field, which moves nothing on the page. Covers the stimulus
peak, R and Z_std with their extra C or L, the sweep's five fields and the spot's two (also at Start spot).
Edits frontend/web/impedance.js and the page's check, each by exact text replacement in the file's own line endings.
Run from the repository root:

    python notes/framework/scripts_archive/ui_fixes/impedance_empty_fields.py
"""
import sys

EDITS = {
    "frontend/web/impedance.js": [
        ("const num = el => Number(el.value);\n",
         "const num = el => Number(el.value);\n"
         "// A number field left empty, or holding text it cannot read (which it gives as empty), sends nothing: it would be\n"
         "// read as 0 and clamped. The field gets the gateway's value back and says why in the browser's validation bubble\n"
         "// at the field, which moves nothing on the page (ui_audit.md, IMP-28).\n"
         "function numberOk(el, current) {\n"
         "    if (el.value !== \"\" && Number.isFinite(Number(el.value))) return true;\n"
         "    if (current !== undefined && current !== null) el.value = String(current);\n"
         "    el.setCustomValidity?.(\"A number is needed: the field keeps its value.\");\n"
         "    el.reportValidity?.();\n"
         "    const clear = () => el.setCustomValidity?.(\"\");\n"
         "    el.addEventListener(\"input\", clear, {once: true});\n"
         "    el.addEventListener(\"blur\", clear, {once: true});\n"
         "    return false;\n"
         "}\n"
         "const SPEC_KEYS = {ohm: \"ohm\", c: \"c_pf\", l: \"l_nh\"};  // a resistor field's key in the gateway's settings\n"),
        ("        $(prefix + \"-\" + part).addEventListener(\"change\", () => {\n"
         "            if (part === \"extra\") showSpec(prefix, specOf(prefix));\n",
         "        $(prefix + \"-\" + part).addEventListener(\"change\", () => {\n"
         "            if (part !== \"extra\" && !numberOk($(prefix + \"-\" + part), imp?.cfg?.[prefix]?.[SPEC_KEYS[part]])) return;\n"
         "            if (part === \"extra\") showSpec(prefix, specOf(prefix));\n"),
        ("$(\"level\").addEventListener(\"change\", () => settings({dbfs: num($(\"level\"))}));\n",
         "$(\"level\").addEventListener(\"change\", () => {\n"
         "    if (numberOk($(\"level\"), imp?.cfg?.dbfs)) settings({dbfs: num($(\"level\"))});\n"
         "});\n"),
        ("    $(id).addEventListener(\"change\", () => settings({[key]: num($(id))}));\n",
         "    $(id).addEventListener(\"change\", () => {\n"
         "        if (numberOk($(id), imp?.cfg?.[key])) settings({[key]: num($(id))});\n"
         "    });\n"),
        ("$(\"spot-start\").addEventListener(\"click\", () => {\n"
         "    strip.length = 0;\n",
         "$(\"spot-start\").addEventListener(\"click\", () => {\n"
         "    if (!numberOk($(\"spot-f\"), imp?.cfg?.spot_hz) || !numberOk($(\"spot-tau\"), imp?.cfg?.spot_tau)) return;\n"
         "    strip.length = 0;\n"),
    ],
    "frontend/checks/impedance_page_check.js": [
        ("socket.sent.length = 0;\n",
         "// IMP-28: an empty number field sends nothing and gets the gateway's value back\n"
         "socket.sent.length = 0;\n"
         "$(\"level\").value = \"\";\n"
         "$(\"level\").dispatch(\"change\");\n"
         "check(`IMP-28: an empty stimulus peak sends no settings (${socket.sent.length} sent)`, socket.sent.length, 0, 0);\n"
         "checkText(\"IMP-28: and gets the gateway's value back\", String($(\"level\").value), \"-20\");\n"
         "$(\"points\").value = \"\";\n"
         "$(\"points\").dispatch(\"change\");\n"
         "check(`IMP-28: an empty number of points sends no settings (${socket.sent.length} sent)`, socket.sent.length, 0, 0);\n"
         "$(\"points\").value = \"31\";\n"
         "$(\"points\").dispatch(\"change\");\n"
         "checkText(\"IMP-28: a number is sent as before\", JSON.stringify(socket.sent.at(-1) || {}),\n"
         "          JSON.stringify({type: \"impedance\", action: \"settings\", points: 31}));\n"
         "socket.sent.length = 0;\n"),
    ],
}


def main():
    texts = {}
    for path, edits in EDITS.items():
        text = open(path, encoding="utf-8", newline="").read()
        eol = "\r\n" if "\r\n" in text else "\n"
        for old, new in edits:
            old, new = old.replace("\n", eol), new.replace("\n", eol)
            if text.count(old) != 1:
                sys.exit(f"{path}: {text.count(old)} matches of {old[:70]!r}; nothing written")
            text = text.replace(old, new)
        texts[path] = text
    for path, text in texts.items():
        open(path, "w", encoding="utf-8", newline="").write(text)
        print(f"{path}: {len(EDITS[path])} edits")


if __name__ == "__main__":
    main()
