"""Usability review 3.4: the generator's open source and tone dialogs follow the gateway's settings at every state
message (keeping a field the user is editing), so an edit never sends back values another page changed; the Files
page's snapshot format boxes follow the gateway at every state, so they show what is saved. Argument: the frontend
folder."""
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


patch("web/generator.js", [
    ('''function loadSource(k) {
    const s = state.sources[k];
    $("d-kind").value = s.kind;
    if (SUB_FIELD[s.kind]) $(SUB_FIELD[s.kind]).value = String(s.sub);
    $("d-freq").value = s.freq; $("d-freq2").value = s.freq2; $("d-level").value = s.level_db;
    $("d-value").value = s.value; $("d-duty").value = s.duty * 100; $("d-phase").value = s.phase_deg;
    $("d-length").value = s.length; $("d-fade").value = s.fade_ms; $("d-repeat").value = s.repeat;
    $("d-period").value = String(s.period); $("d-order").value = s.order; $("d-seed").value = s.seed;
    $("d-ramp").value = s.ramp_ms; $("d-bperiod").value = s.burst_period; $("d-bon").value = s.burst_on;
    $("d-tones").value = s.tones.map(t => t[0]).join(" ");
    showFields("kind", s.kind);
}''',
     '''// The open dialogs follow the gateway at every state message (usability review 3.4): a field keeps the user's value
// while it has focus, and after typing until its change is sent ("edited"), so that an edit here never sends back
// values another page has changed since. Opening a dialog drops the edits of the one before.
function follow(id, value, prop = "value") {
    const el = $(id);
    if (document.activeElement === el || el.dataset.edited) return;
    if (String(el[prop]) !== String(value)) el[prop] = value;
}

const DIALOG_FIELDS = ["d-kind", "d-shape", "d-sweep", "d-dist", "d-colour", "d-phases", "d-freq", "d-freq2", "d-level",
                       "d-value", "d-duty", "d-phase", "d-length", "d-fade", "d-repeat", "d-period", "d-order", "d-seed",
                       "d-ramp", "d-bperiod", "d-bon", "d-tones", "t-freq", "t-level"];

function sentDialog() {
    for (const id of DIALOG_FIELDS) if ($(id)) delete $(id).dataset.edited;
}

function loadSource(k, fresh) {
    const s = state.sources[k];
    if (fresh) sentDialog();
    const kindBefore = $("d-kind").value;
    follow("d-kind", s.kind);
    if (SUB_FIELD[s.kind]) follow(SUB_FIELD[s.kind], String(s.sub));
    follow("d-freq", s.freq); follow("d-freq2", s.freq2); follow("d-level", s.level_db);
    follow("d-value", s.value); follow("d-duty", +(s.duty * 100).toFixed(6)); follow("d-phase", s.phase_deg);
    follow("d-length", s.length); follow("d-fade", s.fade_ms); follow("d-repeat", s.repeat);
    follow("d-period", String(s.period)); follow("d-order", s.order); follow("d-seed", s.seed);
    follow("d-ramp", s.ramp_ms); follow("d-bperiod", s.burst_period); follow("d-bon", s.burst_on);
    follow("d-tones", s.tones.map(t => t[0]).join(" "));
    if (fresh || $("d-kind").value !== kindBefore) showFields("kind", $("d-kind").value);
}'''),
    ('''    if (i === 0) {
        $("t-freq").value = state.tone.requested_freq_hz != null ? state.tone.requested_freq_hz : state.tone.freq_hz;
        $("t-lock-bin").checked = !!state.tone.lock_fft_bin;
        $("t-level").value = state.tone.dbfs;
    } else {
        editing = i - 1;
        loadSource(editing);''',
     '''    if (i === 0) {
        sentDialog();
        followTone();
    } else {
        editing = i - 1;
        loadSource(editing, true);'''),
    ('''function showDialogs() {
    if (!state) return;''',
     '''function followTone() {
    follow("t-freq", state.tone.requested_freq_hz != null ? state.tone.requested_freq_hz : state.tone.freq_hz);
    follow("t-level", state.tone.dbfs);
    follow("t-lock-bin", !!state.tone.lock_fft_bin, "checked");
}

function showDialogs() {
    if (!state) return;
    if (editing !== null && $("src-dialog").open) loadSource(editing, false);
    if ($("tone-dialog").open) followTone();'''),
    ('''    $(id).addEventListener("change", () => { if (dialogOk()) send(dialogMessage()); }));''',
     '''    $(id).addEventListener("change", () => { if (dialogOk()) { send(dialogMessage()); sentDialog(); } }));
for (const id of DIALOG_FIELDS) if ($(id)) $(id).addEventListener("input", () => { $(id).dataset.edited = "1"; });'''),
])

patch("web/files.js", [
    ('''    if (!optsSynced) {
        $("snap-auto").checked = f.autosave;
        $("snap-csv").checked = f.formats.includes("csv");
        $("snap-h5").checked = f.formats.includes("hdf5");
        $("snap-h5").hidden = $("snap-h5-label").hidden = !f.hdf5;  // HDF5 only where the gateway has h5py
        optsSynced = true;
    }''',
     '''    // the boxes show what the gateway saves at every state (usability review 3.4): a change made on another page, or the
    // gateway's falling back to CSV when both are unticked, shows here; a box the user is on keeps its tick
    const keep = el => document.activeElement === el;
    if (!keep($("snap-auto"))) $("snap-auto").checked = f.autosave;
    if (!keep($("snap-csv"))) $("snap-csv").checked = f.formats.includes("csv");
    if (!keep($("snap-h5"))) $("snap-h5").checked = f.formats.includes("hdf5");
    $("snap-h5").hidden = $("snap-h5-label").hidden = !f.hdf5;  // HDF5 only where the gateway has h5py
    optsSynced = true;'''),
])
