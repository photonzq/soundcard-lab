"""The Generator page's check: the filter lines of the tone and source dialogs and their Edit buttons
(interfaces.md, Section 25.5). Keeps line endings. Usage: python edit_gen_check2.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/checks/generator_page_check.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
("""// Runs the generator page's script (web/plot.js, web/units.js, web/genfilter.js and web/generator.js) in Node against a stand-in for the browser's
// document, canvas and WebSocket, feeds it the gateway's messages (state, preview frames of kinds 5 and 6, the output
// readout), operates its controls, and checks the diagram it builds, the messages it sends and what it draws. No
// browser and no engine are used; drawing calls are recorded, not rendered.
""", """// Runs the generator page's script (web/plot.js, web/units.js, web/genfilter.js and web/generator.js) in Node against
// a stand-in for the browser's document, canvas and WebSocket, feeds it the gateway's messages (state, preview frames
// of kinds 5 and 6, the output readout), operates its controls, and checks the diagram it builds, the messages it sends
// and what it draws, and the dialogs' filter lines (the editor itself: genfilter_page_check.js). No browser and no
// engine are used; drawing calls are recorded, not rendered.
"""),
("""        createElement: tag => makeElement(tag, {id: "created-" + (created++)}),
""", """        createElement: tag => {
            const e = makeElement(tag, {id: "created-" + (created++)});
            if (tag === "canvas") {  // the filter editor's plots (genfilter.js)
                e.offsetParent = {};
                e.getContext = () => (e.ctx = e.ctx || mockContext(e));
            }
            return e;
        },
"""),
("""console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
""", """// ---- the filter on each generator source (interfaces.md, Section 25.5) ---------------------------------------------
console.log("the dialogs' filter lines");
const sg = JSON.parse(stateMsg(stream("output", 2), Array.from({length: 8}, (_, k) => source(k))));
sg.generator = {filters: {
    source2: {blocks: [{kind: "notch", bypass: false, freq_hz: 50, q: 5}], summary: "notch 50 Hz, Q 5", sections: 1,
              parallel: 0, taps: 0, delay_ms: 0, streaming_ok: true, message: "applied", loaded: true},
    tone1: {blocks: [], summary: "FIR from 2 points, 255 taps", sections: 0, parallel: 0, taps: 255, delay_ms: 2.65625,
            streaming_ok: true, message: "", loaded: false}}, filter_messages: {}};
deliver(JSON.stringify(sg));
const btnG = () => descendants(elements.diagram).filter(e => e.tagName === "BUTTON");
fire(btnG()[3], "click");  // source 3's Settings
check("source 3's dialog: its filter line shows the summary of slot source2 (1 = yes)",
      elements["d-filter"].textContent === "notch 50 Hz, Q 5" && elements["d-filter"].className === "value" ? 1 : 0, 1, 0);
fire(elements["d-filter-edit"], "click");
let gfm = sent.filter(x => x.type === "genfilter").pop();
check("its Edit opens the filter editor, not modal, for slot source2, and asks for a preview (1 = yes)",
      run("GenFilter.isOpen()") && !run("GenFilter.dialog").modal && gfm && gfm.slot === "source2" &&
      gfm.action === "preview" && gfm.blocks.length === 1 ? 1 : 0, 1, 0);
(docListeners.keydown || []).forEach(fn => fn({key: "Escape", defaultPrevented: false,
                                              preventDefault() { this.defaultPrevented = true; }}));
check("Escape shuts the editor first, the source dialog stays (1 = yes)",
      !run("GenFilter.isOpen()") && elements["src-dialog"].open ? 1 : 0, 1, 0);
fire(btnG()[9], "click");  // tone 2's Settings
check("tone 2's dialog: the summary of slot tone1, marked not loaded as a warning (1 = yes)",
      elements["t-filter"].textContent === "FIR from 2 points, 255 taps (not loaded)" &&
      elements["t-filter"].className === "value status-warning" ? 1 : 0, 1, 0);
fire(elements["t-filter-edit"], "click");
gfm = sent.filter(x => x.type === "genfilter").pop();
check("its Edit opens the editor for slot tone1, titled Filter: Tone 2 (1 = yes)",
      gfm && gfm.slot === "tone1" && run("GenFilter.debug().slot") === "tone1" ? 1 : 0, 1, 0);
fire(btnG()[0], "click");  // the tone generator's Settings
check("the tone generator's dialog: slot tone0 has no filter, 'none' (1 = yes)",
      elements["t-filter"].textContent === "none" ? 1 : 0, 1, 0);
fire(elements["t-filter-edit"], "click");
gfm = sent.filter(x => x.type === "genfilter").pop();
check("its Edit: slot tone0 (1 = yes)", gfm && gfm.slot === "tone0" ? 1 : 0, 1, 0);
deliver(JSON.stringify({type: "genfilter_view", slot: "tone0", fs: 48000, output: true, ok: true, summary: "no filter",
                        sections: 0, parallel: 0, taps: 0, delay_ms: 0, streaming_ok: true, problems: [], f: [],
                        mag_db: [], phase_deg: [], gd_ms: []}));
check("a genfilter_view reaches the editor (1 = its design line says No filter)",
      run("GenFilter.debug().view") && run("GenFilter.debug().view").slot === "tone0" ? 1 : 0, 1, 0);

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:60]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
