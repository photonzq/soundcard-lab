r"""frontend/web/generator.js: the Generator page's rows and filter boxes (interfaces.md, Section 25.5). The diagram
shows the rows the gateway lists in state.generator.rows (the tone generator first, the FRA excitation last, between
them the rows added and every slot that plays or has a filter), each with a filter box between its block and the
buses that opens the filter editor; an Add button below the last row (disabled, with its reason behind an
information icon, when every tone and source slot has a row), a remove button in each added row's head, and a Kind
list in the tone dialog (and Sine in the source dialog's) that moves a row between a tone slot and a source slot.
The dialogs lose their filter lines. Keeps line endings. Usage: python genrows_generator_js.py <repository root>"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])
p = ROOT / "frontend/web/generator.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
# ---- the header comment
("""// The generator page (notes/framework/interfaces.md, Section 8): a block diagram of the engine's generator beside a
// preview of what the engine gives the output device, in time and in frequency.
//
// The diagram has the gateway's tone and the eight sources in a column, one bus per output channel to their right with
// a check box at each crossing (ticked: the block plays on that output), the sum of each channel held within the
// engine's level limit, and the output device. A block's On box starts and stops it; its Settings button opens its
// settings in a dialog.""",
 """// The generator page (notes/framework/interfaces.md, Section 8): a block diagram of the engine's generator beside a
// preview of what the engine gives the output device, in time and in frequency.
//
// The diagram has the rows the gateway lists (Section 25.5) in a column: the tone generator, the rows the user added
// and every slot that plays or has a filter, and the FRA excitation. Each row's filter box sits between its block and
// one bus per output channel to their right, with a check box at each crossing (ticked: the block plays on that
// output), then the sum of each channel held within the engine's level limit, and the output device. A block's On box
// starts and stops it; its Settings button opens its settings in a dialog; a filter box opens the filter editor
// (genfilter.js); Add puts a row below the others and an added row's remove button takes it away."""),
# ---- constants and state
("""const SOURCES = 8;
// Below the tone and the sources: tones 2 to 4 (the engine's tones 1 to 3, which the lock-in can reference and act
// on) and the frequency-response measurement's excitation, wired to the outputs like the others (Section 8.5).
const XTONES = 3, FRA_ROW = SOURCES + XTONES + 1, LAST_ROW = FRA_ROW;
// Geometry of the diagram in CSS pixels: rows of blocks at the left, a bus per output channel to their right running
// down through the sum block to the output device.
const G = {head: 26, row: 62, bw: 250, bh: 54, gap: 44, bus: 52, sumGap: 22, sumH: 62, outGap: 24, outH: 64, right: 12};
""", """const SOURCES = 8;
// The rows' slots by number i: 0 the tone generator (the engine's tone 0), 1 to 8 sources 1 to 8, 9 to 11 tones 2 to 4
// (the engine's tones 1 to 3, which the lock-in can reference and act on) and 12 the frequency-response measurement's
// excitation, wired to the outputs like the others (Section 8.5). Which of them are shown, and in which order, is the
// gateway's (state.generator.rows, Section 25.5), so that pages side by side agree.
const XTONES = 3, FRA_ROW = SOURCES + XTONES + 1;
// Geometry of the diagram in CSS pixels: rows of blocks at the left, each with its filter box to its right, a bus per
// output channel to their right running down through the sum block to the output device, and the Add button's row
// between the last row and the excitation's.
const G = {head: 26, row: 62, bw: 250, bh: 54, fgap: 20, fw: 190, gap: 44, bus: 52, addH: 40, sumGap: 22, sumH: 62,
           outGap: 24, outH: 64, right: 12};
"""),
("""let built = -1;  // output channels the diagram was built for
let rows = [];  // row 0: the tone, rows 1 to 8: sources 1 to 8
""", """let built = -1;  // output channels the diagram was built for
let builtRows = "";  // and the rows it shows
let rows = [];  // per slot number i, the elements of its row while it is shown
let shown = [];  // the slot numbers shown, in their order
let pendingOpen = null;  // the slot whose settings open once its row is shown (after Add or a change of kind)
"""),
# ---- geometry
("""const rowY = i => G.head + i * G.row;  // top of the block of row i
const midY = i => rowY(i) + G.bh / 2;
const busX = j => G.bw + G.gap + j * G.bus + 12;

function geometry(C) {
    const sumX = G.bw + G.gap - 16;
    const lastBus = C > 0 ? busX(C - 1) : sumX;
    const sumW = Math.max(lastBus + 16 - sumX, 220);
    const ySum = rowY(LAST_ROW) + G.bh + G.sumGap;
    const yOut = ySum + G.sumH + G.outGap;
    const W = sumX + sumW + G.right;
    return {sumX, sumSW: 0, sumW, ySum, yOut, W, H: yOut + G.outH + 4, lastBus};
}
""".replace("sumSW: 0, ", ""), """const FX = G.bw + G.fgap;  // the filter boxes' left edge
const rowY = i => geo.y.get(i);  // top of the block of slot i
const midY = i => rowY(i) + G.bh / 2;
const busX = j => FX + G.fw + G.gap + j * G.bus + 12;

// The rows' places from the list shown: one below the other, the Add button's row above the excitation's.
function geometry(C, list) {
    const y = new Map();
    let top = G.head;
    for (const i of list) {
        if (i === FRA_ROW) top += G.addH;
        y.set(i, top);
        top += G.row;
    }
    const sumX = FX + G.fw + G.gap - 16;
    const lastBus = C > 0 ? busX(C - 1) : sumX;
    const sumW = Math.max(lastBus + 16 - sumX, 220);
    const ySum = y.get(FRA_ROW) + G.bh + G.sumGap;
    const yOut = ySum + G.sumH + G.outGap;
    const W = sumX + sumW + G.right;
    return {y, addY: y.get(FRA_ROW) - G.addH, sumX, sumW, ySum, yOut, W, H: yOut + G.outH + 4, lastBus};
}
"""),
# ---- the slots' names
("""const sharedName = i => i === 0 ? "tone 1" : i <= SOURCES ? `source ${i}` : isXtone(i) ? `tone ${xk(i) + 1}` : null;
""", """const sharedName = i => i === 0 ? "tone 1" : i <= SOURCES ? `source ${i}` : isXtone(i) ? `tone ${xk(i) + 1}` : null;
// The gateway's names of the slots (Section 25.1): tone0 to tone3, source0 to source7, fra.
const slotOf = i => i === 0 ? "tone0" : i <= SOURCES ? `source${i - 1}` : i === FRA_ROW ? "fra" : `tone${xk(i)}`;
function indexOf(slot) {
    const m = /^(tone|source)(\\d)$/.exec(slot || "");
    if (slot === "fra") return FRA_ROW;
    if (!m) return null;
    const k = Number(m[2]);
    return m[1] === "source" ? (k < SOURCES ? k + 1 : null) : k === 0 ? 0 : k <= XTONES ? SOURCES + k : null;
}

// The rows to show, from the gateway; a gateway without them in its state shows the tone generator, whatever plays and
// the excitation.
function shownRows(m) {
    const g = m && m.generator;
    if (g && Array.isArray(g.rows)) {
        const list = g.rows.map(indexOf).filter(i => i !== null);
        return [0, ...list.filter(i => i !== 0 && i !== FRA_ROW), FRA_ROW];
    }
    const out = [0];
    for (let i = 1; i < FRA_ROW; i++) if (plays(i)) out.push(i);
    return out.concat([FRA_ROW]);
}
"""),
# ---- building the diagram
("""function buildDiagram(C) {
    built = C;
    geo = geometry(C);
    const d = $("diagram");
    d.textContent = "";
    d.style.width = geo.W + "px";
    d.style.height = geo.H + "px";
    svg = svgEl("svg", {width: geo.W, height: geo.H, "aria-hidden": "true"}, d);
    rows = [];
    for (let i = 0; i <= LAST_ROW; i++) {
        const b = el("div", "block", d);
        place(b, 0, rowY(i), G.bw, G.bh);
        const head = el("div", "block-head", b);
        const lab = el("label", "block-name", head);
        const on = el("input", null, lab);
        on.type = "checkbox";
        on.title = i === FRA_ROW ? "Plays while a frequency-response measurement runs (FRA page)" :
            `${rowName(i)}: on or off`;
        on.disabled = i === FRA_ROW;
        lab.append(" " + rowName(i));
        const edit = el("button", null, head);
        edit.textContent = i === FRA_ROW ? "FRA page…" : "Settings…";
        edit.setAttribute("aria-label", rowName(i) + " settings");
        const text = el("div", "small block-text", b);
        on.addEventListener("change", () => toggleRow(i, on));
        edit.addEventListener("click", () => openDialog(i));
        const junctions = [];
""", """function buildDiagram(C, list) {
    built = C;
    shown = list;
    builtRows = list.join(",");
    geo = geometry(C, list);
    const d = $("diagram");
    d.textContent = "";
    d.style.width = geo.W + "px";
    d.style.height = geo.H + "px";
    svg = svgEl("svg", {width: geo.W, height: geo.H, "aria-hidden": "true"}, d);
    rows = [];
    for (const i of list) {
        const b = el("div", "block", d);
        place(b, 0, rowY(i), G.bw, G.bh);
        const head = el("div", "block-head", b);
        const lab = el("label", "block-name", head);
        const on = el("input", null, lab);
        on.type = "checkbox";
        on.title = i === FRA_ROW ? "Plays while a frequency-response measurement runs (FRA page)" :
            `${rowName(i)}: on or off`;
        on.disabled = i === FRA_ROW;
        lab.append(" " + rowName(i));
        const btns = el("span", "block-buttons", head);
        const edit = el("button", null, btns);
        edit.textContent = i === FRA_ROW ? "FRA page…" : "Settings…";
        edit.setAttribute("aria-label", rowName(i) + " settings");
        if (i !== 0 && i !== FRA_ROW) {  // the tone generator and the excitation stay
            const rm = el("button", "row-remove", btns);
            rm.textContent = "×";
            rm.setAttribute("aria-label", `Remove ${rowName(i)}`);
            rm.addEventListener("click", () => removeRow(i));
        }
        const text = el("div", "small block-text", b);
        on.addEventListener("change", () => toggleRow(i, on));
        edit.addEventListener("click", () => openDialog(i));
        // the slot's filter (Section 25.5), on the row's wire; a click opens the filter editor beside it
        const box = el("button", "block filter-box", d);
        box.type = "button";
        place(box, FX, rowY(i), G.fw, G.bh);
        box.setAttribute("aria-label", `${rowName(i)}: filter`);
        const fl = [el("div", "small filter-text", box), el("div", "small filter-text", box)];
        box.addEventListener("click", () => GenFilter.open(slotOf(i), rowName(i), box));
        const junctions = [];
"""),
("""        rows.push({block: b, on, lab, text, junctions});
    }
    for (let j = 0; j < C; j++) {
        const s = el("span", "small bus-label", d);
        s.textContent = `Out ${j + 1}`;
        s.style.left = busX(j) + "px";
        s.style.top = "2px";
    }
""", """        rows[i] = {block: b, on, lab, text, junctions, box, fl};
    }
    for (let j = 0; j < C; j++) {
        const s = el("span", "small bus-label", d);
        s.textContent = `Out ${j + 1}`;
        s.style.left = busX(j) + "px";
        s.style.top = "2px";
    }
    // the Add button and the icon that gives the reason when it is disabled, kept in the page's markup so that
    // header.js gives the icon its behaviour, placed in the row above the excitation's
    const add = $("row-add-box");
    d.append(add);
    add.style.left = "0px";
    add.style.top = geo.addY + "px";
"""),
# ---- wires
("""    const busTop = Array(C).fill(null);  // the topmost playing row on each bus
    for (let i = 0; i <= LAST_ROW; i++) {
        const y = midY(i) + 0.5;
        if (C > 0) line(G.bw, y, geo.lastBus, y, false);
        if (!plays(i) || C === 0) continue;
""", """    const busTop = Array(C).fill(null);  // the topmost playing row on each bus
    for (const i of shown) {  // each row's wire runs through its filter box to the last bus
        const y = midY(i) + 0.5;
        line(G.bw, y, C > 0 ? geo.lastBus : FX, y, false);
        if (!plays(i) || C === 0) continue;
"""),
# ---- removing and adding rows, changing their kind
("""function toggleRow(i, cb) {""", """// The rows (Section 25.5): Add takes a free tone slot, else a free source slot, and its settings open once the
// gateway shows it; a row's remove button stops it, switches its filter off and hides it; a change of kind between
// Sine and the other kinds moves the row to a free slot of the other sort, and its settings open there.
function addRow() {
    note = "";
    send({type: "generator_rows", action: "add"});
}

function removeRow(i) {
    note = "";
    send({type: "generator_rows", action: "remove", slot: slotOf(i)});
}

function convertRow(i, kind) {
    send({type: "generator_rows", action: "convert", slot: slotOf(i), kind});
}

function rowsReply(m) {
    if (m.ok && (m.action === "add" || (m.action === "convert" && m.slot !== m.from))) {
        if (m.action === "convert") for (const id of ["src-dialog", "tone-dialog"]) if ($(id).open) $(id).close();
        pendingOpen = indexOf(m.slot);
    } else if (!m.ok) {
        note = m.message ? m.message[0].toUpperCase() + m.message.slice(1) + "." : "";
        if (m.action === "convert") {  // the row stays what it was: its Kind list says so again
            const i = indexOf(m.from);
            if (i !== null && i > 0 && i <= SOURCES && state) {
                $("d-kind").value = state.sources[i - 1].kind;
                delete $("d-kind").dataset.edited;
                kindFields();
            }
            $("t-kind").value = "sine";
            for (const id of ["d-msg", "t-msg"]) {
                $(id).textContent = note;
                $(id).className = "small status-error";
            }
        }
    }
    if (state) {
        showDiagram(state);
        openPending();
    }
}

// The settings of a row just added or moved, once the gateway shows the row.
function openPending() {
    if (pendingOpen !== null && rows[pendingOpen]) {
        const i = pendingOpen;
        pendingOpen = null;
        openDialog(i);
    }
}

// A row's filter box: the filter's short summary and its sections, taps and delay, or "No filter" (genfilter.js).
function showFilterBox(i) {
    const r = rows[i], b = GenFilter.box(slotOf(i));
    r.fl.forEach((e, k) => {
        setText(e, b.lines[k].text);
        e.className = "small filter-text" + (b.lines[k].cls ? " " + b.lines[k].cls : "");
    });
    r.box.title = b.title;
}

// Dialogs of rows that are no longer shown (removed or moved, here or on another page) shut.
function closeGoneDialogs() {
    if ($("src-dialog").open && editing !== null && !rows[editing + 1]) $("src-dialog").close();
    if ($("tone-dialog").open && !rows[toneIndex === 0 ? 0 : SOURCES + toneIndex]) $("tone-dialog").close();
}

function toggleRow(i, cb) {"""),
# ---- showing the diagram
("""function showDiagram(m) {
    const C = m.output ? m.output.channels : 0;
    if (C !== built) buildDiagram(C);
""", """function showDiagram(m) {
    const C = m.output ? m.output.channels : 0, list = shownRows(m);
    if (C !== built || list.join(",") !== builtRows) {
        buildDiagram(C, list);
        closeGoneDialogs();
    }
"""),
("""    for (let i = 0; i <= LAST_ROW; i++) {
        const r = rows[i], rc = record(i), on = plays(i);
""", """    for (const i of shown) {
        const r = rows[i], rc = record(i), on = plays(i);
        showFilterBox(i);
"""),
("""    drawWires();
    const playing = [];
    for (let i = 0; i <= LAST_ROW; i++) if (plays(i)) playing.push(rowName(i));
    // the engine's replies that say something: a refusal in the error colour, a warning in the caution colour; plain
    // confirmations ("tone set", "source off", ...) are left out (usability review 2.6)
    const replies = [["Tone generator", m.tone.message], ...m.sources.map((s, k) => [`Source ${k + 1}`, s.message]),
                     ...(m.tones || []).map((t, k) => [`Tone ${k + 2}`, t.message])]
        .map(([who, text]) => [who, text, replyKind(text)]).filter(([, , kind]) => kind);
""", """    drawWires();
    // Add: a free tone or source slot is left, or the reason it is not behind the icon beside the button
    const full = shown.filter(i => i !== 0 && i !== FRA_ROW).length >= SOURCES + XTONES;
    $("row-add").disabled = full;
    $("row-add-full-i").hidden = !full;
    const playing = shown.filter(plays).map(rowName);
    // the engine's replies about the rows shown that say something: a refusal in the error colour, a warning in the
    // caution colour; plain confirmations ("tone set", "source off", ...) are left out (usability review 2.6)
    const replies = shown.filter(i => i !== FRA_ROW).map(i => [rowName(i), record(i).message])
        .map(([who, text]) => [who, text, replyKind(text)]).filter(([, , kind]) => kind);
"""),
# ---- the tone dialog's Kind list
("""        toneIndex = i === 0 ? 0 : xk(i);
        $("t-title").textContent = rowName(i);
        // only tone 1 locks to an FFT bin of the main page's spectrum
        for (const id of ["t-lock-bin", "t-lock-lab"]) $(id).hidden = toneIndex !== 0;
""", """        toneIndex = i === 0 ? 0 : xk(i);
        $("t-title").textContent = rowName(i);
        // only tone 1 locks to an FFT bin of the main page's spectrum; tones 2 to 4 can become another kind of signal
        for (const id of ["t-lock-bin", "t-lock-lab"]) $(id).hidden = toneIndex !== 0;
        for (const id of ["t-kind", "t-kind-lab"]) $(id).hidden = toneIndex === 0;
        $("t-kind").value = "sine";
"""),
# ---- the dialogs lose their filter lines
("""        $("d-bursts-sum").textContent = s.burst_period > 0 ? `Bursts: ${s.burst_on} s on every ${s.burst_period} s` :
            "Bursts: off";
        GenFilter.line($("d-filter"), `source${editing}`);
    }
    GenFilter.line($("t-filter"), `tone${toneIndex}`);
""", """        $("d-bursts-sum").textContent = s.burst_period > 0 ? `Bursts: ${s.burst_on} s on every ${s.burst_period} s` :
            "Bursts: off";
    }
"""),
# ---- state: the filters before the diagram, which shows them; the settings of a new row
("""    showDiagram(m);
    GenFilter.update(m);  // the generator filters applied (interfaces.md, Section 25.5)
""", """    GenFilter.update(m);  // the generator filters applied (Section 25.5), which the diagram's filter boxes show
    showDiagram(m);
"""),
("""    showUnitsInfo();
    showDialogs();
    requestDraw();
}
""", """    showUnitsInfo();
    showDialogs();
    openPending();
    requestDraw();
}
"""),
("""            else if (m.type === "genfilter_view") GenFilter.view(m);
""", """            else if (m.type === "genfilter_view") GenFilter.view(m);
            else if (m.type === "generator_rows_reply") rowsReply(m);
"""),
# ---- controls
("""$("d-kind").addEventListener("change", () => { kindFields(); send(dialogMessage()); });
""", """// Sine moves a source's row to a free tone slot (Section 25.5); another kind stays in the source slot.
$("d-kind").addEventListener("change", () => {
    if ($("d-kind").value === "sine") {
        if (editing !== null) convertRow(editing + 1, "sine");
        return;
    }
    kindFields();
    send(dialogMessage());
});
$("t-kind").addEventListener("change", () => {
    if ($("t-kind").value !== "sine" && toneIndex > 0) convertRow(SOURCES + toneIndex, $("t-kind").value);
});
$("row-add").addEventListener("click", addRow);
"""),
("""// The filter on the tone's or the source's generator slot (Section 25.5): its editor, a dialog of its own (genfilter.js).
GenFilter.init({send});
$("t-filter-edit").addEventListener("click", () =>
    GenFilter.open(`tone${toneIndex}`, rowName(toneIndex === 0 ? 0 : SOURCES + toneIndex), $("tone-dialog")));
$("d-filter-edit").addEventListener("click", () => {
    if (editing !== null) GenFilter.open(`source${editing}`, rowName(editing + 1), $("src-dialog"));
});
""", """// The filter editor (genfilter.js) sends through this page's connection; the filter boxes open it.
GenFilter.init({send});
"""),
("""buildDiagram(0);
connect();
""", """buildDiagram(0, [0, FRA_ROW]);
connect();
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:80]
    t = t.replace(old, new)
assert "LAST_ROW" not in t, "LAST_ROW still used"
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
