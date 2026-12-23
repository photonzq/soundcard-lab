r"""Every page's channel lists offer the active channels alone (framework_plan.md, Sections 145.12, 145.13 and 145.17):
a helper in settings.js (ScmSettings.activeInputs), and each page's own list builder changed in place, so that a
channel in use that the list leaves out stays as an option marked "(not active)" and a list is built again when what
it offers changes. As anchored replacements and cuts that apply to HEAD's version of a file another session also edits
(the commit rebuilds the shared files from HEAD with this script); idempotent; the files keep their line endings.

Usage: python edit_corr_active_lists.py <repository root>"""
import sys
from pathlib import Path

E = []  # ("edit", file, old, new) or ("cut", file, start, end)


def edit(path, old, new):
    E.append(("edit", path, old, new))


def cut(path, start, end):
    E.append(("cut", path, start, end))


W = "frontend/web/"
C = "frontend/checks/"

# ---- settings.js: the active inputs of the last state, for every page ---------------------------------------------------
edit(W + "settings.js", """        replyKind,
        rateLabel,
    };""", """        replyKind,
        rateLabel,
        // the active inputs, from 1, of an input stream of n channels (framework_plan.md, Section 145.12): the last
        // state's list for the device open, or every channel before a state holds one
        activeInputs(n) {
            const a = state && state.active && Array.isArray(state.active.inputs) ? state.active.inputs : null;
            const all = Array.from({length: Math.max(0, n | 0)}, (_, i) => i + 1);
            return a ? all.filter(c => a.includes(c)) : all;
        },
    };""")

# ---- app.js: the trigger's, the spectrogram's and the cross pair's lists -------------------------------------------------
edit(W + "app.js", """function setOptions(select, n, label) {
    const keep = select.value;
    if (select.options.length === n) return;
    select.innerHTML = "";
    for (let i = 0; i < n; i++) select.add(new Option(label(i), String(i)));
    if (keep && parseInt(keep, 10) < n) select.value = keep;
}""", """// A list of input channels (framework_plan.md, Section 145.11): the active ones of n (every one without a list), each
// value its index from 0; a channel in use that the list leaves out stays, marked "(not active)" (Section 145.13).
// Built again only when what it offers changes, its value kept; true when it was built again.
function setOptions(select, n, label, active, inUse) {
    const keep = select.value;
    const chans = [];
    for (let i = 0; i < n; i++) if (!Array.isArray(active) || active.includes(i + 1)) chans.push(i);
    const extra = Number.isInteger(inUse) && inUse >= 0 && inUse < n && !chans.includes(inUse) ? inUse : -1;
    const key = `${n}|${chans.join(",")}|${extra}`;
    if (select.dataset && select.dataset.chans === key) return false;
    if (select.dataset) select.dataset.chans = key;
    select.innerHTML = "";
    const all = extra >= 0 ? [...chans, extra].sort((a, b) => a - b) : chans;
    for (const i of all) select.add(new Option(label(i) + (i === extra ? " (not active)" : ""), String(i)));
    if (keep !== "" && all.includes(parseInt(keep, 10))) select.value = keep;
    return true;
}""")
edit(W + "app.js", """    const nin = m.input ? m.input.channels : 0;
    setOptions($("tchan"), nin, i => "Channel " + (i + 1));
    setOptions($("sg-chan"), nin, i => "Channel " + (i + 1));
    if ($("cross-a").options.length !== nin) {
        setOptions($("cross-a"), nin, i => String(i + 1));
        setOptions($("cross-b"), nin, i => String(i + 1));
        if (nin >= 2) { $("cross-a").value = String(m.spectrum.pair[0]); $("cross-b").value = String(m.spectrum.pair[1]); }
        crossFields();
    }""", """    const nin = m.input ? m.input.channels : 0;
    // the active inputs alone, a channel in use kept and marked (framework_plan.md, Sections 145.12 and 145.13)
    const actIn = m.active && Array.isArray(m.active.inputs) ? m.active.inputs : undefined;
    const pair = m.spectrum.pair || [0, 1];
    setOptions($("tchan"), nin, i => "Channel " + (i + 1), actIn, m.scope.channel);
    setOptions($("sg-chan"), nin, i => "Channel " + (i + 1), actIn, m.spectrogram.channel);
    const builtA = setOptions($("cross-a"), nin, i => String(i + 1), actIn, pair[0]);
    const builtB = setOptions($("cross-b"), nin, i => String(i + 1), actIn, pair[1]);
    if (builtA || builtB) {
        if (nin >= 2) { $("cross-a").value = String(pair[0]); $("cross-b").value = String(pair[1]); }
        crossFields();
    }""")
