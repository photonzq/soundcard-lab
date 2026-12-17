"""FRA page: the list Relative to Ref removed (framework_plan.md, Section 51.7; the user's request: its Difference and
Ratio are the same quantity in dB and linear, which the Magnitude plot's Scale already chooses). The measurements are
drawn relative to the reference whenever one is marked Ref, and Ref again unmarks it; the magnitude relative to it is
in dB re Ref with Scale on dB and as x Ref with Scale on Linear.

- frontend/web/fra.html: the list and its form row gone; the Ref button's title says what a mark does;
- frontend/web/fra.css: the row's rule gone;
- frontend/web/fra.js: relativeOn() in place of the list's mode; the magnitude relative to the reference follows Scale;
- notes/framework/scripts_archive/frontend_edits/info_tips_texts_fra.py: the Measurements, Limits and Group delay tips;
  then info_tips_apply.py . <that file> --only fra-history-help,fra-limits-help,fra-delay-help;
- frontend/checks/fra_page_check.js: the checks of the list rewritten for the mark and Scale (the reference values
  1.00 dB, -5.00 degrees and 1.12 stay).
Each replacement must find its text exactly once (a tip's sentence whatever its line breaks); refuses to run twice.
Run from the repository root.
"""
import re
from pathlib import Path

EDITS = []


def edit(path, old, new):
    EDITS.append((path, old, new))


H = "frontend/web/fra.html"
edit(H,
     '            <div class="form fra-history-form">\n'
     '                <label for="fra-compare">Relative to Ref</label>\n'
     '                <select id="fra-compare" data-persist disabled>\n'
     '                    <option value="off" selected>Off</option>\n'
     '                    <option value="difference">Difference</option>\n'
     '                    <option value="ratio">Ratio</option>\n'
     '                </select>\n'
     '            </div>\n',
     '')
edit(H,
     'title="Marks the measurement picked last as the reference, or unmarks it">Ref</button>',
     'title="Marks the measurement picked last as the reference, or unmarks it; while one is marked, the magnitude, the '
     'phase and the group delay are drawn relative to it, the magnitude in dB re Ref or, with Scale on Linear, as × Ref">'
     'Ref</button>')
edit("frontend/web/fra.css", ".fra-history-form { margin-top: 6px; }\n", "")

J = "frontend/web/fra.js"
edit(J,
     "// \"off\", \"difference\" or \"ratio\": the Relative to Ref list, Off while no measurement is the reference.\n"
     "const compareMode = () => (FraHistory.ref() ? el(\"compare\").value || \"off\" : \"off\");\n",
     "// Whether the measurements are drawn relative to the reference: whenever one is marked Ref. The magnitude's Scale\n"
     "// chooses dB re Ref or x Ref; the Relative to Ref list that chose Difference or Ratio is gone (plan Section 51.7).\n"
     "const relativeOn = () => !!FraHistory.ref();\n")
edit(J,
     "// With Relative to Ref on, the measurements shown that reach beyond the frequencies where the reference has a gain:\n",
     "// With a reference marked, the measurements shown that reach beyond the frequencies where the reference has a gain:\n")
edit(J,
     "    const ref = FraHistory.ref(), curve = ref && compareMode() !== \"off\" ? refCurve() : null;\n",
     "    const ref = FraHistory.ref(), curve = ref ? refCurve() : null;\n")
edit(J,
     "// a tick while shown, its text and its marks (1k Norm, Ref); the one picked last outlined. Then the buttons, the\n"
     "// Relative to Ref list and the note line.\n",
     "// a tick while shown, its text and its marks (1k Norm, Ref); the one picked last outlined. Then the buttons and the\n"
     "// note line.\n")
edit(J,
     "    put(el(\"compare\"), \"disabled\", !ref);\n",
     "")
edit(J,
     "    // With Relative to Ref on and a measurement shown reaching beyond the reference, the line says the reference's\n",
     "    // With a reference marked and a measurement shown reaching beyond it, the line says the reference's\n")
edit(J,
     "`${shortHz(short.hi)} only, and Relative to Ref draws nothing where it has none: ` +\n",
     "`${shortHz(short.hi)} only, and the curves relative to it have no value where it has none: ` +\n")
edit(J,
     "        // picked last on top; with a reference and Relative to Ref on Difference or Ratio, each measurement's H1\n"
     "        // relative to the reference instead (the group delay of the phase difference). The other plots draw the\n"
     "        // measurement picked last, in their own colours.\n",
     "        // picked last on top; with a measurement marked Ref, each measurement's H1 relative to it instead, the\n"
     "        // magnitude in dB re Ref or, with Scale on Linear, as x Ref (the group delay of the phase difference). The\n"
     "        // other plots draw the measurement picked last, in their own colours.\n")
