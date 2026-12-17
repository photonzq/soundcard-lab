"""Impedance page (impedance_plan.md, Section 9.4; the user's requests and choices):

- the dashed uncorrected trace on |Z| and Phase only while the tick Uncorrected is ticked: one tick in the results
  bar beside Representation, off by default, kept across reloads (data-persist);
- a Clear button after Snapshot in the Sweep panel that removes the device's sweep from the page and the gateway
  (the gateway's existing clear of the role device), after a question; usable while a sweep is shown and none runs.

Pages: frontend/web/impedance.html, impedance.js; checks: frontend/checks/impedance_page_check.js (the two checks of
the cursor's default hint "dashed: uncorrected" now tick the box first, the reference changed with the behaviour).
Each replacement must find its text exactly once; refuses to run twice. Run from the repository root.
"""
from pathlib import Path

EDITS = [
    ("frontend/web/impedance.html",
     '                    <option value="gp_bp">Gp and Bp</option>\n'
     '                </select>\n'
     '            </label>\n'
     '        </div>\n',
     '                    <option value="gp_bp">Gp and Bp</option>\n'
     '                </select>\n'
     '            </label>\n'
     '            <label class="small imp-rep-pick" title="Draws the uncorrected impedance, dashed, on |Z| and Phase">'
     '<input type="checkbox" id="imp-show-raw" data-persist> Uncorrected</label>\n'
     '        </div>\n'),
    ("frontend/web/impedance.html",
     '<button id="imp-snapshot" type="button" data-snapshot title="Takes a snapshot of every result on the Files page">'
     'Snapshot</button>\n',
     '</div>\n'
     '            <div class="buttons imp-save">\n'
     '                <button id="imp-snapshot" type="button" data-snapshot title="Takes a snapshot of every result on the Files page">'
     'Snapshot</button>\n'
     '                <button id="imp-clear" type="button" disabled title="Removes the device\'s sweep from this page and '
     'the gateway; asks first">Clear</button>\n'),
    ("frontend/web/impedance.css",
     ".imp-main .imp-save { margin-top: 6px; }\n",
     ".imp-main .imp-save { margin-top: 6px; }  /* two rows: Save result CSV and Save ZMA, then Snapshot and Clear,\n   which do not fit one line of the 320 px side bar together (impedance_plan.md, Section 9.4) */\n"),
    ("frontend/web/impedance.js",
     "    const series = {\n"
     "        abs: [result?.rep.abs, has ? result.raw_re.map((r, i) => Math.hypot(r, result.raw_im[i])) : null],\n"
     "        phase: [result?.rep.phase_deg, has ? result.raw_re.map((r, i) => Math.atan2(result.raw_im[i], r) * 180 / Math.PI) : null],\n",
     "    // the uncorrected trace, dashed, only while Uncorrected is ticked (off by default; impedance_plan.md, Section 9.4)\n"
     "    const showRaw = has && $(\"show-raw\").checked;\n"
     "    const series = {\n"
     "        abs: [result?.rep.abs, showRaw ? result.raw_re.map((r, i) => Math.hypot(r, result.raw_im[i])) : null],\n"
     "        phase: [result?.rep.phase_deg, showRaw ? result.raw_re.map((r, i) => Math.atan2(result.raw_im[i], r) * 180 / Math.PI) : null],\n"),
    ("frontend/web/impedance.js",
     "function redraw() { requestDraw(\"response\"); }\n",
     "function redraw() { requestDraw(\"response\"); }\n"
     "$(\"show-raw\").addEventListener(\"change\", redraw);\n"
     "// Clear: the device's sweep removed from the page and the gateway, after a question (Section 9.4)\n"
     "$(\"clear\").addEventListener(\"click\", () => {\n"
     "    if (confirm(\"Clear the device's sweep? It is gone unless it was saved or snapshotted.\"))\n"
     "        send({action: \"clear\", role: \"device\"});\n"
     "});\n"),
    ("frontend/web/impedance.js",
     "        const defaultHint = raw ? (tsOverlay ? \"dashed: uncorrected / T/S fit\" : \"dashed: uncorrected\") : \"\";\n",
     "        const defaultHint = raw ? (tsOverlay ? \"dashed: uncorrected / T/S fit\" : \"dashed: uncorrected\") :\n"
     "            tsOverlay ? \"dashed: T/S fit\" : \"\";  // the fit's overlay named also with Uncorrected off\n"),
    ("frontend/web/impedance.js",
     "    $(\"csv\").disabled = $(\"zma\").disabled = !has;\n",
     "    $(\"csv\").disabled = $(\"zma\").disabled = !has;\n"
     "    $(\"clear\").disabled = !has || imp.pending !== null;  // not while a sweep runs (Section 9.4)\n"),
    ("frontend/checks/impedance_page_check.js",
     "checkText(\"IMP-18: the |Z| readout's default names no equation the page does not show\", $(\"abs-cursor\").textContent,\n"
     "          \"dashed: uncorrected\");\n",
     "// the uncorrected trace only while Uncorrected is ticked, off by default (impedance_plan.md, Section 9.4)\n"
     "check(\"Uncorrected: off by default (1 = unticked)\", $(\"show-raw\").checked ? 0 : 1, 1, 0);\n"
     "checkText(\"Uncorrected off: the |Z| readout names no dashed trace\", $(\"abs-cursor\").textContent, \"\");\n"
     "$(\"show-raw\").checked = true;\n"
     "$(\"show-raw\").dispatch(\"change\");\n"
     "run(\"drawResponse()\");\n"
     "checkText(\"IMP-18: the |Z| readout's default names no equation the page does not show\", $(\"abs-cursor\").textContent,\n"
     "          \"dashed: uncorrected\");\n"
     "// Clear after Snapshot: usable with a sweep shown, asks, then sends the clear of the device's sweep\n"
     "check(\"Clear: usable with a sweep shown (0 = enabled)\", $(\"clear\").disabled ? 1 : 0, 0, 0);\n"
     "socket.sent.length = 0;\n"
     "$(\"clear\").click();\n"
     "checkText(\"Clear: the clear of the device's sweep sent after the question\", JSON.stringify(socket.sent.at(-1) || {}),\n"
     "          JSON.stringify({type: \"impedance\", action: \"clear\", role: \"device\"}));\n"
     "sandbox.confirm = () => false;\n"
     "socket.sent.length = 0;\n"
     "$(\"clear\").click();\n"
     "check(`Clear answered Cancel: nothing sent (${socket.sent.length} sent)`, socket.sent.length, 0, 0);\n"
     "sandbox.confirm = () => true;\n"),
]


def main():
    if 'id="imp-show-raw"' in Path("frontend/web/impedance.html").read_text(encoding="utf-8"):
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