edit(W + "app.js", """    const n = sel.options ? sel.options.length : 0;
    if (n < 2) return;
    const cur = parseInt(sel.value || "0", 10) || 0;
    sel.value = String((cur + 1) % n);""", """    const n = sel.options ? sel.options.length : 0;
    if (n < 2) return;
    // the next channel the list offers (the active ones: their values need not follow on)
    const opts = Array.from(sel.options), at = opts.findIndex(o => o.value === sel.value);
    sel.value = opts[(at + 1) % n].value;""")


# ---- the lock-in: its five channel fields become lists of the active inputs (Section 145.17) ----------------------------
for fid, label, val in [("li-a", "Channel A", 1), ("li-b", "Channel B", 2), ("li-d-in", "Input channel", 1),
                        ("li-f-in", "Input channel", 1), ("li-pch", "Input channel", 1)]:
    edit(W + "lockin.html", f'<input id="{fid}" type="number" min="1" max="32" step="1" value="{val}">',
         f'<select id="{fid}"><option value="{val}" selected>Ch {val}</option></select>')
edit(W + "lockin.js", """function follow(id, value) {
    const el = $(id);
    if (document.activeElement === el || el.dataset.edited || Knob.holds(el)) return;""", """// The lock-in's channel lists (framework_plan.md, Section 145.17): the active inputs of the stream open, values from 1
// as the number fields' were; a channel in use that the list leaves out stays, marked "(not active)" (Section
// 145.13). Built again only when what it offers changes, the value kept.
const CHAN_IDS = ["li-a", "li-b", "li-pch", "li-f-in", "li-d-in"];
function buildChans(id, inUse) {
    const el = $(id);
    if (!el || !el.options) return;
    const n = lastState && lastState.input ? lastState.input.channels : 0;
    const act = globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(n)
                                                     : Array.from({length: n}, (_, i) => i + 1);
    const extra = Number.isInteger(inUse) && inUse >= 1 && !act.includes(inUse) ? inUse : 0;
    const key = `${act.join(",")}|${extra}`;
    if (el.dataset.chans === key) return;
    el.dataset.chans = key;
    const keep = el.value;
    const all = extra ? [...act, extra].sort((a, b) => a - b) : act;
    el.innerHTML = "";
    for (const c of all) el.add(new Option(`Ch ${c}${c === extra ? " (not active)" : ""}`, String(c)));
    if (all.includes(parseInt(keep, 10))) el.value = keep;
}

function follow(id, value) {
    const el = $(id);
    if (CHAN_IDS.includes(id)) buildChans(id, Number(value));  // the channel among the options, marked if inactive
    if (document.activeElement === el || el.dataset.edited || Knob.holds(el)) return;""")
edit(W + "lockin.js", """    if (!m.lockin) return;
    const j = demodIndex();""", """    if (!m.lockin) return;
    for (const id of CHAN_IDS) buildChans(id, parseInt($(id).value, 10));  // the active inputs as they stand
    const j = demodIndex();""")
edit(W + "lockin.js", """    if (document.activeElement !== $("li-d-in") && delta.input != null) setValue($("li-d-in"), delta.input + 1);""",
     """    if (document.activeElement !== $("li-d-in") && delta.input != null) {
        buildChans("li-d-in", delta.input + 1);
        setValue($("li-d-in"), delta.input + 1);
    }""")