edit(J,
     "        const mode = compareMode();\n"
     "        const relative = multi && mode !== \"off\";\n",
     "        const relative = multi && relativeOn();\n")
edit(J,
     "                        if (mode === \"ratio\") v = v.map(x => (Number.isFinite(x) ? 10 ** (x / 20) : null));\n",
     "                        // Scale on Linear: the ratio |H| / |H_ref| = 10^(dB / 20), after the smoothing in dB\n"
     "                        if (linear) v = v.map(x => (Number.isFinite(x) ? 10 ** (x / 20) : null));\n")
edit(J,
     "        else if (item.id === \"magnitude\" && relative) item.unit = mode === \"ratio\" ? \"× Ref\" : \"dB re Ref\";\n",
     "        else if (item.id === \"magnitude\" && relative) item.unit = linear ? \"× Ref\" : \"dB re Ref\";\n")
edit(J,
     "el(\"compare\").addEventListener(\"change\", () => { renderHistory(); redraw(); });  // the note line says the Ref's range\n",
     "")

TIPS = "notes/framework/scripts_archive/frontend_edits/info_tips_texts_fra.py"
SENTENCES = [
    ("the line under Relative to Ref says why.", "the line under the buttons says why."),
    ("Relative to Ref draws every measurement shown against the reference: Difference in dB and degrees, Ratio as "
     "$|H|/|H_\\mathrm{ref}|$ and degrees, with Smoothing applied as to the magnitude.",
     "While a measurement is marked Ref, every measurement shown is drawn against it: the magnitude in dB re Ref, or as\n"
     "$|H|/|H_\\mathrm{ref}|$ (× Ref) with the Magnitude plot's Scale on Linear, and the phase in degrees re Ref, with\n"
     "Smoothing applied as to the magnitude; Ref again on the reference unmarks it, and the measurements are drawn as\n"
     "measured."),
    ("the line under Relative to Ref gives the reference's range", "the line under the buttons gives the reference's range"),
    ("The limits are not drawn while Relative to Ref is on.", "The limits are not drawn while a measurement is marked Ref."),
    ("With Relative to Ref it is the group delay of the phase difference.",
     "With a measurement marked Ref it is the group delay of the phase difference."),
]

C = "frontend/checks/fra_page_check.js"
edit(C,
     "        check(\"history: Relative to Ref off without a reference (1 = disabled)\", $(\"compare\").disabled ? 1 : 0, 1, 0);\n",
     "        check(\"the list Relative to Ref is gone: Ref and Scale take its place (1 = not in the page)\",\n"
     "              html.includes('id=\"fra-compare\"') ? 0 : 1, 1, 0);\n")
edit(C,
     "        check(\"history: Relative to Ref on with a reference (1 = enabled)\", $(\"compare\").disabled ? 0 : 1, 1, 0);\n",
     "")
edit(C,
     "        const at = (mode, id) => {\n"
     "            $(\"compare\").value = mode;\n"
     "            $(\"compare\").dispatch(\"change\");\n"
     "            run(\"cursor = 2; redraw()\");\n"
     "            return $(id + \"-cursor\").textContent;\n"
     "        };\n"
     "        const md = at(\"difference\", \"magnitude\"), pd = at(\"difference\", \"phase\");\n"
     "        check(\"Difference: the reference covers both, no warning on the note line (1 = none)\",\n"
     "              $(\"history-note\").className.includes(\"status-warning\") ? 0 : 1, 1, 0);\n"
     "        const [n21, n22] = [noOf(21), noOf(22)];\n"
     "        checkText(\"Difference: each shown measurement's magnitude re the reference\", md, `1000.0 Hz, #${n21} 0.00, #${n22} 1.00 dB re Ref`);\n"
     "        checkText(\"Difference: the phase re the reference\", pd, `1000.0 Hz, #${n21} 0.00, #${n22} -5.00 ° re Ref`);\n"
     "        const mr = at(\"ratio\", \"magnitude\");\n"
     "        checkText(\"Ratio: 10^(1/20) = 1.12 times the reference\", mr, `1000.0 Hz, #${n21} 1.00, #${n22} 1.12 × Ref`);\n"
     "        const mo = at(\"off\", \"magnitude\");\n"
     "        checkText(\"Off: each measurement as measured\", mo, `1000.0 Hz, #${n21} 0.00, #${n22} 1.00 dB`);\n",
     "        // with a measurement marked Ref the plots are relative to it, the magnitude's Scale choosing dB re Ref or\n"
     "        // x Ref (plan Section 51.7)\n"
     "        const at = (scale, id) => {\n"
     "            $(\"mag-scale\").value = scale;\n"
     "            $(\"mag-scale\").dispatch(\"change\");\n"
     "            run(\"cursor = 2; redraw()\");\n"
     "            return $(id + \"-cursor\").textContent;\n"
     "        };\n"
     "        const md = at(\"db\", \"magnitude\"), pd = at(\"db\", \"phase\");\n"
     "        check(\"Ref marked: the reference covers both, no warning on the note line (1 = none)\",\n"
     "              $(\"history-note\").className.includes(\"status-warning\") ? 0 : 1, 1, 0);\n"
     "        const [n21, n22] = [noOf(21), noOf(22)];\n"
     "        checkText(\"Ref marked, Scale dB: each shown measurement's magnitude in dB re the reference\", md,\n"
     "                  `1000.0 Hz, #${n21} 0.00, #${n22} 1.00 dB re Ref`);\n"
     "        checkText(\"Ref marked: the phase re the reference\", pd, `1000.0 Hz, #${n21} 0.00, #${n22} -5.00 ° re Ref`);\n"
     "        const mr = at(\"lin\", \"magnitude\");\n"
     "        checkText(\"Ref marked, Scale Linear: 10^(1/20) = 1.12 times the reference\", mr,\n"
     "                  `1000.0 Hz, #${n21} 1.00, #${n22} 1.12 × Ref`);\n"
     "        $(\"mag-scale\").value = \"db\";\n"
     "        $(\"mag-scale\").dispatch(\"change\");\n"
     "        run(`FraHistory.toggleRef(${idOf(21)})`);  // Ref unmarked, as Ref again on run 21 does\n"
     "        const mo = at(\"db\", \"magnitude\");\n"
     "        checkText(\"Ref unmarked: each measurement as measured\", mo, `1000.0 Hz, #${n21} 0.00, #${n22} 1.00 dB`);\n"
     "        run(`FraHistory.toggleRef(${idOf(21)})`);  // marked again for the checks that follow\n")
