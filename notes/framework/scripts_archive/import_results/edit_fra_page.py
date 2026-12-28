"""The FRA page's half of the import (plan Section 169; interfaces.md, Section 30.6): fra_import.js loaded after
fra_history.js, the button Import... first in the Measurements panel's row with its file input, a section Import... in
the panel's information that documents the layouts read, and in fra.js the import itself (the file read by
FraImport.parse, added with FraHistory.addOwn, a file without a phase completed with the gateway's minimum phase), its
note on the line under the buttons until the next action in the list, the list's text and the result line of an
imported entry, and Save's file name without "-gated" for it. Exact replacements found once; CRLF kept.

    python edit_fra_page.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

WEB = Path(sys.argv[1]) / "frontend" / "web"
NB = "\u00a0"

ITEMS = [
    "Import… adds a response from a file to the list as a measurement of its own, named by the file and marked "
    "imported: it is drawn, overlaid, marked Ref, normalized, saved, fitted and given a time response as a measurement "
    "is, drawn as a line. It holds the gain and the phase of one response: no harmonics, no coherence, no impulse, and "
    "an SNR only where the file has one.",
    "It reads an FRD file (a line per frequency: the frequency in Hz, the gain in dB and the phase in degrees); this "
    "page's own CSV files of Save and Save norm., whose header picks the columns frequency_hz, the gain (gain_db, "
    "relative_gain_db, h1_db or gain_db_re_ref), the phase (phase_deg, relative_phase_deg, h1_phase_deg or "
    "phase_deg_re_ref) and snr_db; and any CSV or text file whose columns are the frequency in Hz, the gain in dB and, "
    "where there is a third, the phase in degrees, further columns left out.",
    "The fields are separated by semicolons, by commas (an empty field a value missing) or by spaces and tabs, with a "
    "decimal point: a decimal comma is refused. Lines starting with #, * or ; are comments, and a header line that "
    "does not name frequency_hz is skipped. A point needs a frequency above 0" + NB + "Hz and a gain; one without a "
    "gain is left out, and so is one without a phase where others have one. The points are sorted by frequency, a "
    "frequency repeated is kept once, and a file holds 2 to 200" + NB + "000 points.",
    "The dB are taken as a gain, as written: a file of dB SPL becomes a gain of so many dB. The phase is unwrapped "
    "along the frequency. A file without a phase gets the minimum phase of its gain, which the gateway computes, and "
    "the measurement says so; that needs the gateway connected.",
    "The time response of an imported response uses the input's sample rate, or 48" + NB + "kHz without one.",
]
SECTION = '<span class="info-head">Import…</span>' + "".join(
    f'<span class="info-item">\u2022 {t}</span>' for t in ITEMS)

HTML = [
    ('<script src="/static/fra_history.js"></script>\n',
     '<script src="/static/fra_history.js"></script>\n<script src="/static/fra_import.js"></script>\n'),
    ("""            <div class="buttons fra-history-buttons">
                <button id="fra-hist-del" """,
     """            <div class="buttons fra-history-buttons">
                <button id="fra-hist-import" type="button" title="Adds a response from an FRD, CSV or text file to the list">Import…</button>
                <input id="fra-hist-import-file" type="file" accept=".frd,.csv,.txt,.dat,text/csv,text/plain" hidden>
                <button id="fra-hist-del" """),
    ("range in the caution colour.</span></span></h2>",
     "range in the caution colour.</span>" + SECTION + "</span></h2>"),
]

JS = [
    # the note of an import
    ("""let deletedNote = null;  // what the list's Delete took with a measurement, its fits (Section 146.5), until the next action
""",
     """let deletedNote = null;  // what the list's Delete took with a measurement, its fits (Section 146.5), until the next action
