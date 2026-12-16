"""frontend/checks/page_logic_check.js: checks of the Invert second tick (plan Section 85.6): ticking it sends
`invert` and the box's summary says "second inverted", unticking sends false; a state from another page sets and clears
the tick; a negative correlation peak is marked "(inverted)"; the zero row's line still says "No peak".
Each replacement must find its text exactly once; refuses to run twice. Run from the repository root.
"""
from pathlib import Path

PATH = Path("frontend/checks/page_logic_check.js")
EDITS = [
    ('check("cross-spectrum on: noise line shown, summary names form and pair (1 = yes)",\n'
     '      !elements["cross-info"].hidden && elements["cross-sum"].textContent.includes("real part, channels 1 and 2") ? 1 : 0,\n'
     '      1, 0);\n',
     'check("cross-spectrum on: noise line shown, summary names form and pair (1 = yes)",\n'
     '      !elements["cross-info"].hidden && elements["cross-sum"].textContent.includes("real part, channels 1 and 2") ? 1 : 0,\n'
     '      1, 0);\n'
     '// Invert second (plan Section 85.6): the second channel with the opposite sign\n'
     'elements["cross-inv"].checked = true;\n'
     'fire("cross-inv");\n'
     'sm = sent.filter(m => m.type === "spectrum").pop();\n'
     'check("Invert second ticked: the message carries invert true (1 = yes)", sm.invert === true ? 1 : 0, 1, 0);\n'
     'check(`Invert second ticked: the summary says so ("${elements["cross-sum"].textContent}"; 1 = yes)`,\n'
     '      elements["cross-sum"].textContent.includes("real part, channels 1 and 2, second inverted") ? 1 : 0, 1, 0);\n'
     'elements["cross-inv"].checked = false;\n'
     'fire("cross-inv");\n'
     'sm = sent.filter(m => m.type === "spectrum").pop();\n'
     'check("Invert second unticked: the message carries invert false (1 = yes)", sm.invert === false ? 1 : 0, 1, 0);\n'
     'check("Invert second unticked: the summary no longer says so (1 = yes)",\n'
     '      elements["cross-sum"].textContent.includes("inverted") ? 0 : 1, 1, 0);\n'),
    ('    check("no noise line under a correlation form (cross-info empty)", elements["cross-info"].textContent.length, 0, 0);\n',
     '    check("no noise line under a correlation form (cross-info empty)", elements["cross-info"].textContent.length, 0, 0);\n'
     '    // a negative peak (plan Section 85.6): the second input inverts the signal the two share\n'
     '    deliver(JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: 0, segments: 8, target: 0,\n'
     '        run_state: "running", rejected: 0,\n'
     '        correlation: {form: "correlation", lag_frames: lag, delay_s: lag / 48000, peak: -0.997, a: 0, b: 1,\n'
     '                      inverted: false}}));\n'
     '    const cn = elements["corr-info"].textContent;\n'
     '    check(`a negative peak: the line gives it and marks it inverted ("${cn}"; 1 = yes)`,\n'
     '          cn.includes("0.997") && cn.includes("(inverted)") && cn.includes(lag.toFixed(2)) ? 1 : 0, 1, 0);\n'
     '    deliver(JSON.stringify(specState({cross: "correlation", invert: true})));\n'
     '    check("a state with invert from another page: the tick follows (1 = ticked)", elements["cross-inv"].checked ? 1 : 0, 1, 0);\n'
     '    check(`  and the summary says so ("${elements["cross-sum"].textContent}"; 1 = yes)`,\n'
     '          elements["cross-sum"].textContent.includes("second inverted") ? 1 : 0, 1, 0);\n'
     '    deliver(JSON.stringify(specState({cross: "correlation", invert: false})));\n'
     '    check("a state without invert: the tick follows (1 = unticked)", elements["cross-inv"].checked ? 0 : 1, 1, 0);\n'),
    ('    check(`no positive value: the line says so ("${elements["corr-info"].textContent}")`,\n',
     '    check(`a row of zeros: the line says no peak ("${elements["corr-info"].textContent}")`,\n'),
]


def main():
    raw = PATH.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if "Invert second ticked" in t:
        raise SystemExit("the checks are there already: nothing written")
    for old, new in EDITS:
        if t.count(old) != 1:
            raise SystemExit(f"the text to replace occurs {t.count(old)} times, expected 1; nothing written:\n{old}")
        t = t.replace(old, new)
    PATH.write_bytes(t.replace("\n", nl).encode("utf-8"))
    print(f"{PATH}: edited")


if __name__ == "__main__":
    main()
