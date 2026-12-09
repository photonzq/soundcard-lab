r"""frontend/checks/genfilter_page_check.js: the filter boxes instead of the dialogs' filter lines (interfaces.md,
Section 25.5): box(slot) gives "No filter" dimmed, the short summary with sections, taps and delay, "(not loaded)" as a
warning, every block bypassed, and a filter of an earlier session; the pages: genfilter.js on the Generator page only,
the dialogs and the FRA page without filter lines, generator.js opening the editor from the boxes. Keeps line endings.
Usage: python genrows_genfilter_page_check.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/checks/genfilter_page_check.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
("""// summary line and the applied filter from the state's generator.filters; Revert; and the FRA slot held while a
// measurement runs. It also checks the pages' markup: the filter lines on the Generator page's dialogs and the FRA
// page, and genfilter.js loaded before the page's own script and header.js. No browser, gateway or engine is used.
""", """// text of the rows' filter boxes and the applied filter from the state's generator.filters; Revert; and the FRA slot
// held while a measurement runs. It also checks the pages' markup: genfilter.js loaded on the Generator page before its
// own script and header.js, no filter lines in its dialogs nor on the FRA page, which no longer loads the editor. No
// browser, gateway or engine is used.
"""),
("""const lineEl = makeElement("span");
GF.line(lineEl, "tone1");
yes("a page's filter line shows the summary", lineEl.textContent === "high-pass 20 Hz (Butterworth, order 6); …" &&
    lineEl.className === "value");
GF.line(lineEl, "source5");
yes("and 'none' for a slot without a filter", lineEl.textContent === "none");
state.generator.filters.tone1.loaded = false;
GF.update(state);
GF.line(lineEl, "tone1");
yes("a filter the engine does not have: '(not loaded)' as a warning", lineEl.textContent.endsWith("(not loaded)") &&
    lineEl.className === "value status-warning");
state.generator.filters.tone1.loaded = true;
""", """// the row's filter box (Section 25.5): the applied blocks in short, then the sections, taps and delay
let bx = GF.box("tone1");
yes(`the filter box: the active blocks in short ('${bx.lines[0].text}')`, bx.lines[0].text ===
    "High-pass 20 Hz, peaking 1 kHz −4 dB, low-pass 10 kHz, low shelf 100 Hz +6 dB, high shelf 10 kHz −6 dB, " +
    "third-octave equaliser, FIR from 3 points" && bx.lines[0].cls === "" && bx.title === state.generator.filters.tone1.summary);
yes(`  then sections, taps and delay ('${bx.lines[1].text}')`, bx.lines[1].text === "9 sections, 1023 taps, 10.7 ms" &&
    bx.lines[1].cls === "");
bx = GF.box("source5");
yes("a slot without a filter: 'No filter', dimmed (class none), no second line",
    bx.lines[0].text === "No filter" && bx.lines[0].cls === "none" && bx.lines[1].text === "");
state.generator.filters.tone1.loaded = false;
GF.update(state);
bx = GF.box("tone1");
yes("a filter the engine does not have: '(not loaded)' as a warning", bx.lines[1].text.endsWith("(not loaded)") &&
    bx.lines[1].cls === "status-warning");
state.generator.filters.tone1.loaded = true;
state.generator.filters.source7 = {blocks: [{kind: "notch", bypass: true, freq_hz: 50, q: 5},
                                            {kind: "peaking", bypass: true, freq_hz: 1000, q: 1, gain_db: 3}],
                                   summary: "all blocks bypassed", sections: 0, parallel: 0, taps: 0, delay_ms: 0,
                                   streaming_ok: true, message: "", loaded: true};
state.generator.engine_slots = ["tone3"];
GF.update(state);
bx = GF.box("source7");
yes("every block bypassed: said dimmed, with the number of blocks", bx.lines[0].text === "All blocks bypassed" &&
    bx.lines[0].cls === "none" && bx.lines[1].text === "2 blocks");
bx = GF.box("tone3");
yes("a filter the engine has but the gateway does not know: a warning", bx.lines[0].text === "Filter of an earlier session" &&
    bx.lines[0].cls === "status-warning");
delete state.generator.filters.source7;
state.generator.engine_slots = [];
"""),
("""yes("generator.html loads plot.js, genfilter.js, generator.js, header.js in that order",
    order(gen, ["plot.js", "genfilter.js", "generator.js", "header.js"]));
yes("fra.html loads plot.js, genfilter.js, fra.js, header.js in that order",
    order(fra, ["plot.js", "genfilter.js", "fra.js", "header.js"]));
for (const [html, ids] of [[gen, ["t-filter", "t-filter-edit", "d-filter", "d-filter-edit"]],
                           [fra, ["fra-gf-sum", "fra-gf-edit"]]])
    for (const id of ids) yes(`${id} is in the page`, html.includes(`id="${id}"`));
const genJs = fs.readFileSync(path.join(WEB, "generator.js"), "utf8");
const fraJs = fs.readFileSync(path.join(WEB, "fra.js"), "utf8");
yes("generator.js opens the editor for tone${toneIndex} and source${editing}",
    genJs.includes("GenFilter.open(`tone${toneIndex}`") && genJs.includes("GenFilter.open(`source${editing}`"));
yes("generator.js and fra.js pass state and genfilter_view messages on",
    [genJs, fraJs].every(s => s.includes("GenFilter.update(m)") && s.includes('m.type === "genfilter_view") GenFilter.view(m)')));
yes("fra.js opens the editor for slot fra and shows its line", fraJs.includes('GenFilter.open("fra"') &&
    fraJs.includes('GenFilter.line(el("gf-sum"), "fra")'));
""", """yes("generator.html loads plot.js, genfilter.js, generator.js, header.js in that order",
    order(gen, ["plot.js", "genfilter.js", "generator.js", "header.js"]));
yes("the Generator page's dialogs have no filter lines", !/id="(t|d)-filter/.test(gen));
yes("the FRA page has no filter line and does not load the editor", !/fra-gf-|genfilter/.test(fra));
const genJs = fs.readFileSync(path.join(WEB, "generator.js"), "utf8");
const fraJs = fs.readFileSync(path.join(WEB, "fra.js"), "utf8");
yes("generator.js opens the editor from a row's filter box, beside it",
    genJs.includes("GenFilter.open(slotOf(i), rowName(i), box)"));
yes("generator.js passes state and genfilter_view messages on", genJs.includes("GenFilter.update(m)") &&
    genJs.includes('m.type === "genfilter_view") GenFilter.view(m)'));
yes("fra.js does not use the editor", !/GenFilter/.test(fraJs));
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
