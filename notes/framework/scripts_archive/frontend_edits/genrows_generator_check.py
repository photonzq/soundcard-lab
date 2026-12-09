r"""frontend/checks/generator_page_check.js: the Generator page's rows and filter boxes (interfaces.md, Section 25.5).
The stand-in states list every row (state.generator.rows), so that the checks of the diagram by row number stay as
they were; the Settings buttons are told from the rows' other buttons by their text; the checks of the dialogs' filter
lines give way to checks of one row at first, Add, remove, a change of kind both ways and its refusal, the filter
boxes' text, a click on a box opening the editor for its slot, Add disabled when every slot has a row, and the
dialogs without filter lines. Keeps line endings. Usage: python genrows_generator_check.py <repository root>"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])
p = ROOT / "frontend/checks/generator_page_check.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
head, sep, _ = t.partition("// ---- the filter on each generator source (interfaces.md, Section 25.5) ---------------"
                           "------------------------------\n")
assert sep, "section not found"
t = head + r"""// ---- the rows and their filter boxes (interfaces.md, Section 25.5) -------------------------------------------------
console.log("rows and filter boxes");
const rowsState = (rows, gen, srcOver) => {
    const s = JSON.parse(stateMsg(stream("output", 2), Array.from({length: 8}, (_, k) => source(k, (srcOver || {})[k]))));
    s.generator = Object.assign({rows, added: rows.filter(r => r !== "tone0" && r !== "fra"), filters: {},
                                 filter_messages: {}, engine_slots: []}, gen || {});
    return s;
};
for (const id of ["src-dialog", "tone-dialog"]) if (elements[id].open) elements[id].close();
deliver(JSON.stringify(rowsState(["tone0", "fra"])));
const dg = () => descendants(elements.diagram);
const rowNames = () => dg().filter(e => e.className === "block-name").map(e => e.textContent.trim());
const boxes = () => dg().filter(e => e.className === "block filter-box");
const boxLines = k => boxes()[k].children.map(c => [c.textContent, c.className]);
const settingsOf = name => dg().filter(e => e.tagName === "BUTTON" && e.attrs["aria-label"] === `${name} settings`)[0];
const removeOf = name => dg().filter(e => e.className === "row-remove" && e.attrs["aria-label"] === `Remove ${name}`)[0];
check("one row at first: the tone generator, and the FRA excitation below (1 = those two rows)",
      rowNames().join("|") === "Tone generator|FRA excitation" ? 1 : 0, 1, 0);
check("neither has a remove button (count)", dg().filter(e => e.className === "row-remove").length, 0, 0);
check("a filter box per row (count)", boxes().length, 2, 0);
check("a slot without a filter: 'No filter', dimmed (1 = yes)",
      boxLines(0)[0][0] === "No filter" && /\bnone\b/.test(boxLines(0)[0][1]) ? 1 : 0, 1, 0);
check("the Add button is in the diagram, enabled, its reason's icon hidden (1 = yes)",
      dg().includes(elements["row-add-box"]) && !elements["row-add"].disabled && elements["row-add-full-i"].hidden ? 1 : 0,
      1, 0);
check("Add sits between the last row and the excitation's (top px: 26 + 62)",
      parseFloat(elements["row-add-box"].style.top), 26 + 62, 0);
let nR = sent.length;
fire(elements["row-add"], "click");
let mR = sent[sent.length - 1];
check("Add sends generator_rows add (1 = yes)",
      sent.length === nR + 1 && mR.type === "generator_rows" && mR.action === "add" ? 1 : 0, 1, 0);
deliver(JSON.stringify({type: "generator_rows_reply", action: "add", ok: true, slot: "tone1", message: ""}));
check("the reply before the state shows the row: no dialog yet (1 = yes)", elements["tone-dialog"].open ? 0 : 1, 1, 0);
deliver(JSON.stringify(rowsState(["tone0", "tone1", "fra"])));
check("the new row shown, Tone 2, between the tone generator and the excitation (1 = yes)",
      rowNames().join("|") === "Tone generator|Tone 2|FRA excitation" ? 1 : 0, 1, 0);
check("and its settings open at once, with Sine in its Kind list (1 = yes)",
      elements["tone-dialog"].open && elements["t-title"].textContent === "Tone 2" && !elements["t-kind"].hidden &&
      elements["t-kind"].value === "sine" ? 1 : 0, 1, 0);
check("an added row has a remove button, the tone generator none (count)",
      dg().filter(e => e.className === "row-remove").length, 1, 0);
