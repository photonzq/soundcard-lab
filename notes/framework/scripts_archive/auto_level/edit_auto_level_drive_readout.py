"""The Impedance page's cursor readouts name the stimulus level of the point at the cursor under the automatic level,
the user's choice in place of a trace of it (framework_plan.md, Section 143.8): each plot's readout, the complex plane's
too, ends with ", Stim. -12.5 dBFS" (the user's words, Stimulus being the pages' name for what a measurement plays)
when the impedance_result carries drive_dbfs (a sweep made with the automatic level), and with nothing otherwise; the
page check's cases. Exact text replacements, each checked to occur once; a second run
changes nothing. Line ends kept.

Usage: python edit_auto_level_drive_readout.py <repository root>
"""
import pathlib
import sys

PAGE = [
    ("function showCursorTable() {\n",
     "// The stimulus level the point at index i was measured at, for a sweep made with the automatic level\n"
     "// (framework_plan.md, Section 143.8; the result's drive_dbfs): \", Stim. -12.5 dBFS\", the plots' readouts' last\n"
     "// part; nothing for a sweep without it.\n"
     "function stimulusText(i) {\n"
     "    const v = result?.drive_dbfs?.[i];\n"
     "    return Number.isFinite(v) ? `, Stim. ${v.toFixed(1)} dBFS` : \"\";\n"
     "}\n"
     "\n"
     "function showCursorTable() {\n"),
    ('            (raw ? "  (uncorrected " + quantity(key, raw[cursor]) + ")" : "") : defaultHint);\n',
     '            (raw ? "  (uncorrected " + quantity(key, raw[cursor]) + ")" : "") + stimulusText(cursor) : defaultHint);\n'),
    ('        si(im[cursor], "Ω") + " j" : "");\n',
     '        si(im[cursor], "Ω") + " j" + stimulusText(cursor) : "");\n'),
]

CHECK = [
    ('checkText("IMP-32: released, the pointer leaving clears it", $("defs-at").textContent, "(values at the cursor)");\n',
     'checkText("IMP-32: released, the pointer leaving clears it", $("defs-at").textContent, "(values at the cursor)");\n'
     "// the stimulus level at the cursor (framework_plan.md, Section 143.8): a sweep made with the automatic level\n"
     "// carries each point's, which the plots' readouts end with; a sweep without it names none\n"
     "{\n"
     '    const auto = {type: "impedance_result", run: 21, measured_at: now, mode: "series", r: {ohm: 100}, used: ["thru"],\n'
     '        skipped: [], set_name: "", f: [100, 1000, 10000], rep: Object.fromEntries(keys.map(k => [k, [1, 2, 3]])),\n'
     "        raw_re: [100, 100, 100], raw_im: [0, 0, 0], flags: [0, 0, 0], flag_names: {}, z_re: [1, 2, 3],\n"
     "        z_im: [0, 0, 0], params: {}, coherence: [1, 1, 1], h_re: [0.5, 0.5, 0.5], h_im: [0, 0, 0],\n"
     "        drive_dbfs: [-12.5, -3, null]};\n"
     "    deliver(auto);\n"
     '    run("cursor = 1; drawResponse()");\n'
     '    check(`the stimulus at the cursor: the |Z| readout ends with it ("${$("abs-cursor").textContent}"; 1 = yes)`,\n'
     '          $("abs-cursor").textContent.endsWith(", Stim. -3.0 dBFS") ? 1 : 0, 1, 0);\n'
     '    check(`  and the phase readout ("${$("phase-cursor").textContent}"; 1 = yes)`,\n'
     '          $("phase-cursor").textContent.endsWith(", Stim. -3.0 dBFS") ? 1 : 0, 1, 0);\n'
     '    checkText("  the readout\'s own text before it", $("abs-cursor").textContent.split(", Stim.")[0].split(": ")[0],\n'
     '              run("cursorFrequency(result.f, 1)"));\n'
     '    run("cursor = 2; drawResponse()");\n'
     '    check(`  a point without one names none ("${$("abs-cursor").textContent}"; 1 = none)`,\n'
     '          $("abs-cursor").textContent.includes("Stim.") ? 0 : 1, 1, 0);\n'
     "    deliver(Object.assign({}, auto, {run: 22, drive_dbfs: undefined}));\n"
     '    run("cursor = 1; drawResponse()");\n'
     '    check(`  a sweep made without the automatic level names none ("${$("abs-cursor").textContent}"; 1 = none)`,\n'
     '          $("abs-cursor").textContent.includes("Stim.") ? 0 : 1, 1, 0);\n'
     '    run("cursor = null; drawResponse()");\n'
     "    deliver(Object.assign({}, auto, {run: 3, drive_dbfs: undefined}));  // run 3 shown again, as the checks after need\n"
     "}\n"),
]

FILES = {"frontend/web/impedance.js": PAGE, "frontend/checks/impedance_page_check.js": CHECK}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = pathlib.Path(sys.argv[1])
    for rel, edits in FILES.items():
        p = root / rel
        raw = p.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        n = 0
        for old, new in edits:
            if new in text and old not in text.replace(new, ""):
                continue
            if text.count(old) != 1:
                sys.exit(f"{rel}: the text to replace occurs {text.count(old)} times: {old[:90]!r}")
            text = text.replace(old, new)
            n += 1
        p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print(rel, n, "edits")


if __name__ == "__main__":
    main()