# ---- FRA, Sweeps, Impedance: their input lists (Section 145.12), the channel in use from the gateway's settings -------
ACTIVE_FN = """// The active inputs of a stream of count channels, from 0 (framework_plan.md, Section 145.12), and a channel in use
// that they leave out, -1 for none (Section 145.13).
function activeOf(count, inUse) {
    const act = (globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(count)
                                                      : Array.from({length: count}, (_, i) => i + 1)).map(c => c - 1);
    const u = Number(inUse);
    return {act, extra: inUse !== null && inUse !== "" && Number.isInteger(u) && u >= 0 && u < count &&
        !act.includes(u) ? u : -1};
}
"""
edit(W + "fra.js", """function channelOptions(input, count, defaultValue) {
    if (input.options.length === count) return;
    const selected = input.value !== "" ? Number(input.value) : defaultValue;
    input.replaceChildren(...Array.from({length: count}, (_, i) => new Option(String(i + 1), String(i))));
    if (count) input.value = String(Math.min(selected, count - 1));
}""", ACTIVE_FN + """// A list of the active inputs, values from 0, the channel in use kept and marked "(not active)"; built again only when
// what it offers changes.
function channelOptions(input, count, defaultValue, inUse) {
    const {act, extra} = activeOf(count, inUse);
    const key = `${count}|${act.join(",")}|${extra}`;
    if (input.dataset && input.dataset.chans === key) return;
    if (input.dataset) input.dataset.chans = key;
    const selected = input.value !== "" ? Number(input.value) : defaultValue;
    const all = extra >= 0 ? [...act, extra].sort((a, b) => a - b) : act;
    input.replaceChildren(...all.map(i => new Option(String(i + 1) + (i === extra ? " (not active)" : ""), String(i))));
    if (all.length) input.value = String(all.includes(selected) ? selected : all[0]);
}""")
edit(W + "fra.js", """    channelOptions(el("response"), ins?.channels ?? 0, 0);
    channelOptions(el("reference"), ins?.channels ?? 0, 0);
    outputBoxes(Math.min(outs?.channels ?? 0, 32));""", """    const fs = deviceState?.fra_settings || {};
    channelOptions(el("response"), ins?.channels ?? 0, 0, fs.response);
    channelOptions(el("reference"), ins?.channels ?? 0, 0, fs.reference);
    outputBoxes(Math.min(outs?.channels ?? 0, 32));""")
edit(W + "fra.js", """        channelOptions(el(SETTING_FIELDS[key]), ins?.channels ?? 0, Number(s[key]) || 0);""",
     """        channelOptions(el(SETTING_FIELDS[key]), ins?.channels ?? 0, Number(s[key]) || 0, s[key]);""")
edit(W + "sweeps.js", """function channelOptions(sel, count, withNone) {
    const want = count + (withNone ? 1 : 0);
    if (sel.options.length === want) return;
    const keep = sel.value;
    const opts = [];
    if (withNone) opts.push(new Option("None", ""));
    for (let c = 0; c < count; c++) opts.push(new Option(String(c + 1), String(c)));""", ACTIVE_FN + """// A list of the active inputs, values from 0 (with None first, ""), the channel in use kept and marked "(not
// active)"; built again only when what it offers changes.
function channelOptions(sel, count, withNone, inUse) {
    const {act, extra} = activeOf(count, inUse);
    const key = `${count}|${withNone}|${act.join(",")}|${extra}`;
    if (sel.dataset && sel.dataset.chans === key) return;
    if (sel.dataset) sel.dataset.chans = key;
    const keep = sel.value;
    const opts = [];
    if (withNone) opts.push(new Option("None", ""));
    for (const c of extra >= 0 ? [...act, extra].sort((a, b) => a - b) : act)
        opts.push(new Option(String(c + 1) + (c === extra ? " (not active)" : ""), String(c)));""")
edit(W + "sweeps.js", """    channelOptions($("sw-response"), ins?.channels ?? 0, false);
    channelOptions($("sw-reference"), ins?.channels ?? 0, true);
    outputBoxes(Math.min(outs?.channels ?? 0, 32));""", """    const ss = deviceState?.sweep_settings || {};
    channelOptions($("sw-response"), ins?.channels ?? 0, false, ss.response);
    channelOptions($("sw-reference"), ins?.channels ?? 0, true, ss.reference);
    outputBoxes(Math.min(outs?.channels ?? 0, 32));""")