fire(elements["row-add"], "click");
deliver(JSON.stringify({type: "generator_rows_reply", action: "add", ok: true, slot: "source0", message: ""}));
const filt = {source0: {blocks: [{kind: "highpass", bypass: false, type: "butterworth", order: 2, corner_hz: 20},
                                 {kind: "peaking", bypass: false, freq_hz: 1000, q: 1, gain_db: 6}],
                        summary: "high-pass 20 Hz (Butterworth, order 2); peaking 1 kHz, +6 dB, Q 1", sections: 2,
                        parallel: 0, taps: 0, delay_ms: 0, streaming_ok: true, message: "applied", loaded: true},
              tone1: {blocks: [{kind: "response", bypass: false, points: [[100, 0], [10000, -6]], taps: 255}],
                      summary: "FIR from 2 points, 255 taps", sections: 0, parallel: 0, taps: 255, delay_ms: 2.65625,
                      streaming_ok: true, message: "", loaded: false},
              fra: {blocks: [{kind: "notch", bypass: true, freq_hz: 50, q: 5}], summary: "all blocks bypassed",
                    sections: 0, parallel: 0, taps: 0, delay_ms: 0, streaming_ok: true, message: "", loaded: true}};
deliver(JSON.stringify(rowsState(["tone0", "tone1", "source0", "fra"], {filters: filt})));
check("Add again: Source 1 shown below Tone 2, and its settings open (1 = yes)",
      rowNames().join("|") === "Tone generator|Tone 2|Source 1|FRA excitation" && elements["src-dialog"].open &&
      !elements["tone-dialog"].open && elements["d-title"].textContent === "Source 1" ? 1 : 0, 1, 0);
check("Add moved below the new row (top px: 26 + 3 x 62)", parseFloat(elements["row-add-box"].style.top), 26 + 3 * 62, 0);
check("Source 1's box: the blocks in short, then the sections (1 = yes)",
      boxLines(2)[0][0] === "High-pass 20 Hz, peaking 1 kHz +6 dB" && boxLines(2)[1][0] === "2 sections" &&
      boxes()[2].title === filt.source0.summary ? 1 : 0, 1, 0);
check("Tone 2's box: taps and delay, '(not loaded)' as a warning (1 = yes)",
      boxLines(1)[0][0] === "FIR from 2 points" && boxLines(1)[1][0] === "255 taps, 2.66 ms (not loaded)" &&
      /status-warning/.test(boxLines(1)[1][1]) ? 1 : 0, 1, 0);
check("the excitation's box: every block bypassed, said dimmed (1 = yes)",
      boxLines(3)[0][0] === "All blocks bypassed" && /\bnone\b/.test(boxLines(3)[0][1]) && boxLines(3)[1][0] === "1 block" ?
      1 : 0, 1, 0);
fire(boxes()[2], "click");
let gm = sent.filter(x => x.type === "genfilter").pop();
check("a click on Source 1's box opens the filter editor, not modal, for slot source0, titled Filter: Source 1 (1 = yes)",
      run("GenFilter.isOpen()") && !run("GenFilter.dialog").modal && gm && gm.slot === "source0" &&
      gm.action === "preview" && gm.blocks.length === 2 &&
      descendants(run("GenFilter.dialog")).find(e => e.id === "gf-title").textContent === "Filter: Source 1" ? 1 : 0, 1, 0);
const esc = {key: "Escape", defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }};
(docListeners.keydown || []).forEach(fn => fn(esc));  // one event for every listener, as the browser has
check("Escape shuts the editor first, the source dialog stays (1 = yes)",
      !run("GenFilter.isOpen()") && elements["src-dialog"].open ? 1 : 0, 1, 0);
fire(boxes()[3], "click");
gm = sent.filter(x => x.type === "genfilter").pop();
check("the excitation's box: slot fra (1 = yes)", gm && gm.slot === "fra" && run("GenFilter.debug().slot") === "fra" ? 1 : 0,
      1, 0);
fire(boxes()[0], "click");
gm = sent.filter(x => x.type === "genfilter").pop();
check("the tone generator's box: slot tone0 (1 = yes)", gm && gm.slot === "tone0" ? 1 : 0, 1, 0);
deliver(JSON.stringify({type: "genfilter_view", slot: "tone0", fs: 48000, output: true, ok: true, summary: "no filter",
                        sections: 0, parallel: 0, taps: 0, delay_ms: 0, streaming_ok: true, problems: [], f: [],
                        mag_db: [], phase_deg: [], gd_ms: []}));
check("a genfilter_view reaches the editor (1 = yes)",
      run("GenFilter.debug().view") && run("GenFilter.debug().view").slot === "tone0" ? 1 : 0, 1, 0);
run("GenFilter").close();
// a change of kind: Sine on Source 1 moves it to a tone slot, and back
nR = sent.length;
elements["d-kind"].value = "sine";
fire(elements["d-kind"], "change");
mR = sent[sent.length - 1];
check("Sine chosen for Source 1: generator_rows convert of source0 to sine, nothing else sent (1 = yes)",
      sent.length === nR + 1 && mR.type === "generator_rows" && mR.action === "convert" && mR.slot === "source0" &&
      mR.kind === "sine" ? 1 : 0, 1, 0);
deliver(JSON.stringify({type: "generator_rows_reply", action: "convert", ok: true, from: "source0", slot: "tone2",
                        message: ""}));
