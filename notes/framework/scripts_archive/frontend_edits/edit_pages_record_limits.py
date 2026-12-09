"""files.js: an HDF5 link per finished stream beside its WAV link. record.js: the size limit, the export format and the
estimate line of the Record panel."""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1]) / "frontend" / "web"


def edit(name, pairs):
    p = ROOT / name
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        assert s.count(old) == 1, (name, old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(name, "edited")


edit("files.js", [
    ('''function showExports() {''', '''// A recording's HDF5 file (the samples, the block records and the sidecar in one file): a plain download once it
// exists, otherwise the gateway writes it first.
function h5Link(s) {
    if (!listing || !listing.hdf5) return "";
    const href = `/api/h5/${s.sidecar}`;
    if (s.h5) return " " + link(href, "HDF5");
    const file = s.sidecar.replace(/\\.json$/, ".h5");
    return ` <a href="${esc(href)}" download title="${esc(`Writes ${file} into the data folder first, then downloads it; ` +
           "a long recording takes a while")}">Export as HDF5</a>`;
}

function showExports() {'''),
    ('''            return `<div>${esc(t)}${ended ? " " + wavLink(r.name, s) : ""}</div>`;''',
     '''            return `<div>${esc(t)}${ended ? " " + wavLink(r.name, s) + h5Link(s) : ""}</div>`;'''),
])

edit("record.js", [
    ('''                <label for="rec-pre">Start in the past (s)</label>''',
     '''                <label for="rec-limit">Size limit</label>
                <select id="rec-limit">
                    <option value="none" selected>None</option>
                    <option value="size">Stop at a size</option>
                </select>
                <label for="rec-limit-gb" data-reclimit="size">Stop at (GB)</label>
                <input id="rec-limit-gb" data-reclimit="size" type="number" min="0.001" step="any" value="1">
                <label for="rec-export">When it ends, also save as</label>
                <select id="rec-export">
                    <option value="none" selected>Nothing more (32-bit float samples and sidecar)</option>
                    <option value="wav">WAV, 32-bit float (RF64 past 4 GB)</option>
                    <option value="h5">HDF5 (samples, block records, sidecar)</option>
                </select>
                <label for="rec-pre">Start in the past (s)</label>'''),
    ('''        <div class="buttons"><button id="rec-start">Record</button></div>''',
     '''        <p id="rec-est" class="small"></p>
        <div class="buttons"><button id="rec-start">Record</button></div>'''),
    ('''    const STREAM_NAMES = {"input": "input", "output": "output", "input,output": "input and output"};''',
     '''    const STREAM_NAMES = {"input": "input", "output": "output", "input,output": "input and output"};
    const EXPORT_NAMES = {wav: "WAV", h5: "HDF5"};
    // Sizes in decimal units (1 GB = 10^9 bytes), durations in h, min and s.
    const bytes = b => b >= 1e9 ? `${(b / 1e9).toFixed(2)} GB` : b >= 1e6 ? `${(b / 1e6).toFixed(1)} MB` :
                       `${Math.round(b / 1e3)} kB`;
    const dur = s => s >= 3600 ? `${(s / 3600).toFixed(1)} h` : s >= 60 ? `${Math.floor(s / 60)} min ${Math.round(s % 60)} s` :
                     `${s.toFixed(1)} s`;'''),
    ('''        return {type: "record", streams: $r("rec-streams").value,
                seconds: $r("rec-length").value === "time" && isFinite(sec) && sec > 0 ? sec : null,
                pre: isFinite(pre) && pre > 0 ? pre : 0, dir: $r("rec-dir").value};''',
     '''        const gb = parseFloat($r("rec-limit-gb").value);
        return {type: "record", streams: $r("rec-streams").value,
                seconds: $r("rec-length").value === "time" && isFinite(sec) && sec > 0 ? sec : null,
                pre: isFinite(pre) && pre > 0 ? pre : 0, dir: $r("rec-dir").value,
                limit_gb: $r("rec-limit").value === "size" && isFinite(gb) && gb > 0 ? gb : null,
                export: $r("rec-export").value};'''),
    ('''        root.querySelectorAll("[data-reclen]").forEach(el => { el.hidden = !timed; });
        const s = settings();
        let t = `Recording: ${STREAM_NAMES[s.streams]}, ` + (s.seconds ? `${s.seconds} s` : "until stopped");''',
     '''        root.querySelectorAll("[data-reclen]").forEach(el => { el.hidden = !timed; });
        const sized = $r("rec-limit").value === "size";
        root.querySelectorAll("[data-reclimit]").forEach(el => { el.hidden = !sized; });
        const s = settings();
        let t = `Recording: ${STREAM_NAMES[s.streams]}, ` + (s.seconds ? `${s.seconds} s` : "until stopped");
        if (s.limit_gb) t += `, at most ${s.limit_gb} GB`;
        if (s.export !== "none") t += `, then ${EXPORT_NAMES[s.export]}`;'''),
    ('''    function showRecord(rec) {
        rstate = rec;''', '''    // What a recording started now would take, from the gateway's estimate (interfaces.md, Section 15.5).
    function showEstimate(rec) {
        const e = rec.estimate, out = $r("rec-est");
        if (!e) { out.textContent = ""; return; }
        let t;
        if (!e.bytes_per_s) {
            t = "Size: not known until every stream chosen is open in the engine.";
        } else {
            const rate = `${bytes(e.bytes_per_s)}/s`;
            t = e.seconds ? `About ${bytes(e.bytes)} for ${dur(e.seconds)} (${rate})` :
                `About ${bytes(e.bytes_per_s * 3600)} per hour (${rate})`;
            if (e.limit_seconds && (!rec.settings.seconds || e.limit_seconds < rec.settings.seconds))
                t += `; the size limit stops it after ${dur(e.limit_seconds)}`;
            if (rec.settings.export !== "none") t += `; the ${EXPORT_NAMES[rec.settings.export]} file needs about the same again`;
        }
        if (e.free_bytes !== null && e.free_bytes !== undefined) {
            t += `. ${bytes(e.free_bytes)} free on the folder's disk`;
            if (e.free_seconds) t += `, room for about ${dur(e.free_seconds)}`;
        }
        out.textContent = t + ".";
        const tooBig = e.bytes && e.free_bytes !== null && e.bytes * (rec.settings.export !== "none" ? 2 : 1) > e.free_bytes;
        out.className = "small" + (tooBig ? " status-warning" : "");
    }

    function showRecord(rec) {
        rstate = rec;'''),
    ('''            $r("rec-pre").value = c.pre;
            $r("rec-dir").value = c.dir;''', '''            $r("rec-pre").value = c.pre;
            $r("rec-dir").value = c.dir;
            $r("rec-limit").value = c.limit_gb ? "size" : "none";
            if (c.limit_gb) $r("rec-limit-gb").value = c.limit_gb;
            $r("rec-export").value = c.export || "none";
            const h5 = $r("rec-export").querySelector('option[value="h5"]');
            if (h5) h5.hidden = !rec.hdf5;  // HDF5 only where the gateway has h5py'''),
    ('''        showRunning(rec.running, rec.starting || []);''', '''        showEstimate(rec);
        showRunning(rec.running, rec.starting || []);'''),
    ('''    ["rec-streams", "rec-seconds", "rec-pre", "rec-dir"].forEach(id =>''',
     '''    ["rec-streams", "rec-seconds", "rec-pre", "rec-dir", "rec-limit", "rec-limit-gb", "rec-export"].forEach(id =>'''),
])
