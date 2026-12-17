"""Impedance page, Sweep panel: the message lines under the progress line ("Measuring the open: 16 of 31 steps.") keep no
room (the user's request: "do not keep the message zone below ..., the messages can expand layout here";
impedance_plan.md Section 9.3). The panel's reply (#imp-message, two lines kept until now) and the device's other
settings (#imp-device-differs, one line kept by its visibility) are hidden while empty and, when they show, take as many
lines as their text needs, the whole text, not cut. The progress line itself keeps its one line.

- frontend/web/impedance.html: both lines start hidden, with the class imp-msg-grow;
- frontend/web/impedance.css: imp-msg-grow wraps its whole text;
- frontend/web/impedance.js: showLine's class for them, and hidden while empty;
- frontend/checks/impedance_page_check.js: the device panel's line grows instead of keeping its room, the device's
  other settings are hidden while empty (the reference of IMP-2 and IMP-15 changed with the behaviour).
Each replacement must find its text exactly once; refuses to run twice. Run from the repository root.
"""
from pathlib import Path

EDITS = [
    ("frontend/web/impedance.html",
     '            <p id="imp-message" class="small msg-line-2" role="status" aria-live="polite"></p>\n'
     '            <p id="imp-device-differs" class="small status-warning msg-line" style="visibility: hidden"></p>\n',
     '            <p id="imp-message" class="small imp-msg-grow" role="status" aria-live="polite" hidden></p>\n'
     '            <p id="imp-device-differs" class="small status-warning imp-msg-grow" hidden></p>\n'),
    ("frontend/web/impedance.css",
     ".imp-main .imp-save { margin-top: 6px; }\n",
     ".imp-main .imp-save { margin-top: 6px; }\n"
     "/* The Sweep panel's reply and the device's other settings, under the progress line: no room kept, hidden while empty,\n"
     "   and as many lines as their whole text needs when they show, moving what follows (the user's choice for this panel;\n"
     "   impedance_plan.md, Section 9.3). */\n"
     ".imp-msg-grow { white-space: normal; overflow-wrap: anywhere; }\n"),
    ("frontend/web/impedance.js",
     "    showLine($(\"message\"), fraHolds ? \"The FRA page's measurement holds the engine.\" : said?.text || \"\",\n"
     "             fraHolds ? null : said?.kind, \"small msg-line-2\");\n",
     "    // no room kept under the progress line: hidden while empty, the whole text when shown (impedance_plan.md, 9.3)\n"
     "    showLine($(\"message\"), fraHolds ? \"The FRA page's measurement holds the engine.\" : said?.text || \"\",\n"
     "             fraHolds ? null : said?.kind, \"small imp-msg-grow\");\n"
     "    $(\"message\").hidden = !$(\"message\").textContent;\n"),
    ("frontend/web/impedance.js",
     "    // The settings the device's sweep was measured with that differ from the present ones: with the result, in the\n"
     "    // Sweep panel, on a line that keeps its room (IMP-15).\n",
     "    // The settings the device's sweep was measured with that differ from the present ones: with the result, in the\n"
     "    // Sweep panel (IMP-15), on a line that takes room only while it shows (impedance_plan.md, Section 9.3).\n"),
    ("frontend/web/impedance.js",
     "    showLine($(\"device-differs\"), differs, \"warning\", \"small msg-line\");\n"
     "    $(\"device-differs\").style.visibility = differs ? \"\" : \"hidden\";\n",
     "    showLine($(\"device-differs\"), differs, \"warning\", \"small imp-msg-grow\");\n"
     "    $(\"device-differs\").hidden = !differs;\n"),
    ("frontend/checks/impedance_page_check.js",
     "const RESERVED = {device: \"msg-line-2\", calibration: \"msg-line\", sets: \"msg-line-2\", spot: \"msg-line\"};\n",
     "// the Sweep panel's line grows with its text and is hidden while empty (impedance_plan.md, Section 9.3)\n"
     "const RESERVED = {device: \"imp-msg-grow\", calibration: \"msg-line\", sets: \"msg-line-2\", spot: \"msg-line\"};\n"),
    ("frontend/checks/impedance_page_check.js",
     "        check(`${panel}:   in the error colour, its room kept (${RESERVED[panel]}), the full text as its title (1 = yes)`,\n"
     "              el.classList.contains(\"status-error\") && el.classList.contains(RESERVED[panel]) && el.title === REF ? 1 : 0,\n"
     "              1, 0);\n",
     "        check(`${panel}:   in the error colour, ${panel === \"device\" ? \"shown and growing with its text\" : \"its room kept\"} ` +\n"
     "              `(${RESERVED[panel]}), the full text as its title (1 = yes)`,\n"
     "              el.classList.contains(\"status-error\") && el.classList.contains(RESERVED[panel]) && el.title === REF &&\n"
     "              !el.hidden ? 1 : 0, 1, 0);\n"
     "        if (panel === \"device\")\n"
     "            check(\"device: a reply not shown leaves the line hidden, taking no room (1 = hidden)\",\n"
     "                  show(REF, \"error\", {[path]: 3}).hidden ? 1 : 0, 1, 0);\n"
     "        show(REF, \"error\", {[path]: 11});\n"),
    ("frontend/checks/impedance_page_check.js",
     "    check(\"  shown, in the caution colour, on its reserved line, the full text as title (1 = yes)\",\n"
     "          dd.style.visibility === \"\" && !dd.hidden && dd.classList.contains(\"status-warning\") &&\n"
     "          dd.classList.contains(\"msg-line\") && dd.title === dd.textContent ? 1 : 0, 1, 0);\n"
     "    deliver(stateMsg());\n"
     "    check(\"without other settings: empty, hidden by its visibility, its room kept (1 = yes)\",\n"
     "          dd.textContent === \"\" && dd.style.visibility === \"hidden\" && !dd.hidden ? 1 : 0, 1, 0);\n",
     "    check(\"  shown, in the caution colour, on a line that grows with its text, the full text as title (1 = yes)\",\n"
     "          !dd.hidden && dd.classList.contains(\"status-warning\") && dd.classList.contains(\"imp-msg-grow\") &&\n"
     "          dd.title === dd.textContent ? 1 : 0, 1, 0);\n"
     "    deliver(stateMsg());\n"
     "    check(\"without other settings: empty and hidden, taking no room (impedance_plan.md 9.3; 1 = yes)\",\n"
     "          dd.textContent === \"\" && dd.hidden ? 1 : 0, 1, 0);\n"),
]


def main():
    if "imp-msg-grow" in Path("frontend/web/impedance.css").read_text(encoding="utf-8"):
        raise SystemExit("the change is there already: nothing written")
    texts = {}
    for path, old, new in EDITS:
        if path not in texts:
            raw = Path(path).read_bytes().decode("utf-8")
            texts[path] = [raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"]
        if texts[path][0].count(old) != 1:
            raise SystemExit(f"{path}: the text occurs {texts[path][0].count(old)} times, expected 1; nothing written:\n{old}")
        texts[path][0] = texts[path][0].replace(old, new)
    for path, (t, nl) in texts.items():
        Path(path).write_bytes(t.replace("\n", nl).encode("utf-8"))
        print(f"{path}: edited")


if __name__ == "__main__":
    main()
