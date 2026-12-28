"""frontend/checks/impedance_page_check.js gains the Impedance page's checks of the ZMA import (plan Section 169):
TextEncoder in the stand-in's globals, the heading naming them, and a block before the summary: Import ZMA... usable
and greyed while the device is swept, a file's text sent as device_import, a file too large for a page message
refused on the Sweep panel's line until the panel's next action, the result bar of an imported file, the measured
ratio's readout and the uncorrected curve left out for it, and the T/S capture named by the file. Exact replacements
found once; the file keeps its CRLF line ends.

    python edit_impedance_page_check.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "frontend" / "checks" / "impedance_page_check.js"

BLOCK = r'''
    // ---- Import ZMA (framework_plan.md, Section 169; interfaces.md, Section 13.1) ----------------------------------
    console.log("Import ZMA (Section 169)");
    {
        const run = code => vm.runInContext(code, sandbox);
        deliver(stateMsg());
        check("idle: Import ZMA usable (0 = not greyed)", $("zma-import").disabled ? 1 : 0, 0, 0);
        deliver(stateMsg({phase: "measuring", pending: "device"}));
        check("the device being swept: Import ZMA greyed (1 = yes)", $("zma-import").disabled ? 1 : 0, 1, 0);
        deliver(stateMsg({phase: "measuring", pending: "thru"}));
        check("a step being measured: Import ZMA usable (0 = not greyed)", $("zma-import").disabled ? 1 : 0, 0, 0);
        deliver(stateMsg());
        socket.sent.length = 0;
        const zmaText = "Freq Mag Phase\r\n100 8 0\r\n1000 10 90\r\n";
        $("zma-file").files = [{name: "cone.zma", text: async () => zmaText}];
        $("zma-file").dispatch("change");
        await settle();
        checkText("a file chosen: its text and name sent as device_import", JSON.stringify(socket.sent),
                  JSON.stringify([{type: "impedance", action: "device_import", name: "cone.zma", text: zmaText}]));
        socket.sent.length = 0;
        $("zma-file").files = [{name: "big.zma", text: async () => "1000 8 0\n".repeat(120000)}];
        $("zma-file").dispatch("change");
        await settle();
        check(`a file of 1.08 MB: nothing sent (${socket.sent.length} sent)`, socket.sent.length, 0, 0);
        checkText("  refused on the Sweep panel's line", $("message").textContent,
                  "Not imported: big.zma is too large to send, 1.1 MiB as a message, 1 MiB at most.");
        check("  in the error colour (1 = yes)", $("message").classList.contains("status-error") ? 1 : 0, 1, 0);
        for (let k = 0; k < 2; k++) deliver(stateMsg());
        checkText("  after two states: still there", $("message").textContent,
                  "Not imported: big.zma is too large to send, 1.1 MiB as a message, 1 MiB at most.");
        $("measure").click();
        checkText("  Measure device clicked: gone", $("message").textContent, "");
        const nulls = [null, null, null];
        deliver({type: "impedance_result", run: 0, measured_at: now, imported: {name: "cone.zma", points: 3},
                 mode: "series", r: {ohm: 100}, std: {ohm: 1000}, used: [], skipped: [], set_name: "",
                 f: [100, 1000, 10000], rep: Object.fromEntries(keys.map(k => [k, [8, 10, 12]])),
                 raw_re: nulls, raw_im: nulls, coherence: nulls, flags: [0, 0, 0], flag_names: {},
                 z_re: [8, 0, 0], z_im: [0, 10, -12], h_re: nulls, h_im: nulls,
                 params: {r_eff_re: nulls, r_eff_im: nulls, y_re: nulls, y_im: nulls, z_l_re: nulls, z_l_im: nulls,
                          h_thru_re: nulls, h_thru_im: nulls}});
        const bar = $("result-info").textContent;
        check(`an imported file's result bar names it ("${bar}"; 1 = yes)`,
              bar.startsWith("Imported from cone.zma at ") &&
              bar.endsWith(" · 3 points · |Z| and phase as the file gives them, no calibration applied") ? 1 : 0, 1, 0);
        check("  Save result CSV and Save ZMA usable (0 = greyed none)",
              ($("csv").disabled ? 1 : 0) + ($("zma").disabled ? 1 : 0), 0, 0);
        checkText("  the measured ratio at the cursor: none", run("paramText('h_m', 1)"), "-");
        $("show-raw").checked = true;
        $("show-raw").dispatch("change");
        check("  Uncorrected ticked: the corrected impedance alone in the Nyquist pop-up (count)",
              run("nyquistCurves().length"), 1, 0);
        $("show-raw").checked = false;
        $("show-raw").dispatch("change");
        checkText("  a T/S capture of it named by the file",
                  run(`tsSweepText({run: 0, imported: "cone.zma", measured_at: null, points: 3, f_lo: 100,
                                    f_hi: 10000})`).split(",")[0], "imported cone.zma");
        deliver({type: "impedance_result", f: []});
    }

    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");'''

EDITS = [
    ("""    WebSocket: FakeSocket,
    Option,
""", """    WebSocket: FakeSocket,
    Option,
    TextEncoder,  // the size of a ZMA file's message (Import ZMA, Section 169)
"""),
    ("""// named until the next action on the sets panel (IMP-6). No browser""",
     """// named until the next action on the sets panel (IMP-6); Import ZMA (framework_plan.md, Section 169): the file sent as
// device_import, one too large refused on the Sweep panel's line, an imported file's result bar and the readouts it
// has none for. No browser"""),
    ("""
    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");""",
     BLOCK),
]

raw = P.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
for old, new in EDITS:
    n = s.count(old)
    if n != 1:
        sys.exit(f"found {n} times: {old[:70]!r}")
    s = s.replace(old, new)
P.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", P.name)
