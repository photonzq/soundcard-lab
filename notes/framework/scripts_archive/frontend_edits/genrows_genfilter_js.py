r"""frontend/web/genfilter.js: the filter box of a Generator page row instead of a line in a dialog (interfaces.md,
Section 25.5). box(slot) gives the box's two lines: "No filter" (dimmed); or a short summary of the active blocks and
their sections, taps and delay, with "(not loaded)" as a warning; a note when every block is bypassed; and a warning
for a filter the engine reports that the gateway does not know. The editor is the Generator page's only. Keeps line
endings. Usage: python genrows_genfilter_js.py <repository root>"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])
p = ROOT / "frontend/web/genfilter.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
("""// The filter on a generator source and its editor (notes/framework/interfaces.md, Section 25.5; framework_plan.md,
// Section 31): one dialog, not modal, shared by the Generator page (its tones and sources) and the FRA page (its
// excitation, slot "fra"). A page loads this script after plot.js and before its own script, gives it a send function
// (init), every state message (update) and every genfilter_view message (view), and opens the editor for a slot
// (open).""", """// The filter on a generator source and its editor (notes/framework/interfaces.md, Section 25.5; framework_plan.md,
// Section 31): one dialog, not modal, opened from the filter boxes of the Generator page's rows (its tones, sources and
// the FRA excitation, slot "fra"), and the text of those boxes (box). The page loads this script after plot.js and
// before its own script, gives it a send function (init), every state message (update) and every genfilter_view
// message (view), and opens the editor for a slot (open)."""),
("""    // The applied filter of a slot in one line, for the pages' dialogs: its summary, or "none", and a warning when the
    // engine does not have it.
    function summary(s) {
        const a = applied(s);
        if (!a) return {text: "none", warn: false};
        if (!a.loaded) return {text: `${a.summary} (not loaded)`, warn: true};
        return {text: a.summary, warn: false};
    }

    function line(el, s) {
        const t = summary(s);
        setText(el, t.text);
        el.className = "value" + (t.warn ? " status-warning" : "");
    }
""", """    // The applied filter of a slot in one line, for the editor: its summary, or "none", and a warning when the engine
    // does not have it.
    function summary(s) {
        const a = applied(s);
        if (!a) return {text: "none", warn: false};
        if (!a.loaded) return {text: `${a.summary} (not loaded)`, warn: true};
        return {text: a.summary, warn: false};
    }

    // The active blocks in a few words each, for a row's filter box: "High-pass 20 Hz, peaking 1 kHz +6 dB".
    const hzText = f => !isFinite(f) ? "?" : f >= 1000 ? `${+(f / 1000).toPrecision(3)} kHz` : `${+f.toPrecision(3)} Hz`;
    const dbText = g => !isFinite(g) ? "?" : `${g > 0 ? "+" : g < 0 ? "−" : ""}${+Math.abs(g).toPrecision(3)} dB`;
    const SHORT = {
        highpass: b => `high-pass ${hzText(b.corner_hz)}`,
        lowpass: b => `low-pass ${hzText(b.corner_hz)}`,
        peaking: b => `peaking ${hzText(b.freq_hz)} ${dbText(b.gain_db)}`,
        notch: b => `notch ${hzText(b.freq_hz)}`,
        lowshelf: b => `low shelf ${hzText(b.freq_hz)} ${dbText(b.gain_db)}`,
        highshelf: b => `high shelf ${hzText(b.freq_hz)} ${dbText(b.gain_db)}`,
        graphic: b => `${Number(b.bands_per_octave) === 3 ? "third-octave" : "octave"} equaliser`,
        response: b => `FIR from ${(b.points || []).length} point${(b.points || []).length === 1 ? "" : "s"}`,
    };
    function short(list) {
        const text = (list || []).filter(b => !b.bypass && SHORT[b.kind]).map(b => SHORT[b.kind](b)).join(", ");
        return text ? text[0].toUpperCase() + text.slice(1) : "";
    }

    // A row's filter box: two lines, each {text, cls} with cls "none" (dimmed), "status-warning" or "", and the full
    // summary as the box's title. The second line gives the sections, the taps and the FIR's delay.
    function box(s) {
        const a = applied(s), eng = state && state.generator && state.generator.engine_slots;
        if (!a && Array.isArray(eng) && eng.includes(s))
            return {lines: [{text: "Filter of an earlier session", cls: "status-warning"},
                            {text: "Off or Apply replaces it", cls: ""}], title: ""};
        if (!a) return {lines: [{text: "No filter", cls: "none"}, {text: "", cls: ""}], title: ""};
        const n = a.blocks.length;
        if (!a.blocks.some(b => !b.bypass))
            return {lines: [{text: "All blocks bypassed", cls: "none"}, {text: `${n} block${n === 1 ? "" : "s"}`, cls: ""}],
                    title: a.summary};
        const parts = [];
        if (a.sections) parts.push(`${a.sections} section${a.sections === 1 ? "" : "s"}`);
        if (a.taps) parts.push(`${a.taps} taps`, `${+Number(a.delay_ms).toPrecision(3)} ms`);
        let second = parts.join(", "), cls = "";
        if (!a.loaded) {
            second = (second ? second + " " : "") + "(not loaded)";
            cls = "status-warning";
        }
        return {lines: [{text: short(a.blocks), cls: ""}, {text: second, cls}], title: a.summary};
    }
"""),
("""        update, view, open, close, line, summary,
""", """        update, view, open, close, summary, box, short,
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
