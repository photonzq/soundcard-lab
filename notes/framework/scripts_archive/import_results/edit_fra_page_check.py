"""frontend/checks/fra_page_check.js gains the FRA page's checks of Import... (plan Section 169): fra_import.js loaded
after fra_history.js as fra.html loads it, the heading naming the checks, and a block before the summary: an FRD file
with a phase added as a measurement (its entry, the list's text, the note, the result line, the curve fit's data
without an SNR), a file without a phase sent to the gateway for its minimum phase and added once the reply comes, a
reply that failed and a file refused, each named on the note line in the error colour until the next action in the
list. Exact replacements found once; CRLF kept.

    python edit_fra_page_check.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "frontend" / "checks" / "fra_page_check.js"

BLOCK = r'''
    // ---- Import… (framework_plan.md, Section 169; interfaces.md, Section 30.6) ------------------------------------
    console.log("Import… (Section 169)");
    {
        const run = code => vm.runInContext(code, sandbox);
        const sock = sockets[sockets.length - 1];
        const count = () => run("FraHistory.list().length");
        const last = () => run("FraHistory.last()");
        const note = () => $("history-note");
        const choose = async (name, text) => {
            $("hist-import-file").files = [{name, text: async () => text}];
            $("hist-import-file").dispatch("change");
            await tick();
            await tick();
        };
        const minPhaseSent = () => sock.sent.filter(m => m.type === "fra" && m.action === "min_phase" &&
                                                    String(m.id).startsWith("import:"));
        const n0 = count(), sent0 = minPhaseSent().length;
        await choose("woofer.frd", "* a comment\nFreq SPL Phase\n20 80 10\n100 85 -20\n1000 90 -170\n2000 88 170\n");
        check("an FRD file with a phase: one more measurement (count)", count() - n0, 1, 0);
        check("  no minimum phase asked for (count)", minPhaseSent().length - sent0, 0, 0);
        const a = last();
        checkText("  picked last, named by the file, drawn as a line, marked imported",
                  JSON.stringify([a.result.imported.name, a.result.imported.format, a.result.method, a.result.run]),
                  JSON.stringify(["woofer.frd", "FRD", "impulse", 0]));
        checkText("  its phase unwrapped", JSON.stringify(a.result.unwrapped_phase_deg), "[10,-20,-170,-190]");
        check(`  its row in the list ("${$("history-list").children[0].textContent}"; 1 = named so)`,
              $("history-list").children[0].textContent.includes(`#${a.no} imported · woofer.frd · `) ? 1 : 0, 1, 0);
        check(`  the note line ("${note().textContent}"; 1 = says what was imported)`,
              note().textContent.startsWith(`Imported woofer.frd as #${a.no}: 4 points, `) &&
              !note().className.includes("status-error") ? 1 : 0, 1, 0);
        checkText("  the result line", $("result-info").textContent,
                  `Measurement ${a.no} · imported from woofer.frd (FRD): 4 points, gain and phase`);
        check("  the curve fit's data: its 4 points, no SNR (1 = yes)",
              run("(() => { const m = fitMeasurement(); return m && m.f.length === 4 && " +
                  "(!m.snr || m.snr.every(v => v === null)); })()") ? 1 : 0, 1, 0);
        // a file without a phase: the gateway's minimum phase of its gain first
        await choose("tweeter.csv", "frequency,gain\n1000,0\n10000,-3\n20000,-10\n");
        const ask = minPhaseSent().at(-1);
        checkText("a file without a phase: the minimum phase asked for",
                  JSON.stringify(ask && [ask.f, ask.mag_db, "phase_deg" in ask]),
                  JSON.stringify([[1000, 10000, 20000], [0, -3, -10], false]));
        check("  nothing added yet (count)", count() - n0, 1, 0);
        checkText("  the note line while it waits", note().textContent,
                  "Importing tweeter.csv: computing the minimum phase of its gain…");
        deliver({type: "fra_min_phase", id: ask.id, ok: true, min_phase_deg: [-1, -20, -40], min_gd_s: [0, 0, 0]});
        check("  the reply: added (count)", count() - n0, 2, 0);
        const b = last();
        checkText("  with the minimum phase, marked so",
                  JSON.stringify([b.result.rows[2], b.result.imported.min_phase]), JSON.stringify([[-1, -20, -40], true]));
        check(`  the note line ("${note().textContent}"; 1 = says so)`,
              note().textContent.endsWith(", the phase its minimum phase") ? 1 : 0, 1, 0);
        checkText("  the result line", $("result-info").textContent,
                  `Measurement ${b.no} · imported from tweeter.csv (text): 3 points, gain and the minimum phase of its gain`);
        // a reply that failed, and a file refused: named on the note line in the error colour
        await choose("flat.txt", "100 1\n200 2\n");
        deliver({type: "fra_min_phase", id: minPhaseSent().at(-1).id, ok: false, error: "No convergence."});
        checkText("a minimum phase that failed: not imported, the reason", note().textContent,
                  "Not imported: flat.txt: its minimum phase could not be computed (No convergence.)");
        check("  in the error colour, nothing added (1 = yes)",
              note().className.includes("status-error") && count() - n0 === 2 ? 1 : 0, 1, 0);
        await choose("comma.txt", "100,5 1,0 2,0\n200 1 2\n");
        checkText("a file refused: the reason", note().textContent,
                  "Not imported: comma.txt: line 1 writes a decimal comma: the reader takes a decimal point");
        $("history-list").dispatch("click");
        check("  gone at the next action in the list (1 = yes)", note().textContent.startsWith("Not imported") ? 0 : 1, 1, 0);
        run(`FraHistory.remove(${a.id}); FraHistory.remove(${b.id}); displayResult();`);
    }

    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");'''

EDITS = [
    ('''"fra_math.js", "fra_history.js",
                 "refine_ui.js"''',
     '''"fra_math.js", "fra_history.js",
                 "fra_import.js", "refine_ui.js"'''),
    ("""//   (asMeasuredModel).
//
//     node frontend/checks/fra_page_check.js""",
     """//   (asMeasuredModel),
// - Import… (Section 169): a file with a phase added as a measurement, one without a phase added once the gateway's
//   minimum phase of its gain comes, a reply that failed and a file refused named on the note line.
//
//     node frontend/checks/fra_page_check.js"""),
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
