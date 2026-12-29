"""Checks of the FRA page's external mode (framework_plan.md, Sections 176.8 to 176.11), added to
frontend/checks/fra_page_check.js before its summary line: unticking the last output, the fields with no output
ticked, the reasons Run is disabled, the start's fields, a free run's status line, an external result's bar and its
lines without markers, the External trigger's Hits and Window fields with their problems, and the curve fit's column
that takes the response window out. Run from the repository's root; the file keeps its own line endings."""
from pathlib import Path

p = Path("frontend/checks/fra_page_check.js")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
t = raw.replace("\r\n", "\n")
anchor = ('    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");\n'
          '    process.exitCode = failed.length ? 1 : 0;\n'
          '})();\n')
block = r'''    // ---- the external mode (framework_plan.md, Sections 176.8 to 176.10; as built, Section 176.11) ----------------
    console.log("the external mode: no output ticked, an external result, the External trigger's hits");
    {
        const run = code => vm.runInContext(code, sandbox);
        const sock = sockets[sockets.length - 1];
        const outState = outputs => ({...stateMsg(), fra_out: {outputs, playing: false, shared: {}}});
        $("method").value = "stepped";
        $("mode").value = "single";
        deliver(outState(1));
        const boxes = $("output").querySelectorAll("input");
        const n0 = sock.sent.length;
        boxes[0].checked = false;
        boxes[0].dispatch("change");
        const m0 = sock.sent[sock.sent.length - 1];
        check("unticking the last output: fra_outputs with mask 0, the box left unticked (1 = yes)",
              sock.sent.length === n0 + 1 && m0.type === "fra_outputs" && m0.mask === 0 && !boxes[0].checked ? 1 : 0,
              1, 0);
        deliver(outState(0));
        check("no output ticked: the line that says so shown (1 = yes)", !$("no-output").hidden ? 1 : 0, 1, 0);
        check("  the Delay field shown and enabled (1 = yes)",
              !$("x-delay").hidden && !$("x-delay").disabled ? 1 : 0, 1, 0);
        check("  the fields that act on a stimulus hidden: peak, settle, points, refinement, align (1 = yes)",
              ["level", "settle", "points", "refine", "align"].every(id => $(id).hidden) ? 1 : 0, 1, 0);
        check("  the outputs' boxes kept, to tick one again (1 = yes)", !$("output").hidden ? 1 : 0, 1, 0);
        checkText("  one input: the reason Run is disabled", $("reference-warn").textContent,
                  "No output ticked: choose a reference input.");
        check("  one input: Run disabled (1 = yes)", $("start").disabled ? 1 : 0, 1, 0);
        $("mode").value = "pair";
        $("reference").value = "1";
        $("response").value = "0";
        deliver(outState(0));
        check("  two inputs: Run enabled, no reason given (1 = yes)",
              !$("start").disabled && $("reference-warn").hidden ? 1 : 0, 1, 0);
        $("x-delay").value = "2.5";
        const n1 = sock.sent.length;
        $("start").dispatch("click");
        const s1 = sock.sent.slice(n1).find(m => m.type === "fra" && m.action === "start");
        check("  Run: a stepped start, outputs 0, delay_s 0.0025 (1 = yes)",
              s1 && s1.method === "stepped" && s1.outputs === 0 && Math.abs(s1.delay_s - 0.0025) < 1e-12 ? 1 : 0, 1, 0);
        deliver({type: "fra_reply", action: "start", ok: true, run: 60, total: 0, message: "Averaging the inputs.",
                 warning: ""});
        deliver({type: "fra_status", run: 60, kind: "external", phase: "measuring", done: 37, total: 0,
                 message: "Averaging the inputs."});
        checkText("  a free run's status line", $("message").textContent,
                  "Averaged 37 segments; Cancel ends the run with the average.");
        // the free run's result: three bins, the counts under "external"
        const rows = Array.from({length: 15}, () => [null, null, null]);
        rows[0] = [93.75, 99.609375, 105.46875];
        rows[1] = [-6, -6.1, -6.2];
        rows[2] = [0, -1, -2];
        rows[3] = [-5.9, -6, -6.1];
        rows[4] = [0, -1, -2];
        rows[5] = [0.99, 0.98, 0.97];
        rows[10] = [29.75, 26.75, 25];
        deliver({type: "fra_result", run: 60, method: "stepped", level_dbfs: null, settle_ms: 0, dwell_ms: 170.6667,
                 dwell_max_ms: 170.6667, offset_frames: 0, sample_rate: 48000, output: -1, response: 0, reference: 1,
                 normalized: false, rows, filtered: false,
                 external: {mode: 1, segments: 186, equivalent: 176.26, rejected: 2, breaks: 1, missed: 0, nfft: 8192,
                            hop: 4096, bin_hz: 5.859375, delay_s: 0.0025, tau_w_s: 0, hits: 0, low_hz: 90,
                            high_hz: 110}});
        deliver({type: "fra_status", run: 60, kind: "external", phase: "complete", done: 186, total: 0,
                 message: "Averaging stopped."});
        onlyNewest();
        run("displayResult()");
        const bar = $("result-info").textContent;
        check(`  the result bar ("${bar}"; 1 = says what was averaged)`,
              bar.includes("no output, running free · Input 1 / Input 2 · 186 segments of 170.7 ms, worth 176.3") &&
              bar.includes("bins 5.859 Hz apart") && bar.includes("delay 2.500 ms") && bar.includes("2 left out") &&
              bar.includes("1 break") ? 1 : 0, 1, 0);
        check("  kept with its counts under external, which draws it as lines without markers (1 = yes)",
              run("(() => { const r = FraHistory.last().result; return !!r.external; })()") ? 1 : 0, 1, 0);
        // the External trigger: Hits averaged and the Window time constant, and their problems in the engine's words
        $("method").value = "impulse";
        $("excitation").value = "6";
        deliver(outState(0));
        check("the External trigger: Hits averaged and Window time constant shown (1 = yes)",
              !$("hits").hidden && !$("tau-w").hidden ? 1 : 0, 1, 0);
        check("  no output ticked: Run not held back by it (1 = no reason given)",
              $("reference-warn").hidden ? 1 : 0, 1, 0);
        $("hits").value = "4";
        $("tau-w").value = "0.2";
        $("mode").value = "single";
        deliver(outState(0));
        $("start").dispatch("click");
        checkText("  four hits with one input: refused by the page", $("message").textContent,
                  "Averaging hits needs a reference input.");
        $("mode").value = "pair";
        deliver(outState(0));
        const n2 = sock.sent.length;
        $("start").dispatch("click");
        const s2 = sock.sent.slice(n2).find(m => m.type === "fra" && m.action === "start");
        check("  four hits with two inputs: the start carries hits 4 and tau_w_s 0.2 (1 = yes)",
              s2 && s2.excitation === 6 && s2.hits === 4 && s2.tau_w_s === 0.2 ? 1 : 0, 1, 0);
        // a log sweep with no output: Run disabled with the reason
        $("excitation").value = "0";
        deliver(outState(0));
        checkText("a log sweep with no output: the reason Run is disabled", $("reference-warn").textContent,
                  "No output is ticked: use the Stepped sine or External trigger.");
        check("  Run disabled (1 = yes)", $("start").disabled ? 1 : 0, 1, 0);
        $("method").value = "stepped";
        $("excitation").value = "0";
        $("mode").value = "single";
        $("hits").value = "1";
        $("tau-w").value = "0";
        deliver(outState(1));
        check("an output ticked again: the stimulus's fields back, the line and the Delay gone (1 = yes)",
              !$("level").hidden && !$("settle").hidden && $("no-output").hidden && $("x-delay").hidden ? 1 : 0, 1, 0);
    }

'''
assert t.count(anchor) == 1
t = t.replace(anchor, block + anchor)
if crlf:
    t = t.replace("\n", "\r\n")
p.write_bytes(t.encode("utf-8"))
print("fra_page_check.js: external-mode checks added")