edit(W + "impedance.js", """function channelOptions(select, count) {
    if (select.options.length === count) return;
    const keep = select.value;
    select.replaceChildren(...Array.from({length: count}, (_, i) => new Option(String(i + 1), String(i))));
    if (keep !== "" && Number(keep) < count) select.value = keep;
}""", ACTIVE_FN + """// A list of the active inputs, values from 0, the channel in use kept and marked "(not active)"; built again only when
// what it offers changes.
function channelOptions(select, count, inUse) {
    const {act, extra} = activeOf(count, inUse);
    const key = `${count}|${act.join(",")}|${extra}`;
    if (select.dataset && select.dataset.chans === key) return;
    if (select.dataset) select.dataset.chans = key;
    const keep = select.value;
    const all = extra >= 0 ? [...act, extra].sort((a, b) => a - b) : act;
    select.replaceChildren(...all.map(i => new Option(String(i + 1) + (i === extra ? " (not active)" : ""), String(i))));
    if (keep !== "" && all.includes(Number(keep))) select.value = keep;
}""")
edit(W + "impedance.js", """    channelOptions($("u1"), ins?.channels ?? 0);
    channelOptions($("u2"), ins?.channels ?? 0);""", """    channelOptions($("u1"), ins?.channels ?? 0, imp?.cfg?.u1);
    channelOptions($("u2"), ins?.channels ?? 0, imp?.cfg?.u2);""")

# ---- the meters: the lists for a new meter or trace, each panel's channel, the histogram's (Section 145.12) -------------
ACT0 = """(globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(channels)
                 : Array.from({length: channels}, (_, c) => c + 1)).map(c => c - 1)"""
edit(W + "meters.js", """function refillChannels() {
    const s = $("mt-add-ch"), keep = s.value;
    s.innerHTML = "";
    for (let c = 0; c < channels; c++) s.add(new Option(`Channel ${c + 1}`, `${c}`));
    if (keep && parseInt(keep, 10) < channels) s.value = keep;
    const tc = $("mt-tr-ch"), tkeep = tc.value;
    tc.innerHTML = "";
    for (let c = 0; c < channels; c++) tc.add(new Option(`Channel ${c + 1}`, `${c}`));
    if (tkeep && parseInt(tkeep, 10) < channels) tc.value = tkeep;""", """// The active inputs of the meters' channels, from 0 (framework_plan.md, Section 145.12), and what the lists were last
// built for.
const activeChannels = () => """ + ACT0 + """;
let activeKey = "";
function refillChannels() {
    const act = activeChannels();
    activeKey = `${channels}|${act.join(",")}`;
    const s = $("mt-add-ch"), keep = s.value;
    s.innerHTML = "";
    for (const c of act) s.add(new Option(`Channel ${c + 1}`, `${c}`));
    if (keep && act.includes(parseInt(keep, 10))) s.value = keep;
    const tc = $("mt-tr-ch"), tkeep = tc.value;
    tc.innerHTML = "";
    for (const c of act) tc.add(new Option(`Channel ${c + 1}`, `${c}`));
    if (tkeep && act.includes(parseInt(tkeep, 10))) tc.value = tkeep;""")
edit(W + "meters.js", """    fill("ch", Array.from({length: Math.max(channels, p.ch + 1)}, (_, c) => [c, `${c + 1}`]), p.ch);""",
     """    // the active channels, the panel's own kept and marked when it is not one (framework_plan.md, Section 145.13)
    const act = activeChannels(), chs = act.includes(p.ch) ? act : [...act, p.ch].sort((a, b) => a - b);
    fill("ch", chs.map(c => [c, `${c + 1}${act.includes(c) ? "" : " (not active)"}`]), p.ch);""")
edit(W + "meters.js", """    globalThis.ScmHistogram?.state(m.histogram);""", """    globalThis.ScmHistogram?.state(m.histogram);
    if (channels && `${channels}|${activeChannels().join(",")}` !== activeKey) refillChannels();  // the active list""")
