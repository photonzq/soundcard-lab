// The filter on a generator source and its editor (notes/framework/interfaces.md, Section 25.5; framework_plan.md,
// Section 31): one dialog, not modal, opened from the filter boxes of the Generator page's rows (its tones, sources and
// the FRA stimulus, slot "fra"), and the text of those boxes (box) and the small magnitude curve of each applied
// filter that they draw (thumb), which comes as a preview of the applied blocks. The page loads this script after plot.js and
// before its own script, gives it a send function (init), every state message (update) and every genfilter_view
// message (view), and opens the editor for a slot (open). The editor holds the slot's blocks being edited, in the
// block list of filterblocks.js: a block of any kind is added, its fields set, bypassed, moved up or down and removed.
// Every change asks the gateway for a preview, at most ten times a second, and the response it answers, the
// magnitude, phase and group delay of the blocks being edited, is drawn with plot.js, and its poles and zeros with
// polezero.js (framework_plan.md, Section 32.6). The page loads filterblocks.js and polezero.js before this script. Apply
// loads the blocks into the engine, Revert takes back the applied ones, Off removes the slot's filter, and Close or
// Escape shuts the dialog. The blocks being edited are kept per slot while the page stays open. The dialog is built
// here when the script loads, before header.js gives its information icons their behaviour (Section 9.3).
"use strict";