edit(C,
     "        // the reference deleted: Off again, Relative to Ref disabled\n",
     "        // the reference deleted: the plots as measured again\n")
edit(C,
     "        check(\"  Relative to Ref disabled again (1 = disabled)\", $(\"compare\").disabled ? 1 : 0, 1, 0);\n"
     "        $(\"compare\").value = \"off\";\n"
     "        $(\"compare\").dispatch(\"change\");\n",
     "")
edit(C,
     "        // a reference covering less than a measurement shown (the user's choice): with Relative to Ref on, the note\n",
     "        // a reference covering less than a measurement shown (the user's choice): with a reference marked, the note\n")
edit(C,
     "        const [refNo, no926] = [run(\"FraHistory.ref().no\"), run(\"FraHistory.last().no\")];\n"
     "        $(\"compare\").value = \"difference\";\n"
     "        $(\"compare\").dispatch(\"change\");\n",
     "        const [refNo, no926, refId] = [run(\"FraHistory.ref().no\"), run(\"FraHistory.last().no\"), run(\"FraHistory.ref().id\")];\n")
edit(C,
     "        $(\"compare\").value = \"off\";\n"
     "        $(\"compare\").dispatch(\"change\");\n"
     "        check(\"  Off: the note line counts the list again (1 = yes)\",\n",
     "        run(`FraHistory.toggleRef(${refId})`);  // Ref unmarked\n"
     "        check(\"  Ref unmarked: the note line counts the list again (1 = yes)\",\n")
edit(C,
     "        run(\"FraHistory.remove(FraHistory.ref().id)\");\n",
     "        run(`FraHistory.remove(${refId})`);\n")


def ws_pattern(sentence):
    """A sentence as a pattern that matches it whatever its line breaks and runs of spaces."""
    return re.compile(r"\s+".join(re.escape(w) for w in sentence.split()))


def main():
    if 'id="fra-compare"' not in Path(H).read_text(encoding="utf-8"):
        raise SystemExit("the list is gone already: nothing written")
    texts = {}
    for path, old, new in EDITS:
        if path not in texts:
            raw = Path(path).read_bytes().decode("utf-8")
            texts[path] = [raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"]
        if texts[path][0].count(old) != 1:
            raise SystemExit(f"{path}: the text occurs {texts[path][0].count(old)} times, expected 1; nothing written:\n{old}")
        texts[path][0] = texts[path][0].replace(old, new)
    raw = Path(TIPS).read_bytes().decode("utf-8")
    t, nl = raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"
    for old, new in SENTENCES:
        found = ws_pattern(old).findall(t)
        if len(found) != 1:
            raise SystemExit(f"{TIPS}: the sentence occurs {len(found)} times, expected 1; nothing written:\n{old}")
        t = ws_pattern(old).sub(lambda _: new, t, count=1)
    texts[TIPS] = [t, nl]
    for path, (t, nl) in texts.items():
        Path(path).write_bytes(t.replace("\n", nl).encode("utf-8"))
        print(f"{path}: edited")


if __name__ == "__main__":
    main()