edit(W + "histogram.js", """    function fillChannels(n) {
        if (n === channels) return;
        channels = n;
        const s = $("mt-hist-ch"), keep = s.value;
        s.innerHTML = "";
        s.add(new Option("All channels", "all"));
        for (let c = 0; c < n; c++) s.add(new Option(`Channel ${c + 1}`, String(c)));""", """    // the active channels (framework_plan.md, Section 145.12), from 0; "all" stands for them
    const activeOf = n => (globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(n)
                                                               : Array.from({length: n}, (_, c) => c + 1)).map(c => c - 1);
    let builtKey = "";
    function fillChannels(n) {
        const act = activeOf(n), key = `${n}|${act.join(",")}`;
        if (key === builtKey) return;
        builtKey = key;
        channels = n;
        const s = $("mt-hist-ch"), keep = s.value;
        s.innerHTML = "";
        s.add(new Option("All channels", "all"));
        for (const c of act) s.add(new Option(`Channel ${c + 1}`, String(c)));""")
edit(W + "histogram.js", """        return v === "all" ? [...Array(frame.channels).keys()] : [parseInt(v, 10)].filter(c => c < frame.channels);""",
     """        return v === "all" ? activeOf(frame.channels) : [parseInt(v, 10)].filter(c => c < frame.channels);""")

# ---- XY, Filters, calibration, the generator's pass-through and modulation inputs ---------------------------------------
edit(W + "xy.js", """function channelLists(n) {
    for (const [id, dflt] of [["xy-x", 0], ["xy-y", Math.min(1, n - 1)]]) {
        const sel = $(id);
        if (sel.options.length === n) continue;
        const keep = sel.value !== "" ? parseInt(sel.value, 10) : (sel.dataset.restored ? parseInt(sel.dataset.restored, 10) : dflt);
        sel.replaceChildren(...Array.from({length: n}, (_, c) => new Option(`Input ${c + 1}`, String(c))));
        sel.value = String(Number.isFinite(keep) && keep < n ? keep : dflt);
    }
}""", """// The X and Y lists: the active inputs (framework_plan.md, Section 145.12), an input in use that they leave out kept and
// marked "(not active)" (Section 145.13); built again only when what they offer changes.
function channelLists(n) {
    const act = (globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(n)
                                                      : Array.from({length: n}, (_, c) => c + 1)).map(c => c - 1);
    for (const [id, dflt] of [["xy-x", 0], ["xy-y", Math.min(1, n - 1)]]) {
        const sel = $(id);
        const keep = sel.value !== "" ? parseInt(sel.value, 10)
                                      : (sel.dataset.restored ? parseInt(sel.dataset.restored, 10) : dflt);
        const extra = Number.isFinite(keep) && keep >= 0 && keep < n && !act.includes(keep) ? keep : -1;
        const key = `${n}|${act.join(",")}|${extra}`;
        if (sel.dataset.chans === key) continue;
        sel.dataset.chans = key;
        const all = extra >= 0 ? [...act, extra].sort((a, b) => a - b) : act;
        sel.replaceChildren(...all.map(c => new Option(`Input ${c + 1}${c === extra ? " (not active)" : ""}`,
                                                       String(c))));
        sel.value = String(all.includes(keep) ? keep : all.includes(dflt) ? dflt : (all[0] ?? 0));
    }
}""")
edit(W + "filters.js", """    const sel = $("f-channel");
    if (sel.options.length !== nch) {
        const keep = sel.value;
        sel.innerHTML = "";
        for (let c = 0; c < nch; c++) sel.add(new Option(`Input ${c + 1}`, String(c)));
        if (keep && +keep < nch) sel.value = keep;
    }""", """    // the active inputs (framework_plan.md, Section 145.12), the one chosen kept and marked when it is not one (Section
    // 145.13); built again only when what it offers changes
    const sel = $("f-channel");
    const act = (globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(nch)
                                                      : Array.from({length: nch}, (_, c) => c + 1)).map(c => c - 1);
    const cur = sel.value !== "" ? +sel.value : -1;
    const extra = cur >= 0 && cur < nch && !act.includes(cur) ? cur : -1;
    const ckey = `${nch}|${act.join(",")}|${extra}`;
    if (sel.dataset.chans !== ckey) {
        sel.dataset.chans = ckey;
        const keep = sel.value;
        sel.innerHTML = "";
        for (const c of extra >= 0 ? [...act, extra].sort((a, b) => a - b) : act)
            sel.add(new Option(`Input ${c + 1}${c === extra ? " (not active)" : ""}`, String(c)));
        if (keep && (act.includes(+keep) || +keep === extra)) sel.value = keep;
    }""")