const GenFilter = (() => {
    const {KINDS, KIND_NAMES} = FilterBlocks;
    const RUNNING = ["aligning", "measuring", "analyzing"];
    // The dialog's note, as parts under heads (framework_plan.md, Section 78.6); the tone's formula keeps no-break
    // spaces, and word joiners after its bars (a line may break after a bar), so that it stays on one line.
    const ABOUT = [
        ["text", "A filter you set in software on this generator slot; the engine filters what plays in the slot. The " +
                 "plots show the blocks being edited."],
        ["head", "How it is built"],
        ["item", "The gateway designs it from the blocks, in their order, at the output's sample rate fs: " +
                 "second-order sections in cascade (those of a step-invariant Bessel in a parallel group) and one " +
                 "FIR, whose response H(f) the plots show."],
        ["head", "Filtered exactly, from the steady state"],
        ["text", "These sources start in the filter's steady state:"],
        ["item", "A tone of peak A and frequency f plays A|\u2060H(f)|\u2060\u00a0sin(θ\u00a0+\u00a0arg\u00a0H(f)); its phase θ, " +
                 "the reference of the lock-in and of the preview's trigger, is unchanged."],
        ["item", "DC plays its value times H(0)."],
        ["item", "A square, triangle, sawtooth, or an arbitrary waveform in Cycle, has each harmonic at k·f multiplied " +
                 "by H(k·f)."],
        ["item", "Periodic noise, a multitone, a maximum-length sequence and a table at its native rate are filtered " +
                 "over their period."],
        ["head", "Filtered as a stream, from rest"],
        ["item", "White and pink noise, sweeps, the inputs' pass-through, control outputs and a file played on one row " +
                 "go through a streaming filter that starts from rest; these take at most 1023\u00a0taps."],
        ["item", "After the source ends, the filter's free response plays on and then fades over the engine's ramp."],
        ["item", "Rows of one file that play together are not filtered."],
        ["head", "Measurements and levels"],
        ["item", "Measurement runs in the slot, the FRA stimulus's among them, play through it, and nothing divides it " +
                 "out."],
        ["item", "A level set for a source is its level before the filter."],
        ["head", "The buttons"],
        ["item", "Apply loads the blocks into the engine, Revert takes back the applied ones, Off removes the filter."],
        ["item", "A bypassed block is kept but left out."],
    ];
    const KINDS_ABOUT = [
        ["head", "High-pass and Low-pass"],
        ["item", "The Filters page's families in Type, Butterworth and Bessel (bilinear), and for Low-pass also Bessel " +
                 "(step-invariant) and Gaussian FIR, of Order 1 to 8 (not for the Gaussian FIR), 3 dB down at the " +
                 "Corner, -3 dB (Hz)."],
        ["item", "A filter holds one step-invariant Bessel."],
        ["head", "Peaking, Notch, Low shelf and High shelf"],
        ["item", "Second-order sections of the Audio EQ Cookbook at the Frequency (Hz), with Q (0.1 to 100) as there " +
                 "and the Gain (dB); the shelves' frequency is where they reach half their gain in dB."],
        ["head", "Graphic equaliser"],
        ["item", "A peaking section per band at the base-10 centres of IEC 61260-1: 10 octave bands from 31.5 Hz or 31 " +
                 "third-octave bands from 20 Hz (Bands: Octave or Third-octave)."],
        ["item", "Q = √r/(r − 1) for the ratio r between neighbouring centres (10^0.3 or 10^0.1), so that neighbours " +
                 "cross where each is at half its gain in dB."],
        ["item", "Gains are within ±18 dB; a band at 0 dB adds nothing, and a band at or above 0.45 fs is left out, fs " +
                 "being the output's sample rate."],
        ["head", "FIR from a response"],
        ["item", "A linear-phase FIR (as SciPy's firwin2, Hann window) through the Points (Hz dB, …), each a frequency " +
                 "in Hz and a level in dB, separated by commas, the level linear in dB against log frequency and held " +
                 "beyond the first and last point."],
        ["item", "An odd number of Taps L from 15 to 4095 delays everything by (L − 1)/(2 fs), and features narrower " +
                 "than about 2 fs/L are lost."],
        ["head", "Coefficients (imported)"],
        ["item", "Second-order sections, zeros and poles with a gain, or FIR taps of any length and shape, designed with " +
                 "another tool at the output's sample rate, pasted or loaded from a .csv or .txt file."],
        ["head", "Limits"],
        ["item", "A filter holds at most 48 sections and 4095 taps; white and pink noise, sweeps, the inputs' " +
                 "pass-through, control outputs and file playback take at most 1023 taps."],
    ];
    const PHASE_ABOUT = "The FIR part (the Gaussian low-pass, FIR from a response and imported taps, convolved " +
        "into one FIR of L taps, as the design line gives them) is linear-phase when its taps are symmetric or " +
        "antisymmetric; its constant delay, (L − 1)/(2 fs) with fs the output's sample rate, is then taken out of " +
        "the phase, which would otherwise turn by 360° every 1/delay hertz; the group delay includes it. An FIR " +
        "that is neither symmetric nor antisymmetric has no constant delay, and its phase keeps its own delay.";
    const PZ_ABOUT = "The poles (crosses) and zeros (circles) of the blocks being edited, exact from their sections. " +
        "In the s-plane maps each root z of the digital filter is shown at s/2π = fs ln z/2π in hertz, fs being the " +
        "output's sample rate: across, the rate at which its mode decays, up, the frequency at which it rings, so " +
        "that a 20 Hz high-pass's poles lie on a circle of 20 Hz. s-plane, log radius runs the radius " +
        "logarithmically from 0.1 Hz at the centre to fs/2 at the edge, keeping each root's angle, which sets its " +
        "Q; s-plane to 100 Hz, to 1 kHz and to 10 kHz run it linearly to that frequency. z-plane shows the roots " +
        "as the digital filter has them, with the unit circle; there the roots of the audio band crowd at z = 1. " +
        "Below the map, each block's roots appear as a natural frequency f = |s|/2π and a Q = |s|/(2|Re s|), a " +
        "real root marked (real) at its corner |Re s|/2π; a pole pair rings at f and decays in about Q/(π f) " +
        "seconds per factor e. An FIR's zeros are left out, and the step-invariant Bessel's zeros are not computed.";

    let sendFn = () => {}, state = null, slot = null, view_ = null, timer = 0, lastSent = 0, plots = null;
    let previews = 0, pzMode = "log", pzDrawn = null;
    const edits = {}, base = {};  // per slot: the blocks being edited, and the applied blocks they were taken from
    // The rows' filter boxes draw each applied filter's magnitude, small (interfaces.md, Section 25.5): per slot the
    // curve of the applied blocks, asked for as a preview of those blocks. The gateway keeps one waiting preview per
    // page, so the boxes ask for one slot at a time and only while the editor is shut, whose own previews would
    // replace theirs; a reply is kept only when its summary is the applied filter's.
    const thumbs = {};  // per slot: {key, f, mag} of the applied blocks, or {key, failed} after an answer that missed
    let thumbBusy = null, thumbTimer = 0, onThumb = () => {};

    const copy = x => JSON.parse(JSON.stringify(x));
    // Blocks compared by their fields, whatever their order and whether a number came back from the gateway as 20.0.
    const canon = list => JSON.stringify((list || []).map(b => Object.keys(b).sort().map(k => [k, b[k]])));

    function node(tag, props, parent) {
        const e = document.createElement(tag);
        for (const [k, v] of Object.entries(props || {})) e[k] = v;
        if (parent) parent.append(e);
        return e;
    }

    // An information icon and its bubble (Section 9.3), given their behaviour by header.js.
    // The text is a string, or a list of parts [kind, text], kind "head", "text" or "item", built as the spans the
    // other long notes use (style.css: info-head, info-text, info-item; framework_plan.md, Section 78.6).
    function infoIcon(id, text, parent) {
        const b = node("button", {type: "button", className: "info", id: id + "-i", textContent: "\uE946"}, parent);
        b.dataset.info = id;
        b.setAttribute("aria-label", "Information");
        const p = node("span", {className: "info-pop", id}, parent);
        if (Array.isArray(text)) {
            for (const [kind, t] of text)
                node("span", {className: "info-" + kind, textContent: kind === "item" ? "\u2022 " + t : t}, p);
        } else p.textContent = text;
        p.setAttribute("popover", "manual");
        return b;
    }

    // ---- the dialog ------------------------------------------------------------------------------------------------
    const dlg = node("dialog", {id: "gf-dialog", className: "floating gf-dialog"});
    dlg.setAttribute("aria-labelledby", "gf-title");
    const head = node("h2", {}, dlg);
    const titleEl = node("span", {id: "gf-title", textContent: "Filter"}, head);
    infoIcon("gf-about", ABOUT, head);
    // The dialog's status lines (the applied filter, the design, the problems, the roots' list, the note and the
    // gateway's reply) keep no room (the user's choice, reversing ui_audit.md, GEN-18): each takes none while empty and
    // grows with its full text (.gf-line, generator.css), its text also in its title (lineText below).
    const appliedEl = node("p", {id: "gf-applied", className: "small value gf-line"}, dlg);
    // The plots first, then the block list, which takes the height its blocks need (the user's choice): the dialog as a
    // whole scrolls when it is taller than the window.
    const plotsEl = node("div", {className: "gf-plots"}, dlg);
    const canvases = {};
    for (const [key, label, about] of [["mag", "Magnitude", ""], ["phase", "Phase", PHASE_ABOUT],
                                       ["gd", "Group delay", ""], ["pz", "Poles and zeros", PZ_ABOUT]]) {
        const box = node("div", {className: "gf-plot" + (key === "pz" ? " gf-pz" : "")}, plotsEl);
        const ph = node("div", {className: "plot-head"}, box);
        node("span", {className: "small", textContent: label}, ph);
        if (about) infoIcon(`gf-${key}-about`, about, ph);
        if (key === "pz") {
            const sel = node("select", {id: "gf-pz-mode"}, ph);
            sel.setAttribute("aria-label", "Plane of the map");
            for (const [v, t] of PoleZero.MODES) sel.add(new Option(t, v));
            sel.value = pzMode;
            sel.addEventListener("change", () => {
                pzMode = sel.value;
                if (plots) plots.pz.zoom.reset();  // another map: its view goes (interfaces.md, Section 9.8)
                draw();
            });
        }
        canvases[key] = node("canvas", {id: `gf-${key}`}, box);
    }
    const pzList = node("p", {id: "gf-pz-list", className: "small value gf-line gf-pz-list"}, plotsEl);
    const designEl = node("p", {id: "gf-design", className: "small value gf-line"}, dlg);
    const problemsEl = node("p", {id: "gf-problems", className: "small gf-line status-warning"}, dlg);
    const blocksEl = node("div", {id: "gf-blocks", className: "gf-blocks"}, dlg);
    const addRow = node("div", {className: "buttons gf-add"}, dlg);
    // The list takes the focus when the dialog opens (autofocus): the first focusable element would otherwise be the
    // information icon by the title, whose bubble header.js shows on focus. The list's row stays in view.
    const kindSel = node("select", {id: "gf-kind", autofocus: true}, addRow);
    kindSel.setAttribute("aria-label", "Kind of block");
    for (const k of KINDS) kindSel.add(new Option(KIND_NAMES[k], k));
    const addBtn = node("button", {type: "button", id: "gf-add", textContent: "Add"}, addRow);
    infoIcon("gf-kinds", KINDS_ABOUT, addRow);
    const noteEl = node("p", {id: "gf-note", className: "small gf-line status-warning"}, dlg);
    const msgEl = node("p", {id: "gf-msg", className: "small gf-line"}, dlg);
    const buttons = node("div", {className: "buttons dialog-buttons"}, dlg);
    const applyBtn = node("button", {type: "button", id: "gf-apply", textContent: "Apply"}, buttons);
    const revertBtn = node("button", {type: "button", id: "gf-revert", textContent: "Revert"}, buttons);
    const offBtn = node("button", {type: "button", id: "gf-off", textContent: "Off"}, buttons);
    const closeBtn = node("button", {type: "button", id: "gf-close", textContent: "Close"}, buttons);
    document.body.append(dlg);

    // A status line's text, its full text as its title (the line cuts it); a selection in it stays (setText, plot.js).
    function lineText(e, t) {
        setText(e, t);
        if (e.title !== t) e.title = t;
    }

    // ---- the gateway's view of the slots -----------------------------------------------------------------------------
    const filters = () => (state && state.generator && state.generator.filters) || {};
    const applied = s => filters()[s] || null;
    // A slot's reply, when it answers this page's own request (replies.js; interfaces.md, Section 8.3), else "".
    const reply = s => {
        const t = (state && state.generator && state.generator.filter_messages &&
                   state.generator.filter_messages[s]) || "";
        return t && ScmReplies.mine(state, `generator.filter_messages.${s}`) ? t : "";
    };
    // What a slot's reply is (the gateway's genfilter.cpp, gf_apply, gf_off and gf_reload_all): "error" for a refusal
    // ("refused: …", "… ; the previous filter stays", "not loaded at 44100 Hz: …", "not loaded: …"), "warning" for one
    // taken with a reservation (kept until the engine has an output stream; a band left out at the rate), null for a
    // plain confirmation ("applied: …", "off", "loaded for 48000 Hz: …", "every block bypassed: plays unfiltered"),
    // which is not shown (ui_audit.md, GEN-19).
    const replyKind = t => !t ? null : /refused|not loaded|cannot|no engine/i.test(t) ? "error" :
        /^kept;|left out/.test(t) ? "warning" : null;
    const blocks = () => (slot !== null && edits[slot]) || [];

    // ---- the boxes' curves ----------------------------------------------------------------------------------------------
    const active = a => !!a && Array.isArray(a.blocks) && a.blocks.some(b => !b.bypass);
    const thumbKey = a => `${canon(a.blocks)}|${a.fs}`;
    // A preview that is the applied filter's: designed, with the applied summary, and with a curve.
    const matches = (m, a) => !!a && !!m.ok && m.summary === a.summary && Array.isArray(m.f) &&
        Array.isArray(m.mag_db) && m.f.length === m.mag_db.length && m.f.length > 1;
    function keepThumb(s, key, m) {
        thumbs[s] = {key, f: m.f, mag: m.mag_db};
        onThumb(s);
    }
    // The next slot whose active applied filter has no curve yet, asked for when no answer is awaited and the editor
    // is shut; an answer that does not come within 3 s counts as missed.
    function pumpThumbs() {
        if (thumbBusy || dlg.open) return;
        for (const s of Object.keys(filters())) {
            const a = applied(s);
            if (!active(a)) continue;
            const key = thumbKey(a), t = thumbs[s];
            if (t && t.key === key && (t.f || t.failed >= 2)) continue;
            thumbBusy = {slot: s, key};
            sendFn({type: "genfilter", slot: s, blocks: copy(a.blocks), action: "preview"});
            clearTimeout(thumbTimer);
            thumbTimer = setTimeout(() => missThumb(s, key), 3000);
            return;
        }
    }
    // An answer that did not come or did not match: the slot is asked for once more, then left without a curve.
    function missThumb(s, key) {
        if (!thumbBusy || thumbBusy.slot !== s) return;
        thumbBusy = null;
        clearTimeout(thumbTimer);
        const t = thumbs[s];
        thumbs[s] = {key, failed: (t && t.key === key && t.failed ? t.failed : 0) + 1};
        onThumb(s);
        pumpThumbs();
    }
    // The editor's own preview gives its slot's curve when the blocks it shows are the applied ones (after Apply).
    function takeEditorView(m) {
        const a = applied(slot);
        if (!active(a) || canon(blocks()) !== canon(a.blocks) || !matches(m, a)) return;
        const key = thumbKey(a), t = thumbs[slot];
        if (!t || t.key !== key || !t.f) keepThumb(slot, key, m);
    }
    // At each state: the curves of slots without an active applied filter dropped, the editor's preview taken, and the
    // next slot asked for.
    function syncThumbs() {
        for (const s of Object.keys(thumbs)) {
            if (!active(applied(s))) {
                delete thumbs[s];
                onThumb(s);
            }
        }
        if (dlg.open && slot !== null && view_ && view_.slot === slot) takeEditorView(view_);
        pumpThumbs();
    }
    // The curve a box draws: the applied filter's, at the rate it was designed at, or null while it is asked for.
    function thumb(s) {
        const a = applied(s), t = thumbs[s];
        return active(a) && t && t.f && t.key === thumbKey(a) ? {f: t.f, mag: t.mag} : null;
    }

    // The applied filter of a slot in one line, for the editor: its summary, or "none", and a warning when the engine
    // does not have it.
    function summary(s) {
        const a = applied(s);
        if (!a) return {text: "none", warn: false};
        if (!a.loaded) return {text: `${a.summary} (not loaded)`, warn: true};
        return {text: a.summary, warn: false};
    }

    // A row's filter box: two lines, each {text, cls} with cls "none" (dimmed), "status-warning" or "", and always a
    // title, the full summary, for the lines that the box's width cuts with an ellipsis. The second line gives the
    // sections, the taps and the FIR's delay, after "Not loaded" when the engine does not have the filter, so that the
    // ellipsis never cuts the warning (ui_audit.md, GEN-6). A box with an active filter also keeps room for its curve
    // (curve true), which thumb(s) gives once the gateway has answered, dimmed while the engine does not have the
    // filter (dim true).
    function box(s) {
        const a = applied(s), eng = state && state.generator && state.generator.engine_slots;
        if (!a && Array.isArray(eng) && eng.includes(s))
            return {lines: [{text: "Filter of an earlier session", cls: "status-warning"}, {text: "", cls: ""}],
                    title: "Filter of an earlier session: Off or Apply replaces it."};
        if (!a) return {lines: [{text: "No filter", cls: "none"}, {text: "", cls: ""}], title: "No filter"};
        const n = a.blocks.length;
        if (!a.blocks.some(b => !b.bypass))
            return {lines: [{text: "All blocks bypassed", cls: "none"}, {text: `${n} block${n === 1 ? "" : "s"}`, cls: ""}],
                    title: a.summary || "All blocks bypassed"};
        const parts = [];
        if (a.sections) parts.push(`${a.sections} section${a.sections === 1 ? "" : "s"}`);
        if (a.taps) parts.push(`${a.taps} taps`, a.delay_ms === null ? "not linear phase" :
                                                             `${+Number(a.delay_ms).toPrecision(3)} ms`);
        let second = parts.join(", "), cls = "";
        const first = FilterBlocks.short(a.blocks), title = a.summary || first;
        if (!a.loaded) {
            second = "Not loaded" + (second ? " · " + second : "");
            cls = "status-warning";
        }
        return {lines: [{text: first, cls: ""}, {text: second, cls}], title: a.loaded ? title : `${title} (not loaded)`,
                curve: true, dim: !a.loaded};
    }

    // ---- the block list (filterblocks.js) -------------------------------------------------------------------------------
    const list = FilterBlocks.make(blocksEl, {blocks, changed, rendered: keepInside, prefix: "gf-f"});
    const render = () => list.render();

    // ---- previews and the slot's state ----------------------------------------------------------------------------------
    function message(m) {
        sendFn(Object.assign({type: "genfilter", slot, blocks: copy(blocks())}, m));
    }

    // A preview at once, then at most every 100 ms while the blocks change, and once more after the last change.
    function schedulePreview() {
        clearTimeout(timer);
        if (slot === null) return;
        const go = () => { lastSent = Date.now(); previews++; message({action: "preview"}); };
        const wait = 100 - (Date.now() - lastSent);
        if (wait <= 0) go();
        else timer = setTimeout(go, wait);
    }

    function changed() {
        showSlot();
        schedulePreview();
    }

    const running = () => slot === "fra" && !!state && RUNNING.includes(state.fra_phase);

    // The applied filter, the gateway's last reply, and what stands in the way of Apply (the dialog's lines).
    function showSlot() {
        if (slot === null) return;
        const a = applied(slot), t = summary(slot);
        lineText(appliedEl, `Applied: ${t.text}`);
        appliedEl.className = "small value gf-line" + (t.warn ? " status-warning" : "");
        const r = reply(slot), kind = replyKind(r);
        lineText(msgEl, kind ? r : "");
        msgEl.className = "small gf-line" + (kind ? " status-" + kind : "");
        const notes = [];
        if (running()) notes.push("The measurement runs: the filter of its stimulus cannot change until it ends.");
        else if (canon(blocks()) !== canon(a ? a.blocks : [])) notes.push("Not applied.");
        lineText(noteEl, notes.join(" "));
        applyBtn.disabled = offBtn.disabled = running();
        revertBtn.disabled = canon(blocks()) === canon(a ? a.blocks : []);
    }

    // A state message: the slots' applied filters. Blocks the user has not changed since they were taken from the
    // applied filter follow it when another page applies a new one. The boxes' curves follow the applied filters.
    function update(m) {
        state = m;
        if (slot !== null) {
            const a = applied(slot), now = JSON.stringify(a ? a.blocks : []), was = JSON.parse(base[slot] || "[]");
            if (edits[slot] && canon(was) !== canon(a ? a.blocks : []) && canon(edits[slot]) === canon(was)) {
                edits[slot] = JSON.parse(now);
                base[slot] = now;
                if (dlg.open) { render(); schedulePreview(); }
            }
            if (dlg.open) showSlot();
        }
        syncThumbs();
    }

    // A genfilter_view: the answer a box asked for while the editor is shut, else the editor's preview of its slot.
    function view(m) {
        if (thumbBusy && !dlg.open && m.slot === thumbBusy.slot) {
            const s = thumbBusy.slot, key = thumbBusy.key, a = applied(s);
            if (active(a) && thumbKey(a) === key && matches(m, a)) {
                thumbBusy = null;
                clearTimeout(thumbTimer);
                keepThumb(s, key, m);
                pumpThumbs();
            } else missThumb(s, key);
            return;
        }
        if (m.slot !== slot) return;
        view_ = m;
        const parts = [];
        if (m.ok && (m.sections || m.taps)) {
            parts.push(`${m.sections} section${m.sections === 1 ? "" : "s"}`);
            if (m.taps) parts.push(m.delay_ms === null ? `${m.taps} taps, not linear phase` :
                                   `${m.taps} taps, delay ${Number(m.delay_ms.toPrecision(4))} ms`);
        } else if (m.ok) parts.push("No filter");
        if (!m.output) parts.push(`designed at ${m.fs / 1000} kHz: no output stream`);
        lineText(designEl, parts.join(", "));
        // the FRA streams its swept and periodic excitations through the filter (Section 25.3)
        const probs = (m.problems || []).concat(m.ok && !m.streaming_ok ? [m.slot === "fra" ?
            "More than 1023 taps: the FRA's swept and periodic runs refuse it." :
            "More than 1023 taps: white and pink noise, sweeps, the inputs' pass-through, control outputs and file " +
            "playback refuse it."] : []);
        lineText(problemsEl, probs.join(" "));
        problemsEl.className = "small gf-line " + (m.ok ? "status-warning" : "status-error");
        draw();
        if (dlg.open) takeEditorView(m);
    }

    // ---- plots ---------------------------------------------------------------------------------------------------------
    function ensurePlots() {
        if (plots) return;
        plots = {mag: new Plot(canvases.mag, 12, draw), phase: new Plot(canvases.phase, 12, draw),
                 gd: new Plot(canvases.gd, 12, draw), pz: new Plot(canvases.pz, 12, draw)};
        // zooming (interfaces.md, Section 9.8): the three plots over frequency share one x view and one list of steps;
        // the pole-zero map zooms on equal scales
        const group = new ZoomGroup();
        for (const key of ["mag", "phase", "gd"]) zoomButtons(`gf-${key}`, new Zoom(plots[key], {group, onChange: draw}));
        zoomButtons("gf-pz", new Zoom(plots.pz, {equal: true, onChange: draw}));
    }

    function linTicks(r, n) {
        const st = niceStep(r.hi - r.lo, n), out = [];
        for (let v = Math.ceil(r.lo / st) * st; v <= r.hi + 1e-9 * st; v += st) out.push({v, label: fmt(v, st)});
        return out;
    }

    function trace(Pl, xs, ys, X, Y) {
        const c = Pl.ctx;
        c.strokeStyle = cssVar("--ch1");
        c.lineWidth = 1.5;
        c.beginPath();
        let pen = false;
        for (let i = 0; i < xs.length; i++) {
            if (ys[i] === null || !isFinite(ys[i])) { pen = false; continue; }
            const x = Pl.m.l + X(xs[i]), y = Pl.m.t + Y(ys[i]);
            if (pen) c.lineTo(x, y); else c.moveTo(x, y);
            pen = true;
        }
        c.stroke();
    }

    const RANGES = {
        mag_db: v => {
            const lo = v.length ? Math.min(...v, 0) : -20, hi = v.length ? Math.max(...v, 0) : 10;
            const top = 10 * Math.ceil((hi + 1) / 10), bottom = Math.max(-120, 10 * Math.floor((lo - 1) / 10));
            return {lo: Math.min(bottom, top - 20), hi: top};
        },
        phase_deg: v => v.length ? {lo: Math.floor(Math.min(...v) / 90) * 90 - 10, hi: Math.ceil(Math.max(...v) / 90) * 90 + 10}
            : {lo: -190, hi: 190},
        gd_ms: v => {
            const lo = v.length ? Math.min(0, ...v) : 0, hi = v.length ? Math.max(...v) : 1;
            return {lo: lo * 1.1, hi: Math.max(hi * 1.1, lo * 1.1 + 0.01)};
        },
    };

    function drawPlot(Pl, key, unit) {
        if (!Pl.visible) return;
        Pl.begin();
        const p = view_ && view_.ok && view_.f && view_.f.length ? view_ : null;
        const ax = freqAxisOf(true, 2 * 0.45 * (view_ ? view_.fs : 48000), 0, 10);
        const home = RANGES[key](p ? p[key].filter(v => v !== null && isFinite(v)) : []);
        // the view (Section 9.8): the frequencies shared by the three plots, y of this plot alone
        const zv = Pl.zoom.view({x: [ax.fmin, ax.fmax], xlog: true, y: [home.lo, home.hi]});
        const l0 = Math.log10(zv.x[0]), l1 = Math.log10(zv.x[1]), r = {lo: zv.y[0], hi: zv.y[1]};
        const X = f => (Math.log10(f) - l0) / (l1 - l0) * Pl.pw;
        const Y = v => (1 - (v - r.lo) / (r.hi - r.lo)) * Pl.ph;
        if (zv.xZoomed) {
            for (const [f, label] of zoomFrequencyTicks(zv.x[0], zv.x[1], Pl.pw / (l1 - l0))) Pl.gridX(X(f), label);
        } else frequencyGrid(Pl, ax);
        for (const t of linTicks(r, key === "mag_db" ? 4 : 3)) Pl.gridY(Y(t.v), t.label);
        Pl.clip();
        if (p) trace(Pl, p.f, p[key], X, Y);
        Pl.unclip();
        Pl.frame("Hz", unit);
        if (!p) Pl.message(view_ && !view_.ok ? "refused" : "no filter");
    }

    // The generator schedules the editor in the same frame as its two preview plots.
    let requestEditor = paint;
    function draw() { requestEditor(); }
    function paint() {
        if (!plots || !dlg.open) return;
        drawPlot(plots.mag, "mag_db", "dB");
        drawPlot(plots.phase, "phase_deg", "degrees");
        drawPlot(plots.gd, "gd_ms", "ms");
        const v = view_ && view_.ok ? view_ : null;
        pzDrawn = PoleZero.draw(plots.pz, v, pzMode);
        lineText(pzList, PoleZero.list(v).join("\n"));  // a line per block, as many as there are (generator.css)
    }

    // ---- opening and closing ---------------------------------------------------------------------------------------------
    // Beside the element it was opened from (the tone's or source's dialog, the FRA's setup), to its right where it
    // fits and otherwise to its left, kept inside the window.
    // The editor stays below the page's header, so that it never covers Stop output there, and no taller than the
    // window below it.
    function topLimit() {
        const hd = typeof document.querySelector === "function" ? document.querySelector("header") : null;
        return hd && hd.getBoundingClientRect ? Math.round(hd.getBoundingClientRect().bottom) + 8 : 8;
    }

    // The page's other dialogs that are open (the Generator page's tone and source settings), which the editor never
    // covers (ui_audit.md, GEN-20): their left and right edges. The editor is about as tall as the window, so only the
    // columns they take count.
    function others() {
        let shown = [];
        try { shown = Array.from(document.querySelectorAll("dialog[open]")); } catch (_) { shown = []; }
        return shown.filter(d => d !== dlg && typeof d.getBoundingClientRect === "function")
            .map(d => d.getBoundingClientRect()).filter(r => r.right > r.left);
    }

    // Beside its anchor as before (to its right, else to its left), unless that covers another open dialog: then to the
    // right of that dialog, to its left, or at either edge of the window, the first of these that covers none; where
    // none is free (a narrow window), the one that covers the least.
    let lastAnchor = null;
    function place(anchor) {
        if (anchor !== undefined) lastAnchor = anchor;
        const W = window.innerWidth || 1280, H = window.innerHeight || 800, top0 = topLimit();
        dlg.style.maxHeight = Math.max(200, H - top0 - 8) + "px";
        const w = dlg.getBoundingClientRect().width, h = dlg.getBoundingClientRect().height;
        const r = lastAnchor && lastAnchor.getBoundingClientRect ? lastAnchor.getBoundingClientRect() : null;
        let first = r ? r.right + 12 : (W - w) / 2;
        if (first + w > W - 8) first = r ? r.left - w - 12 : W - w - 8;
        const clamp = x => Math.round(Math.max(8, Math.min(x, W - w - 8)));
        const obs = others();
        const covered = x => obs.reduce((s, o) => s + Math.max(0, Math.min(x + w, o.right) - Math.max(x, o.left)), 0);
        const tries = [first, ...obs.flatMap(o => [o.right + 12, o.left - w - 12]), 8, W - w - 8].map(clamp);
        const free = tries.find(x => covered(x) === 0);
        const left = free !== undefined ? free : tries.reduce((b, x) => (covered(x) < covered(b) ? x : b));
        dlg.style.left = left + "px";
        dlg.style.top = Math.round(Math.max(top0, Math.min(r ? r.top : top0, H - h - 8))) + "px";
    }

    // A dialog that has grown past the bottom of the window (blocks added) moves up, as far as the window's top.
    function keepInside() {
        if (!dlg.open) return;
        const r = dlg.getBoundingClientRect(), H = window.innerHeight || 800;
        if (r.bottom > H - 8) dlg.style.top = Math.round(Math.max(topLimit(), H - r.height - 8)) + "px";
    }

    // The editor for slot s ("tone0" to "tone3", "source0" to "source7", "fra"), titled with the page's name for it. A
    // slot opened for the first time starts from its applied blocks; one opened before keeps what was edited.
    function open(s, name, anchor) {
        // a box's request still waiting gives way to the editor's previews; it is asked again once the editor shuts
        if (thumbBusy) {
            clearTimeout(thumbTimer);
            thumbBusy = null;
        }
        if (slot !== s) {
            clearTimeout(timer);
            view_ = null;
            lineText(designEl, "");
            lineText(problemsEl, "");
        }
        slot = s;
        if (!edits[s]) {
            const a = applied(s);
            base[s] = JSON.stringify(a ? a.blocks : []);
            edits[s] = JSON.parse(base[s]);
        }
        setText(titleEl, `Filter: ${name}`);
        render();
        if (!dlg.open) dlg.show();
        ensurePlots();
        place(anchor || null);
        showSlot();
        lastSent = 0;
        schedulePreview();
        draw();
    }

    function close() {
        if (dlg.open) dlg.close();
    }

    addBtn.addEventListener("click", () => {
        if (slot === null) return;
        blocks().push(FilterBlocks.create(kindSel.value, {fs: view_ ? view_.fs : 48000}));
        render();
        changed();
    });
    applyBtn.addEventListener("click", () => {
        base[slot] = JSON.stringify(blocks());
        message({action: "apply"});
    });
    revertBtn.addEventListener("click", () => {
        const a = applied(slot);
        base[slot] = JSON.stringify(a ? a.blocks : []);
        edits[slot] = JSON.parse(base[slot]);
        render();
        changed();
    });
    offBtn.addEventListener("click", () => message({action: "off"}));
    closeBtn.addEventListener("click", close);
    // Shut, the editor's last preview is let in before the boxes ask again for the curves they lack.
    dlg.addEventListener("close", () => {
        clearTimeout(timer);
        setTimeout(pumpThumbs, 400);
    });
    // Escape shuts the editor, also when the focus has gone back to the page, but first an information bubble that is
    // open (header.js closes that). The page's own Escape, which shuts its dialogs, does not act on the same key press.
    document.addEventListener("keydown", e => {
        if (e.key !== "Escape" || e.defaultPrevented || !dlg.open) return;
        let bubble = false;
        try { bubble = !!document.querySelector(".info-pop:popover-open"); } catch (_) { bubble = false; }
        if (!bubble) close();
        e.preventDefault();
    });

    return {
        // o.send sends a message to the gateway; o.thumb(slot) is called when a slot's curve comes or goes
        init(o) {
            if (o && o.send) sendFn = o.send;
            if (o && o.thumb) onThumb = o.thumb;
            if (o && o.requestEditor) requestEditor = o.requestEditor;
        },
        update, view, open, close, paint, summary, box, thumb, short: FilterBlocks.short,
        isOpen: () => dlg.open,
        // placed again beside the element it was opened from, clear of the page's dialogs open now: the page calls it
        // when it opens one of its own dialogs (GEN-20)
        avoidDialogs: () => { if (dlg.open) place(); },
        openSlot: () => (dlg.open ? slot : null),
        dialog: dlg,
        // for the checks: the slot open, the blocks being edited and the previews asked for
        debug: () => ({slot, blocks: blocks(), previews, view: view_, pzMode, pzDrawn, thumbBusy, thumbs}),
    };
})();
