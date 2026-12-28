"""The three small edits made for framework_plan.md Section 172.8 by scripts run by hand, kept here as they ran, one
function each. Argument: the repository's root, then which: app, wfcheck or bgcheck. Each anchor must occur once.

- app: frontend/web/app.js codes rows sent as floats with sgCode (as sgAddRows codes them) rather than BgSub.codeOf,
  names wfBg (it replaced wfSubtract) in the comments, and builds wfContext's bg and bgBottom from wfBg;
- wfcheck: frontend/checks/waterfall_page_check.js fills the stack to N slices (N()) before checking the text alone;
- bgcheck: frontend/checks/bg_subtract_check.py calls its waterfall test after the dialog's and describes it.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def apply(path, pairs, crlf_ok=False):
    p = root / path
    t = p.read_bytes().decode("utf-8")
    for a, b in pairs:
        assert t.count(a) == 1, (path, t.count(a), a[:70])
        t = t.replace(a, b)
    p.write_bytes(t.encode("utf-8"))


def app():
    apply("frontend/web/app.js", [
        ("    // while the background is subtracted (wfBg), the rows' codes less it (levels of floats coded as sgAddRows "
         "codes them)\n"
         "    const coded = (dv.getUint32(12, true) & SG_CDB_FLAG) !== 0, bg = wfBg(bins, dx, channel);\n",
         "    // while the background is subtracted (wfBg), the rows' codes less it, levels sent as floats coded as "
         "sgAddRows\n"
         "    // codes them (sgCode)\n"
         "    const coded = (dv.getUint32(12, true) & SG_CDB_FLAG) !== 0, bg = wfBg(bins, dx, channel);\n"),
        ("Int16Array.from(new Float32Array(buf, at, n), BgSub.codeOf);",
         "Int16Array.from(new Float32Array(buf, at, n), sgCode);"),
        ("// subtracted, the rows handed over, live or kept, are subtracted too (wfSubtract; Section 172.7); the slices "
         "already in",
         "// subtracted, the rows handed over, live or kept, are subtracted too (wfBg; Section 172.7); the slices "
         "already in"),
        ("// background is subtracted from the rows (wfSubtract), the text that names it",
         "// background is subtracted from the rows (wfBg), the text that names it"),
        ("// the cursor and the slices (sgCodeAt), and the rows handed to the 3D waterfall window (wfSubtract; Section "
         "172.7, the",
         "// the cursor and the slices (sgCodeAt), and the rows handed to the 3D waterfall window (wfBg; Section "
         "172.7, the"),
        ("    const st = bgState.spectrogram, on = !!(st.on && st.bg && sg.bins && st.bg.key === bgSgKey());\n"
         "    const bottom = on && st.bottomSet !== null ? parseFloat(st.bottomSet) : NaN;\n",
         "    const st = bgState.spectrogram, bg = sg.bins ? wfBg(sg.bins, sg.dx, sg.channel) : \"\";\n"
         "    const bottom = bg && st.bottomSet !== null ? parseFloat(st.bottomSet) : NaN;\n"),
        ("            bg: on ? bgCaptureText(\"spectrogram\") : \"\", bgBottom: Number.isFinite(bottom) ? bottom : null};",
         "            bg, bgBottom: Number.isFinite(bottom) ? bottom : null};"),
    ])


def wfcheck():
    apply("frontend/checks/waterfall_page_check.js", [
        ('    deliver(rowsMsg(Array.from({length: held}, (_, k) => -60 + k / 10), null, {bg: BG, bgBottom: -127}));\n'
         '    check("every slice held subtracted: the text alone (1 = yes)", yes(run("bgText()") === BG), 1, 0);\n',
         '    const n = run("N()");  // the slices the stack holds once full\n'
         '    deliver(rowsMsg(Array.from({length: n}, (_, k) => -60 + k / 10), null, {bg: BG, bgBottom: -127}));\n'
         '    check(`the stack filled with ${n} subtracted slices: the text alone (1 = yes)`,\n'
         '          yes(run("Math.min(slices.length, N())") === n && run("bgText()") === BG), 1, 0);\n'),
        ('          yes(run("bgText()") === `${BG}, in ${held - 1} of ${held} slices`), 1, 0);\n',
         '          yes(run("bgText()") === `${BG}, in ${n - 1} of ${n} slices`), 1, 0);\n'),
        ('    deliver(rowsMsg(Array.from({length: held}, () => -70), null, {bg: "", bgBottom: null}));\n',
         '    deliver(rowsMsg(Array.from({length: n}, () => -70), null, {bg: "", bgBottom: null}));\n'),
    ])


def bgcheck():
    p = root / "frontend/checks/bg_subtract_check.py"
    t = p.read_text(encoding="utf-8")
    a = "            await dialog(cdp)\n"
    assert t.count(a) == 1
    t = t.replace(a, a + "            await waterfall(cdp)\n")
    d = "- the gear's dialog: open for the plot, its line saying what is held, Escape shutting it;\n"
    assert t.count(d) == 1
    t = t.replace(d, d + (
        "- the rows handed to the 3D waterfall window (Section 172.7), to a stand-in window: raw while the switch is "
        "off;\n"
        "  with it pressed, the live rows and the slices asked for less the background, code for code as the 2D\n"
        "  spectrogram draws them, the tone by Eq. (568), the background named and Bottom's entry sent; raw again once\n"
        "  it is released;\n"))
    p.write_text(t, encoding="utf-8", newline="\n")


{"app": app, "wfcheck": wfcheck, "bgcheck": bgcheck}[sys.argv[2]]()
print("done", sys.argv[2])
