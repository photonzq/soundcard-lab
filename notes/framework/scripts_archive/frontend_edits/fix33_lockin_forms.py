"""Usability review 3.3 and 3.5: the Lock-in page's side forms (demodulator, PLL, fast demodulator, controller) follow
the gateway's settings at every state message, keep a field the user is editing or has changed but not set, and say
"not applied: press Set" while such edits are pending; the selectors mark the ones that are on; Enter in a field
presses its panel's Set; a demodulator set before the gateway started shows the engine's frequency and filter, never
the gateway's defaults in their place. Argument: the frontend folder."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("web/lockin.html", [
    ('''                <button id="li-auto">Auto phase</button><button id="li-reset">Restart</button></div>''',
     '''                <button id="li-auto">Auto phase</button><button id="li-reset">Restart</button>
                <span id="li-pending" class="small status-warning"></span></div>'''),
    ('''                <div class="buttons"><button id="li-f-set">Set</button><button id="li-f-off">Off</button></div>''',
     '''                <div class="buttons"><button id="li-f-set">Set</button><button id="li-f-off">Off</button>
                    <span id="li-f-pending" class="small status-warning"></span></div>'''),
    ('''                <div class="buttons"><button id="li-c-set">Set</button><button id="li-c-off">Off</button></div>''',
     '''                <div class="buttons"><button id="li-c-set">Set</button><button id="li-c-off">Off</button>
                    <span id="li-c-pending" class="small status-warning"></span></div>'''),
    ('''            <div class="buttons"><button id="li-pset">Start</button><button id="li-poff">Stop</button></div>''',
     '''            <div class="buttons"><button id="li-pset">Start</button><button id="li-poff">Stop</button>
                <span id="li-p-pending" class="small status-warning"></span></div>'''),
])

FORMS = '''// ---- the side forms follow the gateway (usability review 3.3) ----------------------------------------------------
// Each form shows the gateway's settings of the selected demodulator, PLL, fast demodulator or the controller at every
// state message; a field keeps the user's value while it has focus, and after a change until the panel's Set sends
// it ("edited"); while such edits are pending the panel says so beside its Set. Choosing another number drops the
// edits of the one before.
const FORMS = {
    demod: {fields: ["li-input", "li-a", "li-b", "li-ref", "li-refn", "li-freq", "li-harm", "li-phase", "li-poles",
                     "li-tau", "li-periods", "li-ratio"], pending: "li-pending", set: "li-set"},
    pll: {fields: ["li-pch", "li-pf", "li-pbw", "li-plock", "li-pmin"], pending: "li-p-pending", set: "li-pset"},
    fast: {fields: ["li-f-in", "li-f-ref", "li-f-tone", "li-f-freq", "li-f-harm", "li-f-phase", "li-f-poles",
                    "li-f-tau"], pending: "li-f-pending", set: "li-f-set"},
    ctl: {fields: ["li-c-demod", "li-c-q", "li-c-act", "li-c-tone", "li-c-sp", "li-c-kp", "li-c-ki", "li-c-min",
                   "li-c-max", "li-c-slew"], pending: "li-c-pending", set: "li-c-set"},
};

function follow(id, value) {
    const el = $(id);
    if (document.activeElement === el || el.dataset.edited) return;
    if (String(el.value) !== String(value)) el.value = value;
}

function clearEdits(form) {
    for (const id of FORMS[form].fields) delete $(id).dataset.edited;
    showPending(form);
}

function showPending(form) {
    const f = FORMS[form];
    $(f.pending).textContent = f.fields.some(id => $(id).dataset.edited) ? "not applied: press Set" : "";
}

for (const [form, f] of Object.entries(FORMS))
    for (const id of f.fields) {
        $(id).addEventListener("input", () => { $(id).dataset.edited = "1"; showPending(form); });
        $(id).addEventListener("change", () => { $(id).dataset.edited = "1"; showPending(form); });
        $(id).addEventListener("keydown", e => {  // Enter in a field presses the panel's Set
            if (e.key === "Enter") { e.preventDefault(); $(f.set).click(); }
        });
    }

// The selectors say which numbers are on: "3 (on)".
function markOn() {
    const opt = (sel, j, on) => { const o = $(sel).options[j]; if (o) o.text = `${j + 1}${on ? " (on)" : ""}`; };
    cfg.demods.forEach((d, j) => opt("li-demod", j, d.on));
    cfg.plls.forEach((p, j) => opt("li-pll", j, p.on));
    if (cfg.fast) cfg.fast.forEach((f, j) => opt("li-f-n", j, f.on));
}

function loadDemod(j, fresh) {'''

patch("web/lockin.js", [
    ('''function loadDemod(j) {''', FORMS),
    ('''    if (!cfg) return;
    if (engineOnly(j)) {  // fill what the snapshot holds; the rest stays as the gateway has it
        const e = snap.demods[j];
        $("li-freq").value = e.ref_hz; $("li-harm").value = 1;
        if (e.poles > 0) { $("li-poles").value = e.poles; $("li-tau").value = e.tau; }
        else { $("li-poles").value = 0; }
        $("li-msg").textContent = `Demodulator ${j + 1} was set before this gateway started. Its reference frequency ` +
            `(${g(e.ref_hz, 8)} Hz, shown as harmonic 1), filter and time constant come from the engine; its input, ` +
            "reference kind, harmonic and phase are not known here. Check them before Set.";
    }
    const d = cfg.demods[j];
    $("li-input").value = d.input; $("li-a").value = d.a + 1; $("li-b").value = d.b + 1;
    $("li-ref").value = d.ref; $("li-refn").value = d.ref_index + 1; $("li-freq").value = d.freq_hz;
    $("li-harm").value = d.harmonic; $("li-phase").value = +d.phase_deg.toFixed(3); $("li-poles").value = d.poles;
    $("li-tau").value = d.tau; $("li-periods").value = Math.max(1, d.periods); $("li-ratio").value = d.ratio_to;
    loaded = j;
    lastPhase = d.phase_deg;
    fields();
}''',
     '''    if (!cfg) return;
    if (fresh) clearEdits("demod");
    const d = cfg.demods[j];
    follow("li-input", d.input); follow("li-a", d.a + 1); follow("li-b", d.b + 1);
    follow("li-ref", d.ref); follow("li-refn", d.ref_index + 1);
    follow("li-phase", +d.phase_deg.toFixed(3)); follow("li-periods", Math.max(1, d.periods));
    follow("li-ratio", d.ratio_to);
    if (engineOnly(j)) {
        // set before this gateway started: the frequency and the filter come from the engine (usability review 3.5),
        // never the gateway's defaults in their place; the input, reference kind and phase are not known here
        const e = snap.demods[j];
        follow("li-freq", e.ref_hz); follow("li-harm", 1);
        follow("li-poles", e.poles > 0 ? e.poles : 0);
        if (e.poles > 0) follow("li-tau", e.tau);
        $("li-msg").textContent = `Demodulator ${j + 1} was set before this gateway started. Its reference frequency ` +
            `(${g(e.ref_hz, 8)} Hz, shown as harmonic 1), filter and time constant come from the engine; its input, ` +
            "reference kind, harmonic and phase are not known here. Check them before Set.";
    } else {
        follow("li-freq", d.freq_hz); follow("li-harm", d.harmonic); follow("li-poles", d.poles); follow("li-tau", d.tau);
    }
    loaded = j;
    lastPhase = d.phase_deg;
    fields();
}'''),
    ('''function loadPll(p) {
    if (!cfg) return;
    const q = cfg.plls[p];
    $("li-pch").value = q.channel + 1; $("li-pf").value = q.f_start; $("li-pbw").value = q.bandwidth;
    $("li-plock").value = q.lock_limit; $("li-pmin").value = q.min_amplitude;
    pllLoaded = p;
}''',
     '''function loadPll(p, fresh) {
    if (!cfg) return;
    if (fresh) clearEdits("pll");
    const q = cfg.plls[p];
    follow("li-pch", q.channel + 1); follow("li-pf", q.f_start); follow("li-pbw", q.bandwidth);
    follow("li-plock", q.lock_limit); follow("li-pmin", q.min_amplitude);
    pllLoaded = p;
}'''),
    ('''function loadFast(j) {
    if (!cfg || !cfg.fast) return;
    const f = cfg.fast[j];
    $("li-f-in").value = f.input + 1; $("li-f-ref").value = f.ref; $("li-f-tone").value = f.tone + 1;
    $("li-f-freq").value = f.freq_hz; $("li-f-harm").value = f.harmonic; $("li-f-phase").value = f.phase_deg;
    $("li-f-poles").value = f.poles; $("li-f-tau").value = f.tau;
    fbLoaded = j;
    fbFields();
}''',
     '''function loadFast(j, fresh) {
    if (!cfg || !cfg.fast) return;
    if (fresh) clearEdits("fast");
    const f = cfg.fast[j];
    follow("li-f-in", f.input + 1); follow("li-f-ref", f.ref); follow("li-f-tone", f.tone + 1);
    follow("li-f-freq", f.freq_hz); follow("li-f-harm", f.harmonic); follow("li-f-phase", f.phase_deg);
    follow("li-f-poles", f.poles); follow("li-f-tau", f.tau);
    fbLoaded = j;
    fbFields();
}'''),
    ('''function loadCtl() {
    if (!cfg || !cfg.ctl) return;
    const c = cfg.ctl;
    $("li-c-demod").value = c.demod; $("li-c-q").value = c.quantity; $("li-c-act").value = c.actuator;
    $("li-c-tone").value = c.tone + 1; $("li-c-sp").value = c.setpoint; $("li-c-kp").value = c.kp;
    $("li-c-ki").value = c.ki; $("li-c-min").value = c.out_min; $("li-c-max").value = c.out_max;
    $("li-c-slew").value = c.slew;
    ctlLoaded = true;
    fbFields();
}''',
     '''function loadCtl() {
    if (!cfg || !cfg.ctl) return;
    const c = cfg.ctl;
    follow("li-c-demod", c.demod); follow("li-c-q", c.quantity); follow("li-c-act", c.actuator);
    follow("li-c-tone", c.tone + 1); follow("li-c-sp", c.setpoint); follow("li-c-kp", c.kp);
    follow("li-c-ki", c.ki); follow("li-c-min", c.out_min); follow("li-c-max", c.out_max);
    follow("li-c-slew", c.slew);
    ctlLoaded = true;
    fbFields();
}'''),
    # the state handler: follow every time
    ('''    if (loaded < 0 || cfg.demods[j].phase_deg !== lastPhase) loadDemod(j);  // the first state, or after auto-phase
    if (pllLoaded < 0) loadPll(pllIndex());''',
     '''    loadDemod(j, loaded !== j);  // every state: fields not being edited follow the gateway (usability review 3.3)
    loadPll(pllIndex(), pllLoaded !== pllIndex());
    markOn();
    for (const form of Object.keys(FORMS)) showPending(form);'''),
    ('''    if (fbLoaded < 0) loadFast(fbIndex());
    if (!ctlLoaded) loadCtl();''',
     '''    loadFast(fbIndex(), fbLoaded !== fbIndex());
    loadCtl();'''),
    # sending clears the edits it carries; changing the number drops the previous one's
    ('''$("li-set").addEventListener("click", () => sendDemod("set", {settings: settings()}));''',
     '''$("li-set").addEventListener("click", () => {
    if (!fieldNote("li-msg", badFields(["li-a", "li-b", "li-refn", "li-freq", "li-harm", "li-phase", "li-tau",
                                        "li-periods"]))) return;
    sendDemod("set", {settings: settings()});
    clearEdits("demod");
});'''),
    ('''$("li-pll").addEventListener("change", () => loadPll(pllIndex()));''',
     '''$("li-pll").addEventListener("change", () => loadPll(pllIndex(), true));
$("li-pset").addEventListener("click", () => clearEdits("pll"));'''),
    ('''$("li-f-n").addEventListener("change", () => loadFast(fbIndex()));''',
     '''$("li-f-n").addEventListener("change", () => loadFast(fbIndex(), true));
$("li-f-set").addEventListener("click", () => { if (!$("li-f-msg").className.includes("status-error")) clearEdits("fast"); });
$("li-c-set").addEventListener("click", () => { if (!$("li-c-msg").className.includes("status-error")) clearEdits("ctl"); });'''),
    ('''$("li-demod").addEventListener("change", () => { loadDemod(demodIndex()); if (cfg) showReplies(); });''',
     '''$("li-demod").addEventListener("change", () => { loadDemod(demodIndex(), true); if (cfg) showReplies(); });'''),
    ('''function actuatorLimits() {
    const [lo, hi, min, max] = ACT_LIMITS[$("li-c-act").value];
    for (const id of ["li-c-min", "li-c-max"]) { $(id).min = min; $(id).max = max; }
    $("li-c-min").value = +lo.toFixed(4);
    $("li-c-max").value = +hi.toFixed(4);
}''',
     '''function actuatorLimits() {
    const [lo, hi, min, max] = ACT_LIMITS[$("li-c-act").value];
    for (const id of ["li-c-min", "li-c-max"]) { $(id).min = min; $(id).max = max; $(id).dataset.edited = "1"; }
    $("li-c-min").value = +lo.toFixed(4);
    $("li-c-max").value = +hi.toFixed(4);
    showPending("ctl");
}'''),
    # the reconnect no longer forces a reload over unsent edits
    ('''        loaded = pllLoaded = -1;
        send({type: "views", scope: false, spectrum: false, spectrogram: false, lockin: true});''',
     '''        send({type: "views", scope: false, spectrum: false, spectrogram: false, lockin: true});'''),
])
