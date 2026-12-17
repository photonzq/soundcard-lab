"""frontend/checks/fra_page_check.js: a section for Align delay and the delay kept (framework_plan.md, Section 89;
interfaces.md, Section 13.5), after the 1k Norm switch's. Run from the repository's root."""
import pathlib

p = pathlib.Path("frontend/checks/fra_page_check.js")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")

SECTION = r'''
    // ---- Align delay and the delay kept (framework_plan.md, Section 89; interfaces.md, Section 13.5) ----------------
    console.log("Align delay and the delay kept (framework_plan.md, Section 89)");
    {
        const sock = sockets[sockets.length - 1];
        const none = "No delay kept: the next stepped run aligns first.";
        vm.runInContext("pending = false; status = {run: 0, phase: 'idle', done: 0, total: 0}", sandbox);
        $("method").value = "stepped";
        $("mode").value = "single";
        deliver(stateMsg());
        $("mode").dispatch("change");
        check("stepped sine, one input: Align time, Align delay and the line shown (1 = yes)",
              !$("align").hidden && !$("align-run").hidden && !$("align-line").hidden ? 1 : 0, 1, 0);
        check("  Align delay enabled (1 = yes)", $("align-run").disabled ? 0 : 1, 1, 0);
        checkText("  no delay kept yet: the line", $("align-text").textContent, none);
        check("  x disabled with nothing to forget (1 = disabled)", $("align-forget").disabled ? 1 : 0, 1, 0);
        check("  the Align time in a form of its own, so that Run does not check it (1 = yes)",
              $("align").getAttribute("form") === "fra-align-form" ? 1 : 0, 1, 0);
        $("mode").value = "pair";
        $("mode").dispatch("change");
        check("two inputs: the field, the button and the line hidden (1 = yes)",
              $("align").hidden && $("align-run").hidden && $("align-line").hidden ? 1 : 0, 1, 0);
        check("  the hidden field disabled (1 = yes)", $("align").disabled ? 1 : 0, 1, 0);
        $("mode").value = "single";
        $("mode").dispatch("change");
        $("method").value = "impulse";
        $("method").dispatch("change");
        check("the impulse methods: hidden (1 = yes)",
              $("align").hidden && $("align-run").hidden && $("align-line").hidden ? 1 : 0, 1, 0);
        $("method").value = "stepped";
        $("method").dispatch("change");

        // Align delay sends the time, the level, the outputs and the response input
        $("align").value = "2.5";
        $("level").value = "-18";
        $("level").dispatch("input");
        const n0 = sock.sent.length;
        $("align-run").click();
        const msg = sock.sent.slice(n0).find(q => q.type === "fra" && q.action === "align");
        check("Align delay: sent (1 = yes)", msg ? 1 : 0, 1, 0);
        check("  the Align time (s)", msg ? msg.seconds : NaN, 2.5, 0);
        check("  the stimulus peak (dBFS)", msg ? msg.dbfs : NaN, -18, 1e-9);
        check("  the outputs (mask)", msg ? msg.outputs : NaN, 1, 0);
        check("  the response input (from 0)", msg ? msg.response : NaN, Number($("response").value), 0);
        check("  Align delay disabled while the reply is awaited (1 = disabled)", $("align-run").disabled ? 1 : 0, 1, 0);
        deliver({type: "fra_reply", action: "align", ok: true, run: 900, total: 0, message: "Aligning output and input.",
                 warning: ""});
        checkText("aligning: the run's line", $("message").textContent, "Aligning output and input.");
        check("  Run and Align delay disabled, Cancel enabled (1 = yes)",
              $("start").disabled && $("align-run").disabled && !$("cancel").disabled ? 1 : 0, 1, 0);
        deliver({type: "fra_status", run: 900, kind: "align", phase: "complete", done: 1, total: 0,
                 message: "Delay aligned."});
        checkText("complete: the alignment's end said on the run's line", $("message").textContent, "Delay aligned.");
        check("  Align delay enabled again (1 = yes)", $("align-run").disabled ? 0 : 1, 1, 0);
        deliver({type: "fra_align", have: true, frames: 5137.25, ms: 107.0260417, quality: 0.987, at: 1765965600,
                 output: 0, response: 1, filtered: false, by: "align", seconds: 2.5});
        const t = new Date(1765965600 * 1000).toLocaleTimeString();
        checkText("the line: the delay in ms and in samples, its quality and when", $("align-text").textContent,
                  `Delay 107.026 ms (5137.25 frames), quality 0.987, ${t}`);
        check("  its title: by Align delay, the output and the input (1 = yes)",
              $("align-text").title.includes("from Align delay, 2.5 s, output 1 to input 2;") ? 1 : 0, 1, 0);
        check("  x enabled (1 = yes)", $("align-forget").disabled ? 0 : 1, 1, 0);
        deliver({type: "fra_status", run: 901, phase: "complete", done: 2, total: 2, message: "Measurement complete."});
        checkText("a stepped run's end: left to the result bar, as before", $("message").textContent, "");
        deliver({type: "fra_align", have: true, frames: 5140.5, quality: 0.5, at: 1765965700, output: 1, response: 0,
                 filtered: true, by: "run", seconds: 0.35});
        check("a run's own burst, no rate known: in samples only, the title says so (1 = yes)",
              $("align-text").textContent.startsWith("Delay 5140.50 frames, quality 0.500, ") &&
              $("align-text").title.includes("from a run's own 0.35 s burst, output 2 to input 1 (filtered)") ? 1 : 0,
              1, 0);
        const n1 = sock.sent.length;
        $("align-forget").click();
        check("x: sends forget (1 = yes)",
              sock.sent.slice(n1).some(q => q.type === "fra" && q.action === "forget") ? 1 : 0, 1, 0);
        deliver({type: "fra_reply", action: "forget", ok: true, run: null, total: null, message: "delay forgotten",
                 warning: ""});
        deliver({type: "fra_align", have: false});
        checkText("forgotten: the line", $("align-text").textContent, none);
        check("  x disabled again (1 = disabled)", $("align-forget").disabled ? 1 : 0, 1, 0);
        check("  nothing said on the run's line by the reply (1 = empty)", $("message").textContent === "" ? 1 : 0, 1, 0);

        // the Align time kept with the setup (align_s)
        $("align").value = "3";
        $("form").dispatch("change", {target: $("align")});
        const last = sock.sent[sock.sent.length - 1];
        check("the Align time sent with the setup (s)", last && last.action === "settings" ? last.settings.align_s : NaN,
              3, 0);
        deliver(Object.assign(stateMsg(), {fra_settings: {align_s: 4}}));
        check("  and follows the gateway's (s)", Number($("align").value), 4, 0);

        // an engine restart: the delay was the old engine's
        deliver({type: "fra_align", have: true, frames: 1, ms: 0.02, quality: 1, at: 1765965800, output: 0, response: 0,
                 filtered: false, by: "align", seconds: 1});
        deliver(stateMsg({pid: 101}));
        checkText("an engine restart: the line says none", $("align-text").textContent, none);
    }
'''

anchor = '''
    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");'''
if s.count(anchor) != 1:
    raise SystemExit("anchor not found once")
s = s.replace(anchor, SECTION + anchor)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("section added;", "crlf" if crlf else "lf")

# The setup tip's wording changed with the delay kept (tips_fra_align.py): the check of FRA-17 follows it (reference
# data maintained with the behaviour change).
raw = p.read_bytes()
s = raw.decode("utf-8").replace("\r\n", "\n")
old = '''              "0 dB when the input reads the level played). Phase is relative to the stimulus, with the path's delay, " +
              "found from a 0.35 s noise burst before the steps, removed.");'''
new = '''              "0 dB when the input reads the level played). Phase is relative to the stimulus, with the path's delay " +
              "removed: the delay kept (Align delay), or else one found from a 0.35 s noise burst before the steps.");'''
if s.count(old) == 1:
    s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("FRA-17 reference follows the new wording")
elif s.count(new) != 1:
    raise SystemExit("FRA-17 check not found")
