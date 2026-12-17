"""frontend/checks/sweeps_page_check.js: a section for the delay shared with the FRA page (framework_plan.md, Section
89.7): Align time following the FRA's setting and sending it, Align delay's message at the sweep's highest level,
the alignment's status on the message line, the line of the delay kept and x. Run from the repository's root."""
import pathlib

p = pathlib.Path("frontend/checks/sweeps_page_check.js")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")

SECTION = r'''
console.log("the delay shared with the FRA page (framework_plan.md, Section 89.7)");
{
    const T = openPage({});
    T.socket.onopen();
    T.deliver(state({sweep_settings: null, fra_settings: {align_s: 2.5}}));
    const none = "No delay kept: a sweep without a reference input aligns first.";
    yes("the Align time follows the FRA's setting (2.5 s)", T.byId("sw-align").value === "2.5");
    yes("  in a form of its own, so that Run does not check it", T.byId("sw-align").getAttribute("form") === "sw-align-form");
    yes("no delay kept yet: the line says so", T.byId("sw-align-text").textContent === none);
    yes("  Align delay enabled with both streams, x disabled",
        !T.byId("sw-align-run").disabled && T.byId("sw-align-forget").disabled);
    T.set("sw-align", "3");
    const kept = T.last("fra");
    yes("a changed Align time goes to the FRA's settings (align_s 3)",
        kept && kept.action === "settings" && kept.settings.align_s === 3);
    // levels -60 to -1 dBFS in 2 dB steps: the highest played is -60 + 29 x 2 = -2 dBFS
    T.set("sw-lstart", "-60");
    T.set("sw-lstop", "-1");
    T.set("sw-lstep", "2");
    T.click("sw-align-run");
    const a = T.last("fra");
    yes("Align delay: sent with the time, the sweep's highest level (-2 dBFS), its outputs and response input",
        a && a.action === "align" && a.seconds === 3 && a.dbfs === -2 && a.outputs === 1 && a.response === 0 &&
        a.filtered === false);
    yes("  and disabled while the reply is awaited", T.byId("sw-align-run").disabled);
    T.deliver({type: "fra_reply", action: "align", ok: true, run: 7, total: 0, message: "Aligning output and input.",
               warning: ""});
    yes("the reply: the message line says it aligns", T.byId("sw-message").textContent === "Aligning output and input.");
    T.deliver(state({sweep_settings: null, fra_phase: "aligning"}));
    yes("  while the FRA aligns, Align delay disabled", T.byId("sw-align-run").disabled);
    T.deliver({type: "fra_status", run: 6, kind: "align", phase: "complete", done: 1, total: 0,
               message: "Delay aligned."});
    yes("another page's alignment does not write this page's line",
        T.byId("sw-message").textContent === "Aligning output and input.");
    T.deliver({type: "fra_status", run: 7, kind: "align", phase: "failed", done: 0, total: 0,
               message: "No alignment signal found."});
    yes("this page's alignment failing: said in the error colour",
        T.byId("sw-message").textContent === "No alignment signal found." &&
        /status-error/.test(T.byId("sw-message").className));
    T.deliver({type: "fra_status", run: 7, kind: "align", phase: "complete", done: 1, total: 0,
               message: "Delay aligned."});
    yes("this page's alignment done: 'Delay aligned.' without a colour",
        T.byId("sw-message").textContent === "Delay aligned." && !/status-/.test(T.byId("sw-message").className));
    T.deliver(state({sweep_settings: null, fra_phase: "complete"}));
    T.deliver({type: "fra_align", have: true, frames: 5137.25, ms: 107.0260417, quality: 0.987, at: 1765965600,
               output: 0, response: 0, filtered: false, by: "align", seconds: 3});
    const t = T.ev("new Date(1765965600 * 1000).toLocaleTimeString()");
    yes("the line: the delay in ms and in samples, its quality and when",
        T.byId("sw-align-text").textContent === `Delay kept: 107.026 ms (5137.25 frames), quality 0.987, ${t}`);
    yes("  its title says it is shared with the FRA page", /shared with the FRA page\.$/.test(T.byId("sw-align-text").title));
    yes("  x enabled", !T.byId("sw-align-forget").disabled);
    T.click("sw-align-forget");
    yes("x: sends forget", T.last("fra")?.action === "forget");
    T.deliver({type: "fra_reply", action: "forget", ok: true, run: null, total: null, message: "delay forgotten",
               warning: ""});
    T.deliver({type: "fra_align", have: false});
    yes("forgotten: the line says none, x disabled",
        T.byId("sw-align-text").textContent === none && T.byId("sw-align-forget").disabled);
    T.deliver({type: "fra_reply", action: "align", ok: false, run: null, total: null,
               message: "A sweep is running on the Sweeps page: cancel it first.", warning: ""});
    yes("a refused Align delay: in the error colour", /status-error/.test(T.byId("sw-message").className));
}
'''
anchor = '''
console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : `${passed} of ${passed} checks pass`);'''
if s.count(anchor) != 1:
    raise SystemExit("anchor not found once")
s = s.replace(anchor, SECTION + anchor)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("section added")
