"""Usability review 1.6: the main page's tone and source fields, and their output boxes, follow the gateway's state at
every state message, so that a click here never sends back values another page has since changed; a field keeps the
user's value while focused or edited and not yet sent. Argument: the frontend folder."""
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


patch("web/app.js", [
    # helpers
    ('''function maskOf(boxId) {''',
     '''// ---- fields shared with other pages: the tone and the sources (interfaces.md, Section 8.1) ----------------------
// They follow the gateway's state at every state message, so that a click here never sends back values another page
// has changed since. A field keeps the user's value while it has focus, and after the user changed it until a message
// carries it ("edited").
const TONE_FIELDS = ["freq", "level"];
const SOURCE_FIELDS = ["src-kind", "src-shape", "src-sweep", "src-dist", "src-colour", "src-phases", "src-freq",
                       "src-freq2", "src-level", "src-value", "src-duty", "src-phase", "src-length", "src-fade",
                       "src-repeat", "src-period", "src-order", "src-seed", "src-ramp", "src-bperiod", "src-bon",
                       "src-tones"];
const SUB_FIELD = {wave: "src-shape", sweep: "src-sweep", white: "src-dist", periodic: "src-colour",
                   multitone: "src-phases"};

function sentEdits(ids) {
    for (const id of ids) delete $(id).dataset.edited;
}

function follow(id, value, prop = "value") {
    const el = $(id);
    if (document.activeElement === el || el.dataset.edited) return;
    if (String(el[prop]) !== String(value)) el[prop] = value;
}

// Output boxes from a channel mask; 0 means every output, as the engine reads it.
function followMask(boxId, mask) {
    const box = $(boxId);
    if (box.dataset.edited || box.contains(document.activeElement)) return;
    box.querySelectorAll("input").forEach((cb, i) => { cb.checked = mask === 0 || ((mask >> i) & 1) === 1; });
}

function followTone(t) {
    follow("freq", t.requested_freq_hz != null ? t.requested_freq_hz : t.freq_hz);
    follow("level", t.dbfs);
    follow("tone-lock-bin", !!t.lock_fft_bin, "checked");
    followMask("outs", t.channels || 0);
}

// The source fields from the gateway's record of source number k; `fresh` (another source number chosen, or the first
// state) drops the user's unsent edits first.
function followSource(k, fresh) {
    if (!state || !state.sources) return;
    const s = state.sources[k];
    if (fresh) { sentEdits(SOURCE_FIELDS); delete $("src-outs").dataset.edited; }
    const kindBefore = $("src-kind").value;
    follow("src-kind", s.kind);
    const sub = SUB_FIELD[s.kind];
    if (sub) follow(sub, String(s.sub));
    follow("src-freq", s.freq); follow("src-freq2", s.freq2); follow("src-level", s.level_db);
    follow("src-value", s.value); follow("src-duty", +(s.duty * 100).toFixed(6)); follow("src-phase", s.phase_deg);
    follow("src-length", s.length); follow("src-fade", s.fade_ms); follow("src-repeat", s.repeat);
    follow("src-period", String(s.period)); follow("src-order", s.order); follow("src-seed", s.seed);
    follow("src-ramp", s.ramp_ms); follow("src-bperiod", s.burst_period); follow("src-bon", s.burst_on);
    follow("src-tones", s.tones.map(t => t[0]).join(" "));
    followMask("src-outs", s.channels || 0);
    if (fresh || $("src-kind").value !== kindBefore) showFields("kind", $("src-kind").value);
}

function maskOf(boxId) {'''),
    # sending clears the edits it carries
    ('''    send({type: "tone", on: on, freq_hz: parseFloat($("freq").value), dbfs: parseFloat($("level").value),
          channels: mask, lock_fft_bin: $("tone-lock-bin").checked});''',
     '''    send({type: "tone", on: on, freq_hz: parseFloat($("freq").value), dbfs: parseFloat($("level").value),
          channels: mask, lock_fft_bin: $("tone-lock-bin").checked});
    sentEdits(TONE_FIELDS);
    delete $("outs").dataset.edited;'''),
    ('''    m.on = true;
    send(m);
}''',
     '''    m.on = true;
    send(m);
    sentEdits(SOURCE_FIELDS);
    delete $("src-outs").dataset.edited;
}'''),
    # the old one-time loads give way to following
    ('''// Fill the source fields from the gateway's record of a source number.
function loadSource(k) {
    if (!state || !state.sources) return;
    const s = state.sources[k];
    $("src-kind").value = s.kind;
    const sub = {wave: "src-shape", sweep: "src-sweep", white: "src-dist", periodic: "src-colour", multitone: "src-phases"}[s.kind];
    if (sub) $(sub).value = String(s.sub);
    $("src-freq").value = s.freq; $("src-freq2").value = s.freq2; $("src-level").value = s.level_db;
    $("src-value").value = s.value; $("src-duty").value = s.duty * 100; $("src-phase").value = s.phase_deg;
    $("src-length").value = s.length; $("src-fade").value = s.fade_ms; $("src-repeat").value = s.repeat;
    $("src-period").value = String(s.period); $("src-order").value = s.order; $("src-seed").value = s.seed;
    $("src-ramp").value = s.ramp_ms; $("src-bperiod").value = s.burst_period; $("src-bon").value = s.burst_on;
    $("src-tones").value = s.tones.map(t => t[0]).join(" ");
    showFields("kind", s.kind);
}
''', ''),
    ('''        loadSource(parseInt($("src-slot").value, 10));
''', ''),
    ('''        $("freq").value = m.tone.requested_freq_hz != null ? m.tone.requested_freq_hz : m.tone.freq_hz;
        $("tone-lock-bin").checked = !!m.tone.lock_fft_bin;
        $("level").value = m.tone.dbfs;
        $("run").textContent''',
     '''        $("run").textContent'''),
    ('''    setOutputs(m.output ? m.output.channels : 0);
    setSourceOutputs(m.output ? m.output.channels : 0);
    const k = parseInt($("src-slot").value, 10);''',
     '''    setOutputs(m.output ? m.output.channels : 0);
    setSourceOutputs(m.output ? m.output.channels : 0);
    const k = parseInt($("src-slot").value, 10);
    followTone(m.tone);
    followSource(k, !sourcesFollowed);
    sourcesFollowed = true;'''),
    ('''    const t = m.tone;
    $("tone-lock-bin").checked = !!t.lock_fft_bin;''',
     '''    const t = m.tone;'''),
    ('''$("src-slot").addEventListener("change", () => loadSource(parseInt($("src-slot").value, 10)));''',
     '''$("src-slot").addEventListener("change", () => followSource(parseInt($("src-slot").value, 10), true));
// a field the user changes keeps its value until a message carries it (followTone, followSource)
for (const id of [...TONE_FIELDS, ...SOURCE_FIELDS]) $(id).addEventListener("input", () => { $(id).dataset.edited = "1"; });
for (const id of ["outs", "src-outs"]) $(id).addEventListener("change", () => { $(id).dataset.edited = "1"; });'''),
    ('''$("src-burst").addEventListener("click", () => send(Object.assign(sourceMessage(), {burst: true})));''',
     '''$("src-burst").addEventListener("click", () => {
    send(Object.assign(sourceMessage(), {burst: true}));
    sentEdits(["src-bperiod", "src-bon"]);
});'''),
])