check("the reply shuts the source dialog (1 = yes)", elements["src-dialog"].open ? 0 : 1, 1, 0);
deliver(JSON.stringify(rowsState(["tone0", "tone1", "tone2", "fra"])));
check("the row is Tone 3 now, in Source 1's place, and its settings open (1 = yes)",
      rowNames().join("|") === "Tone generator|Tone 2|Tone 3|FRA excitation" && elements["tone-dialog"].open &&
      elements["t-title"].textContent === "Tone 3" ? 1 : 0, 1, 0);
nR = sent.length;
elements["t-kind"].value = "white";
fire(elements["t-kind"], "change");
mR = sent[sent.length - 1];
check("White noise chosen for Tone 3: convert of tone2 to white (1 = yes)",
      sent.length === nR + 1 && mR.action === "convert" && mR.slot === "tone2" && mR.kind === "white" ? 1 : 0, 1, 0);
const why = "refused: no free source slot (sources 1 to 8); remove a row first";
deliver(JSON.stringify({type: "generator_rows_reply", action: "convert", ok: false, from: "tone2", slot: "tone2",
                        message: why}));
check("a refusal: the tone dialog stays, its Kind back on Sine (1 = yes)",
      elements["tone-dialog"].open && elements["t-kind"].value === "sine" ? 1 : 0, 1, 0);
const rsR = rowsState(["tone0", "tone1", "tone2", "fra"]);
rsR.tones = [2000, 3000, 4000].map((f, k) => ({on: false, freq_hz: f, dbfs: -20, channels: 0, applied_dbfs: null,
                                               phase_deg: 0, message: k === 1 ? why : ""}));
deliver(JSON.stringify(rsR));
check("the gateway's reason, the row's message, in the dialog's state line and under the diagram as an error (1 = yes)",
      elements["t-state"].textContent.includes(why) && (elements["diag-state"].children || []).some(k =>
          k.className === "status-error" && k.textContent.includes("Tone 3: " + why)) ? 1 : 0, 1, 0);
fire(settingsOf("Tone generator"), "click");
check("the tone generator's dialog has no Kind list (1 = yes)",
      elements["tone-dialog"].open && elements["t-kind"].hidden && elements["t-kind-lab"].hidden ? 1 : 0, 1, 0);
nR = sent.length;
fire(removeOf("Tone 3"), "click");
mR = sent[sent.length - 1];
check("Tone 3's remove button: generator_rows remove of tone2 (1 = yes)",
      sent.length === nR + 1 && mR.type === "generator_rows" && mR.action === "remove" && mR.slot === "tone2" ? 1 : 0, 1, 0);
fire(settingsOf("Tone 3"), "click");
deliver(JSON.stringify(rowsState(["tone0", "tone1", "fra"])));
check("the row gone from the state: gone from the diagram, and its open dialog shut (1 = yes)",
      rowNames().join("|") === "Tone generator|Tone 2|FRA excitation" && !elements["tone-dialog"].open ? 1 : 0, 1, 0);
// a slot that plays without a row of its own is shown by the gateway; every slot shown: Add disabled
const every = ["tone0", "tone1", "tone2", "tone3", ...Array.from({length: 8}, (_, k) => `source${k}`), "fra"];
deliver(JSON.stringify(rowsState(every)));
check("every tone and source slot shown: 13 rows, Add disabled, its reason's icon shown (1 = yes)",
      rowNames().length === 13 && elements["row-add"].disabled && !elements["row-add-full-i"].hidden ? 1 : 0, 1, 0);
const html = fs.readFileSync(path.join(WEB, "generator.html"), "utf8");
check("the dialogs have no filter lines (1 = no t-filter, d-filter in the page)",
      !/id="(t|d)-filter/.test(html) ? 1 : 0, 1, 0);

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);
"""
pairs = [
("""        sources});
}
""", """        sources, generator: {rows: ALL_ROWS, added: ALL_ROWS.slice(1, -1), filters: {}, filter_messages: {},
                             engine_slots: []}});
}
// Every row shown, in the order of the slot numbers the checks below use: the tone generator, sources 1 to 8, tones 2
// to 4, the FRA excitation (Section 25.5).
const ALL_ROWS = ["tone0", ...Array.from({length: 8}, (_, k) => `source${k}`), "tone1", "tone2", "tone3", "fra"];
"""),
("""const buttons = all.filter(e => e.tagName === "BUTTON");
""", """const isSettings = e => e.tagName === "BUTTON" && /^(Settings|FRA page)/.test(e.textContent);  // not remove, not a box
const buttons = all.filter(isSettings);
"""),
("""const btnsF = descendants(d).filter(e => e.tagName === "BUTTON");
""", """const btnsF = descendants(d).filter(isSettings);
"""),
("""const btnU = descendants(d).filter(e => e.tagName === "BUTTON");
""", """const btnU = descendants(d).filter(isSettings);
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