// what Import… did or why it did not (framework_plan.md, Section 169), {text, error}, until the next action in the list
let importNote = null;
"""),
    ("""    put(el("history-note"), "textContent", refused ? refused.text : deletedNote ? deletedNote : note);
    put(el("history-note"), "title", refused ? refused.title : deletedNote ? deletedNote : tip);
    put(el("history-note"), "className", "small msg-line" + ((short && !deletedNote) || refused ? " status-warning" : ""));""",
     """    // then what Import… did or why it did not (Section 169), its refusal in the error colour
    const said = deletedNote || importNote?.text;
    put(el("history-note"), "textContent", refused ? refused.text : said ? said : note);
    put(el("history-note"), "title", refused ? refused.title : said ? said : tip);
    put(el("history-note"), "className", "small msg-line" + (refused || (short && !said) ? " status-warning" :
        !refused && !deletedNote && importNote?.error ? " status-error" : ""));"""),
    # the list's text
    ("""    const how = r.stored_only ? "stored" : r.method === "impulse" ? "impulse" : "stepped";""",
     """    if (r.imported) return `#${entry.no} imported · ${r.imported.name} · ${time}`;  // a file (Section 169)
    const how = r.stored_only ? "stored" : r.method === "impulse" ? "impulse" : "stepped";"""),
    # the result line
    ("""    if (data && data.stored_only) {
        info = "Measurement " + picked.no + " · kept by Store before the history: gain and phase of H1 only";""",
     """    if (data && data.imported) {  // a file (Section 169): its name and format, and whether its phase is computed
        const im = data.imported;
        info = `Measurement ${picked.no} · imported from ${im.name} (${im.format}): ${im.points} points, gain and ` +
            (im.min_phase ? "the minimum phase of its gain" : "phase") +
            (Array.isArray(data.snr_db) ? ", with its SNR" : "");
    } else if (data && data.stored_only) {
        info = "Measurement " + picked.no + " · kept by Store before the history: gain and phase of H1 only";"""),
    # Save's file name
    ("""    downloadFile(url, "fra-" + no + (result.partial ? "-partial" : "") + (swept ? "-gated.csv" : ".csv"));""",
     """    downloadFile(url, "fra-" + no + (result.partial ? "-partial" : "") +
        (swept && !result.imported ? "-gated.csv" : ".csv"));"""),
    # any other action ends the notes
    ("""for (const id of ["hist-del", "hist-ref", "hist-save", "hist-save-rel", "hist-save-m", "hist-save-py", "hist-fit",
                  "history-list"])
    el(id).addEventListener("click", () => {
        if (!normRefused && !deletedNote) return;
        normRefused = deletedNote = null;
        renderHistory();
    }, true);""",
     """for (const id of ["hist-del", "hist-ref", "hist-save", "hist-save-rel", "hist-save-m", "hist-save-py", "hist-fit",
                  "history-list", "hist-import"])
    el(id).addEventListener("click", () => {
        if (!normRefused && !deletedNote && !importNote) return;
        normRefused = deletedNote = importNote = null;
        renderHistory();
    }, true);
// Import… (framework_plan.md, Section 169; interfaces.md, Section 30.6): a response read from a file (fra_import.js)
// becomes an entry of the list, shown and picked last; a file without a phase waits for the gateway's minimum phase of
// its gain (action min_phase, its id "import:" and a number), which onMinPhaseReply hands to finishImport.
const importPending = new Map();  // id -> {p, name}
let importSeq = 0;
function addImported(p, name, deg, minPhase) {
    const r = FraImport.result(p, name, deg, minPhase);
    const entry = FraHistory.addOwn(`import:${Date.now()}:${++importSeq}`, Date.now(), r, false, true);
    const left = p.skipped ? `, ${p.skipped} point${p.skipped === 1 ? "" : "s"} left out` : "";
    importNote = {text: entry ? `Imported ${name} as #${entry.no}: ${p.f.length} points, ${shortHz(p.f[0])} to ` +
        `${shortHz(p.f[p.f.length - 1])}${minPhase ? ", the phase its minimum phase" : ""}${left}` :
        `Not imported: ${name}: the list did not take it`, error: !entry};
    renderHistory();
}
function finishImport(m) {
    const job = importPending.get(m.id);
    importPending.delete(m.id);
    if (!job) return;
    const deg = Array.isArray(m.min_phase_deg) ? m.min_phase_deg.map(v => (Number.isFinite(v) ? v : NaN)) : [];
    if (!m.ok || deg.length !== job.p.f.length || !deg.every(Number.isFinite)) {
        importNote = {text: `Not imported: ${job.name}: its minimum phase could not be computed` +
            (m.error ? ` (${m.error})` : ""), error: true};
        renderHistory();
        return;
    }
    addImported(job.p, job.name, deg, true);
}
el("hist-import").addEventListener("click", () => el("hist-import-file").click());
el("hist-import-file").addEventListener("change", async () => {
    const file = el("hist-import-file").files && el("hist-import-file").files[0];
    el("hist-import-file").value = "";  // the same file again is a change
    if (!file) return;
    let text;
    try {
        text = await file.text();
    } catch (e) {
        importNote = {text: `Not imported: ${file.name} could not be read`, error: true};
        renderHistory();
        return;
    }
    const p = FraImport.parse(text, file.name);
    if (!p.ok) {
        importNote = {text: `Not imported: ${file.name}: ${p.error}`, error: true};
    } else if (p.deg) {
        addImported(p, file.name, p.deg, false);
        return;
    } else if (socket?.readyState !== WebSocket.OPEN) {
        importNote = {text: `Not imported: ${file.name} has no phase, and the gateway that computes its minimum ` +
            "phase is not connected", error: true};
    } else {
        const id = `import:${++importSeq}`;
        importPending.set(id, {p, name: file.name});
        socket.send(JSON.stringify({type: "fra", action: "min_phase", id, f: p.f, mag_db: p.db}));
        importNote = {text: `Importing ${file.name}: computing the minimum phase of its gain…`, error: false};
    }
    renderHistory();
});"""),
    # the gateway's reply
    ("""function onMinPhaseReply(m) {
    if (!m || typeof m.id !== "string") return;
""",
     """function onMinPhaseReply(m) {
    if (!m || typeof m.id !== "string") return;
    if (m.id.startsWith("import:")) { finishImport(m); return; }  // an imported file's phase (Section 169)
"""),
]


def apply(path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path.name)


apply(WEB / "fra.html", HTML)
apply(WEB / "fra.js", JS)