edit(W + "calibration.js", """function buildCompRefChannels(nIn) {
    const sel = $("comp-rchan");
    if (!sel) return;
    const keep = sel.value;
    const opts = [];
    for (let c = 0; c < nIn; c++) opts.push(new Option(`Input ${c + 1}`, String(c)));
    sel.replaceChildren(...opts);
    if (keep !== "" && Number(keep) >= 0 && Number(keep) < nIn) sel.value = keep;
}""", """// The reference input's list: the active inputs (framework_plan.md, Section 145.12), the one in use kept and marked
// "(not active)" when it is not one (Section 145.13); built again only when what it offers changes.
function buildCompRefChannels(nIn, inUse) {
    const sel = $("comp-rchan");
    if (!sel) return;
    const act = (globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(nIn)
                                                      : Array.from({length: nIn}, (_, c) => c + 1)).map(c => c - 1);
    const u = Number(inUse);
    const extra = Number.isInteger(u) && u >= 0 && u < nIn && !act.includes(u) ? u : -1;
    const key = `${nIn}|${act.join(",")}|${extra}`;
    if (sel.dataset && sel.dataset.chans === key) return;
    if (sel.dataset) sel.dataset.chans = key;
    const keep = sel.value;
    const all = extra >= 0 ? [...act, extra].sort((a, b) => a - b) : act;
    sel.replaceChildren(...all.map(c => new Option(`Input ${c + 1}${c === extra ? " (not active)" : ""}`, String(c))));
    if (keep !== "" && all.includes(Number(keep))) sel.value = keep;
}""")
edit(W + "calibration.js", """    if (nIn !== builtIn) { buildInputs(nIn); buildCompRefChannels(nIn); builtIn = nIn; drawThumbs(); }""",
     """    if (nIn !== builtIn) { buildInputs(nIn); builtIn = nIn; drawThumbs(); }
    buildCompRefChannels(nIn, m.calibration?.compensation?.phase_ref_channel);  // again when the active list changes""")
edit(W + "generator.js", """function inputOptions() {
    const n = Math.max(1, state && state.input ? state.input.channels : 1), sel = $("d-input");
    if (sel.options.length === n) return;
    const keep = sel.value;
    sel.innerHTML = "";
    for (let c = 0; c < n; c++) sel.add(new Option(`Input ${c + 1}`, String(c)));
    if (Number(keep) < n) sel.value = keep;
}""", """// The pass-through's input list: the active inputs (framework_plan.md, Section 145.12), the one in use kept and marked
// "(not active)" when it is not one (Section 145.13); built again only when what it offers changes.
function inputOptions(inUse) {
    const n = Math.max(1, state && state.input ? state.input.channels : 1), sel = $("d-input");
    const act = (globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(n)
                                                      : Array.from({length: n}, (_, c) => c + 1)).map(c => c - 1);
    const u = Number(inUse);
    const extra = Number.isInteger(u) && u >= 0 && u < n && !act.includes(u) ? u : -1;
    const key = `${n}|${act.join(",")}|${extra}`;
    if (sel.dataset && sel.dataset.chans === key) return;
    if (sel.dataset) sel.dataset.chans = key;
    const keep = sel.value;
    sel.innerHTML = "";
    for (const c of extra >= 0 ? [...act, extra].sort((a, b) => a - b) : act)
        sel.add(new Option(`Input ${c + 1}${c === extra ? " (not active)" : ""}`, String(c)));
    if ([...sel.options].some(o => o.value === keep)) sel.value = keep;
}""")
edit(W + "generator.js", """    inputOptions();
    follow("d-input", String(s.input));""", """    inputOptions(s.input);
    follow("d-input", String(s.input));""")
edit(W + "genmod.js", """        const isel = p.inputF.control, n = Math.max(1, ctx ? ctx.inputs() : 1, Number(input) || 1);
        isel.innerHTML = "";
        for (let k = 1; k <= n; k++) isel.add(new Option(`Input ${k}`, String(k)));
        isel.value = String(Number(input) || 1);""", """        // the active inputs (framework_plan.md, Section 145.12), the one in use kept and marked when it is not one
        const isel = p.inputF.control, n = Math.max(1, ctx ? ctx.inputs() : 1, Number(input) || 1);
        const act = globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(ctx ? ctx.inputs() : 1) : null;
        const want = Number(input) || 1;
        isel.innerHTML = "";
        for (let k = 1; k <= n; k++) {
            const on = !act || act.includes(k);
            if (on || k === want) isel.add(new Option(`Input ${k}${on ? "" : " (not active)"}`, String(k)));
        }
        isel.value = String(want);""")

# ---- page_logic_check.js: the main page's lists among the active inputs --------------------------------------------------
edit(C + "page_logic_check.js", """// ---- the cross row, band power, clipped frames, spectrogram slices and pulse rows (framework_plan.md, Section 51) ---""",
     """// ---- the active inputs (framework_plan.md, Sections 145.11 to 145.13) --------------------------------------------------
console.log("the active inputs: the lists and the ticks");
{
    const three = fresh({input: Object.assign({}, baseState.input, {channels: 3}),
                         scope: Object.assign({}, baseState.scope, {channel: 1}),
                         active: {input_device: "Analog", inputs: [1, 3], output_device: "", outputs: []}});
    deliver(JSON.stringify(three));
    const texts = id => [...(elements[id].options || [])].map(o => o.text).join("|");
    check(`the trigger's list: inputs 1 and 3, input 2 in use marked ("${texts("tchan")}")`,
          texts("tchan") === "Channel 1|Channel 2 (not active)|Channel 3" ? 1 : 0, 1, 0);
    check(`the spectrogram's list: the active inputs ("${texts("sg-chan")}")`,
          texts("sg-chan") === "Channel 1|Channel 3" ? 1 : 0, 1, 0);
    check("the scope's ticks: inputs 1 and 3 drawn, input 2 not (1 = yes)",
          run("scopeShows(0) && !scopeShows(1) && scopeShows(2)") ? 1 : 0, 1, 0);
    deliver(JSON.stringify(fresh()));
}

// ---- the cross row, band power, clipped frames, spectrogram slices and pulse rows (framework_plan.md, Section 51) ---""")

# ---- preset.cpp: an item naming an inactive input set, marked, and said in the report (Section 145.13) -----------------
G = "gateway/src/"
edit(G + "preset.cpp", """        if (yyjson_val* x = section("correlation")) load_correlation(x);""",
     """        if (yyjson_val* x = section("correlation")) load_correlation(x);
        note_inactive();  // the items naming an input the active list leaves out (framework_plan.md, Section 145.13)""")
edit(G + "preset.cpp", """    // Each direction's active channels (framework_plan.md, Section 145.13): set for the device open, when it is the
    // device the preset names.""", """    // Every item of the sections loaded that names an input the active list leaves out (framework_plan.md, Section
    // 145.13): set as the preset has it, marked "(not active)" where its page chooses it, and named in the report.
    void note_inactive() {
        const State st;
        yyjson_val* act = st("/active/inputs");
        if (!act || !yyjson_is_arr(act)) return;
        std::set<int64_t> on;
        size_t i, n;
        yyjson_val* v;
        yyjson_arr_foreach(act, i, n, v) { on.insert(inum(v, 0)); }
        auto check = [&](const char* sec, std::vector<std::pair<std::string, yyjson_val*>> items) {
            if (!section(sec)) return;
            std::string said;
            for (const auto& [what, x] : items) {
                if (!x || !is_num(x)) continue;
                const int64_t c = inum(x, -1) + 1;
                if (c >= 1 && !on.count(c)) said += (said.empty() ? "" : ", ") + what + " input " + std::to_string(c);
            }
            if (!said.empty())
                note(sec, said + ": not active; set as the preset has it, and marked (not active) where it is chosen");
        };
        check("scope", {{"the trigger's", st("/scope/channel")}});
        check("spectrogram", {{"the spectrogram's", st("/spectrogram/channel")}});
        if (str(st("/spectrum/cross"), "off") != "off")
            check("spectrum", {{"the cross pair's first", st("/spectrum/pair/0")},
                               {"the cross pair's second", st("/spectrum/pair/1")}});
        std::vector<std::pair<std::string, yyjson_val*>> lk;
        int k = 0;
        yyjson_arr_foreach(st("/lockin/demods"), i, n, v) {
            ++k;
            if (!yyjson_is_true(get(v, "on"))) continue;
            lk.push_back({"demodulator " + std::to_string(k) + "'s", get(v, "a")});
            if (str(get(v, "input")) == "difference")
                lk.push_back({"demodulator " + std::to_string(k) + "'s B", get(v, "b")});
        }
        k = 0;
        yyjson_arr_foreach(st("/lockin/plls"), i, n, v) {
            ++k;
            if (yyjson_is_true(get(v, "on"))) lk.push_back({"PLL " + std::to_string(k) + "'s", get(v, "channel")});
        }
        k = 0;
        yyjson_arr_foreach(st("/lockin/fast"), i, n, v) {
            ++k;
            if (yyjson_is_true(get(v, "on")))
                lk.push_back({"fast demodulator " + std::to_string(k) + "'s", get(v, "input")});
        }
        check("lockin", lk);
        std::vector<std::pair<std::string, yyjson_val*>> mt;
        k = 0;
        yyjson_arr_foreach(st("/meters_layout/panels"), i, n, v) {
            mt.push_back({"meter " + std::to_string(++k) + "'s", get(v, "ch")});
        }
        k = 0;
        yyjson_arr_foreach(st("/meters_layout/trend/traces"), i, n, v) {
            mt.push_back({"trace " + std::to_string(++k) + "'s", get(v, "ch")});
        }
        check("meters", mt);
        check("fra", {{"the response", st("/fra_settings/response")},
                      {"the reference", st("/fra_settings/reference")}});
        check("sweeps", {{"the response", st("/sweep_settings/response")},
                         {"the reference", st("/sweep_settings/reference")}});
        check("impedance", {{"U1's", st("/impedance/cfg/u1")}, {"U2's", st("/impedance/cfg/u2")}});
    }
    // Each direction's active channels (framework_plan.md, Section 145.13): set for the device open, when it is the
    // device the preset names.""")

def apply(root):
    root = Path(root)
    cache = {}
    done = already = 0
    for kind, path, a, b in E:
        if path not in cache:
            raw = (root / path).read_bytes().decode("utf-8")
            cache[path] = [raw.replace("\r\n", "\n"), "\r\n" in raw]
        text = cache[path][0]
        if kind == "edit":
            old, new = a, b
            if old in new:  # an insertion keeps its anchor: made already when the new text is there
                state = "made" if text.count(new) == 1 else "make" if text.count(old) == 1 else "bad"
            else:  # a replacement or a removal: to make while the old text is there
                state = "make" if text.count(old) == 1 else "made" if (not new or text.count(new) >= 1) else "bad"
            if state == "made":
                already += 1
            elif state == "make":
                cache[path][0] = text.replace(old, new)
                done += 1
            else:
                raise SystemExit(f"{path}: the anchor is there {text.count(old)} times: {old[:70]!r}")
        else:
            start, end = a, b
            n = text.count(start)
            if n == 0:
                already += 1
                continue
            if n != 1:
                raise SystemExit(f"{path}: the cut's start is there {n} times: {start[:70]!r}")
            i = text.index(start)
            j = text.find(end, i + len(start))
            if j < 0:
                raise SystemExit(f"{path}: the cut's end is not after its start: {end[:70]!r}")
            cache[path][0] = text[:i] + text[j:]
            done += 1
    for path, (text, crlf) in cache.items():
        (root / path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print(f"{done} edits made, {already} found made already, in {len(cache)} files")


if __name__ == "__main__":
    apply(sys.argv[1])
