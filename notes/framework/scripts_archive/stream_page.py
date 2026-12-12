"""Add file playback (kind "stream", plan Section 48.2, interfaces.md Section 12.1) to the Generator page.

Edits frontend/web/generator.html, generator.js and generator.css in place: the kind "File playback" in the source
dialog, its box (the data folder's WAV files and recordings with their channels, rate and length, sending a file from
this computer, the file's channel, the second row of a two-channel file, "Plays with" another row, the gain, the rate
mismatch, Loop) and its transport (Play/Pause, a position slider that seeks on release, the position and length), the
row's summary on the diagram, and the fields' messages. Each replaced text must occur as often as stated.

Run from the repository's root: python stream_page.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")


def edit(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    for item in pairs:
        a, b = item[0], item[1]
        n = item[2] if len(item) > 2 else 1
        if s.count(a) != n:
            raise SystemExit(f"{rel}: expected {n} occurrence(s) of:\n{a}")
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8")


INFO = '<button type="button" class="info" id="{i}-i" data-info="{i}" aria-label="Information">&#xE946;</button>' \
       '<span id="{i}" class="info-pop" popover="manual">{t}</span>'


def info(i, t):
    return INFO.format(i=i, t=t)


BOX = f"""    <div id="d-str-box" class="arb-box" data-kind="stream" hidden>
        <div class="form">
            <label for="d-str-file">File{info("d-str-file-help", "A WAV or RF64 file (PCM of 8 to 32 bits, or float) or a recording in the gateway's data folder, read from disk while it plays, so that its length is not limited. A file on this computer is sent to the gateway with Send and then plays as one of the folder's. The list gives each file's channels, rate and length.")}</label>
            <span class="arb-row"><select id="d-str-file"></select><button type="button" id="d-str-refresh" title="Rescan the gateway's data folder">Refresh</button></span>
            <label for="d-str-upload">From this computer</label>
            <span class="arb-row"><input id="d-str-upload" type="file" accept=".wav,.rf64"><button type="button" id="d-str-send">Send</button></span>
            <label for="d-str-ch">Channel</label>
            <select id="d-str-ch"><option value="1" selected>Channel 1</option></select>
            <label for="d-str-pair" id="d-str-pair-lab">Channel 2 on a new row{info("d-str-pair-help", "For a file of two or more channels played from its first: Start gives its second channel a row of its own that plays with this one, on the next output. Each row then has its own outputs, gain and filter box on the diagram.")}</label>
            <input id="d-str-pair" type="checkbox" checked>
            <label for="d-str-with">Plays with{info("d-str-with-help", "Rows that play together start in the same output frame and share Play, Pause, the position and Loop; each keeps its own outputs and gain. To play two files on two outputs, choose the second file on a row of its own and set it to play with the first. The first row's rate setting and Loop count for all.")}</label>
            <select id="d-str-with"><option value="-1" selected>Its own transport</option></select>
            <label for="d-str-gain">Gain (dB)</label>
            <input id="d-str-gain" type="number" min="-60" max="20" step="0.5" value="0">
            <label for="d-str-rate" id="d-str-rate-lab">Rate mismatch{info("d-str-rate-help", "A file whose rate is not the output's: Resample converts it as it plays (a Kaiser-windowed sinc, about -90 dB of aliasing), Play natively plays it sample for sample at the output's rate (faster or slower, higher or lower), Refuse does not start it.")}</label>
            <select id="d-str-rate">
                <option value="resample" selected>Resample to output rate</option>
                <option value="native">Play natively (no resample)</option>
                <option value="refuse">Refuse if rate differs</option>
            </select>
            <label for="d-str-loop" id="d-str-loop-lab">Loop</label>
            <input id="d-str-loop" type="checkbox">
        </div>
        <div class="arb-row stream-transport">
            <button type="button" id="d-str-play">Play</button>
            <input id="d-str-seek" type="range" min="0" max="1000" step="1" value="0" aria-label="Position">
            <span id="d-str-pos" class="small value">0:00.0 / 0:00.0</span>
        </div>
        <p id="d-str-info" class="small value msg-line"></p>
        <p id="d-str-msg" class="small msg-line"></p>
    </div>
"""

edit("frontend/web/generator.html", [
    ("""            <option value="table">Arbitrary waveform</option>
            <option value="dc">DC</option>
            <option value="pass">Pass-through of an input</option>""",
     """            <option value="table">Arbitrary waveform</option>
            <option value="stream">File playback</option>
            <option value="dc">DC</option>
            <option value="pass">Pass-through of an input</option>"""),
    ('data-kind="wave white pink periodic multitone mls table dc pass control"',
     'data-kind="wave white pink periodic multitone mls table stream dc pass control"', 2),
    ("""    <details id="d-pass" data-kind="pass">""", BOX + """    <details id="d-pass" data-kind="pass">"""),
])

edit("frontend/web/generator.css", [
    (""".arb-col {""", """/* File playback's transport (generator.js, showStream): the slider takes the room, the position keeps a fixed width so
   that its digits never move the row. */
.stream-transport { margin-top: 6px; }
.stream-transport > input[type="range"] { flex: 1 1 auto; min-width: 0; }
#d-str-pos { flex: none; min-width: 16ch; text-align: right; font-variant-numeric: tabular-nums; }
.arb-col {"""),
])

JS_FUNCS = r"""// ---- file playback (kind "stream"; plan Section 48.2, interfaces.md Section 12.1) ---------------------------------------
// The data folder's WAV files and recordings and the files sent from this computer, by the name the gateway knows them
// by, with their channels, rate and length; the position last reported and when, so that the shown position moves on
// between the gateway's states (once a second); whether the slider is being dragged.
const streamFiles = new Map();
let streamFilesLoaded = false, streamClock = null, seekHeld = false;

function clockText(s) {
    if (!Number.isFinite(s) || s < 0) return "–";
    const m = Math.floor(s / 60), r = s - 60 * m;
    return `${m}:${r < 9.95 ? "0" : ""}${r.toFixed(1)}`;
}

function streamFileLabel(name, f) {
    const parts = [];
    if (f.channels) parts.push(`${f.channels} ch`);
    if (f.rate) parts.push(`${+(f.rate / 1000).toFixed(3)} kHz`);
    if (f.duration_s) parts.push(clockText(f.duration_s));
    return `${f.label || name}${parts.length ? ` (${parts.join(", ")})` : ""}`;
}

function setStreamMsg(text, cls = "") {
    const e = $("d-str-msg");
    e.textContent = text || "";
    e.title = text || "";
    e.className = "small msg-line" + (cls ? " " + cls : "");
}

function refreshStreamFiles() {
    if (typeof fetch !== "function") return;
    fetch("/api/generator/files").then(r => r.json()).then(d => {
        streamFilesLoaded = true;
        const files = d && d.ok && Array.isArray(d.files) ? d.files : [];
        for (const f of files)
            if (f.kind === "wav" || f.kind === "recording")
                streamFiles.set(f.name, {label: f.name, channels: f.channels, rate: f.rate, duration_s: f.duration_s});
        fillStreamFiles();
        streamKindFields();
    }).catch(() => setStreamMsg("Could not list the data folder's files.", "status-error"));
}

function fillStreamFiles() {
    const sel = $("d-str-file");
    const want = sel.dataset.edited ? sel.value : (state && editing !== null ? state.sources[editing].stream_file : sel.value);
    sel.innerHTML = "";
    sel.add(new Option(streamFiles.size ? "Choose a file" : "No WAV file or recording in the data folder", ""));
    for (const [name, f] of streamFiles) sel.add(new Option(streamFileLabel(name, f), name));
    if (want && !streamFiles.has(want)) sel.add(new Option(want, want));  // one the gateway names and the list lacks
    sel.value = want || "";
}

// The chosen file's channels (1 while unknown).
function streamChannels() {
    const f = streamFiles.get($("d-str-file").value);
    return f && f.channels ? f.channels : 1;
}

// The channel list for the chosen file, "Plays with" listing the other file playback rows that lead, the second row's
// tick box for a file of two or more channels played from its first, and the rate and Loop, which a leading row sets.
function streamKindFields() {
    if (!streamFilesLoaded) refreshStreamFiles();
    const n = streamChannels(), ch = $("d-str-ch"), keep = ch.value;
    const want = [...Array(n).keys()].map(c => String(c + 1)).concat(n > 1 ? ["mix"] : []);
    if ([...ch.options].map(o => o.value).join() !== want.join()) {
        ch.innerHTML = "";
        for (const v of want) ch.add(new Option(v === "mix" ? "Mix to mono" : `Channel ${v}`, v));
        ch.value = want.includes(keep) ? keep : "1";
    }
    const w = $("d-str-with"), keepW = w.value, opts = [["-1", "Its own transport"]];
    if (state) state.sources.forEach((s, k) => {
        if (k !== editing && s.kind === "stream" && Number(s.stream_with) < 0 && inputOf(k + 1) < 0)
            opts.push([String(k), rowName(k + 1)]);
    });
    if ([...w.options].map(o => o.value + o.text).join() !== opts.map(o => o[0] + o[1]).join()) {
        w.innerHTML = "";
        for (const [v, t] of opts) w.add(new Option(t, v));
        w.value = opts.some(o => o[0] === keepW) ? keepW : "-1";
    }
    const leads = w.value === "-1";
    for (const id of ["d-str-pair", "d-str-pair-lab"]) put($(id), "hidden", !(leads && n > 1 && ch.value === "1"));
    for (const id of ["d-str-rate", "d-str-rate-lab", "d-str-loop", "d-str-loop-lab"]) put($(id), "hidden", !leads);
}

function streamMessage() {
    return {stream_file: $("d-str-file").value, stream_channel: $("d-str-ch").value,
            stream_with: parseInt($("d-str-with").value, 10), stream_rate_mode: $("d-str-rate").value,
            stream_loop: $("d-str-loop").checked, gain_db: num("d-str-gain", 0),
            stream_pair: !$("d-str-pair").hidden && $("d-str-pair").checked};
}

const streamPlays = s => !!s.stream_state && !["stopped", "ended", "replaced"].includes(s.stream_state);

function updateStreamClock() {
    const c = streamClock;
    const pos = c ? Math.min(c.dur || Infinity, c.pos + (c.moving ? (Date.now() - c.at) / 1000 : 0)) : 0;
    const dur = c ? c.dur : 0;
    put($("d-str-pos"), "textContent", `${clockText(pos)} / ${clockText(dur)}`);
    if (!seekHeld) $("d-str-seek").value = dur > 0 ? String(Math.round(1000 * pos / dur)) : "0";
}

// The row's file, transport and status in the dialog, following the gateway (fields being edited are kept).
function showStream(s, fresh) {
    if (fresh) setStreamMsg("");
    if (s.stream_file && s.stream_file.startsWith("upload:") && !streamFiles.has(s.stream_file))
        streamFiles.set(s.stream_file, {label: `${s.stream_label || s.stream_file} (sent)`,
                                        channels: s.stream_file_channels, rate: s.stream_file_rate,
                                        duration_s: s.stream_file_s});
    if ([...$("d-str-file").options].every(o => o.value !== (s.stream_file || ""))) fillStreamFiles();
    follow("d-str-file", s.stream_file || "");
    streamKindFields();
    follow("d-str-ch", s.stream_channel || "1");
    follow("d-str-with", String(s.stream_with ?? -1));
    follow("d-str-gain", s.gain_db);
    follow("d-str-rate", s.stream_rate_mode || "resample");
    follow("d-str-loop", !!s.stream_loop, "checked");
    streamKindFields();
    const plays = streamPlays(s);
    put($("d-str-play"), "textContent", plays && !s.stream_paused ? "Pause" : "Play");
    streamClock = plays ? {pos: s.stream_position_s || 0, at: Date.now(), dur: s.stream_duration_s || 0,
                           moving: s.stream_state === "playing" && !s.stream_paused} : null;
    updateStreamClock();
    const info = [];
    if (s.stream_format)
        info.push(`${s.stream_format}, ${s.stream_file_channels} ch, ${+(s.stream_file_rate / 1000).toFixed(3)} kHz`);
    if (s.stream_note) info.push(s.stream_note);
    if (plays) info.push(`${s.stream_paused ? "paused" : s.stream_state}, ${(s.stream_fill_s || 0).toFixed(1)} s read ahead, ` +
                         `underruns ${s.stream_underruns || 0}`);
    put($("d-str-info"), "textContent", info.join(" · "));
    $("d-str-info").title = $("d-str-info").textContent;
    if (s.stream_error) setStreamMsg(s.stream_error, "status-error");
}

function sendStreamFile() {
    const f = $("d-str-upload").files && $("d-str-upload").files[0];
    if (!f) {
        setStreamMsg("Choose a WAV or RF64 file first.", "status-error");
        return;
    }
    setStreamMsg(`Sending ${f.name} …`);
    fetch("/api/generator/stream_upload?name=" + encodeURIComponent(f.name), {method: "POST", body: f})
        .then(r => r.json()).then(res => {
            if (!res || !res.ok) {
                setStreamMsg((res && res.error) || "The file was not taken.", "status-error");
                return;
            }
            streamFiles.set(res.file, {label: `${res.label} (sent)`, channels: res.channels, rate: res.rate,
                                       duration_s: res.duration_s});
            fillStreamFiles();
            $("d-str-file").value = res.file;
            streamKindFields();
            setStreamMsg(`${res.label}: ${res.format}, ${res.channels} ch, ${clockText(res.duration_s)}`);
            if (dialogOk()) { send(dialogMessage()); sentDialog(); }
        }).catch(() => setStreamMsg("The file could not be sent.", "status-error"));
}

"""

JS_LISTENERS = r"""// File playback (Section 12.1): a changed file, channel, partner, gain or rate goes to the gateway (a row that plays
// takes the gain and routing at once, and another file, channel or partner from where it is); Loop, Play/Pause and the
// slider are the group's transport. The position moves on between the gateway's states.
$("d-str-refresh").addEventListener("click", refreshStreamFiles);
$("d-str-send").addEventListener("click", sendStreamFile);
["d-str-file", "d-str-ch", "d-str-with", "d-str-gain", "d-str-rate"].forEach(id => $(id).addEventListener("change", () => {
    streamKindFields();
    if (dialogOk()) { send(dialogMessage()); sentDialog(); }
}));
$("d-str-loop").addEventListener("change", () => {
    if (editing !== null) send({type: "stream", slot: editing, action: "loop", loop: $("d-str-loop").checked});
});
$("d-str-play").addEventListener("click", () => {
    const s = state && editing !== null ? state.sources[editing] : null;
    if (!s) return;
    if (!streamPlays(s)) { if (dialogOk()) send(Object.assign(dialogMessage(), {on: true})); }
    else send({type: "stream", slot: editing, action: s.stream_paused ? "play" : "pause"});
});
$("d-str-seek").addEventListener("input", () => {
    seekHeld = true;
    const d = streamClock ? streamClock.dur : 0;
    put($("d-str-pos"), "textContent", `${clockText(d * $("d-str-seek").value / 1000)} / ${clockText(d)}`);
});
$("d-str-seek").addEventListener("change", () => {
    seekHeld = false;
    const d = streamClock ? streamClock.dur : 0;
    if (d > 0 && editing !== null)
        send({type: "stream", slot: editing, action: "seek", position_s: d * $("d-str-seek").value / 1000});
});
setInterval(() => { if ($("src-dialog").open && $("d-kind").value === "stream" && !seekHeld) updateStreamClock(); }, 250);
"""

edit("frontend/web/generator.js", [
    ("""    return {type: "source", slot: editing, kind, sub: sub ? parseInt($(sub).value, 10) : 0,""",
     """    const m = {type: "source", slot: editing, kind, sub: sub ? parseInt($(sub).value, 10) : 0,"""),
    ("""            demod: parseInt($("d-demod").value, 10) || 0, scale: num("d-scale", 1), offset: num("d-offset", 0)};
}""", """            demod: parseInt($("d-demod").value, 10) || 0, scale: num("d-scale", 1), offset: num("d-offset", 0)};
    if (kind === "stream") Object.assign(m, streamMessage());
    return m;
}"""),
    ("""    if (s.kind === "table" || $("d-kind").value === "table") showTableInfo(s);""",
     """    if (s.kind === "table" || $("d-kind").value === "table") showTableInfo(s);
    if (s.kind === "stream" || $("d-kind").value === "stream") showStream(s, fresh);"""),
    ("""    if (kind === "table") {
        tablePlayFields();
        tableSourceFields();
        if (state && editing !== null) showTableInfo(state.sources[editing]);
    }""", """    if (kind === "table") {
        tablePlayFields();
        tableSourceFields();
        if (state && editing !== null) showTableInfo(state.sources[editing]);
    }
    if (kind === "stream") streamKindFields();"""),
    ("""                       "d-pmargin", "d-platency", "d-plimit"];""",
     """                       "d-pmargin", "d-platency", "d-plimit", "d-str-file", "d-str-ch", "d-str-with", "d-str-gain",
                       "d-str-rate"];"""),
    ("""    case "dc": what = "DC"; much = u.volts ? voltText(s.value * u.k) : `${s.value} FS`; break;""",
     """    case "stream": {
        const ch = s.stream_channel === "mix" ? "mix" : `ch ${s.stream_channel || 1}`;
        what = s.stream_file ? `File ${s.stream_label || s.stream_file}, ${ch}` : "File playback (no file chosen)";
        much = `Gain ${Number(s.gain_db || 0).toFixed(1)} dB`;
        if (streamPlays(s))
            much += `, ${s.stream_paused ? "paused" : s.stream_state} ${clockText(s.stream_position_s)} / ` +
                    clockText(s.stream_duration_s);
        if (Number(s.stream_with) >= 0) much += `, with Source ${Number(s.stream_with) + 1}`;
        break;
    }
    case "dc": what = "DC"; much = u.volts ? voltText(s.value * u.k) : `${s.value} FS`; break;"""),
    ("""function follow(id, value, prop = "value") {""", JS_FUNCS + """function follow(id, value, prop = "value") {"""),
    ("""for (const id of DIALOG_FIELDS) if ($(id)) $(id).addEventListener("input", () => { $(id).dataset.edited = "1"; });""",
     JS_LISTENERS + """for (const id of DIALOG_FIELDS) if ($(id)) $(id).addEventListener("input", () => { $(id).dataset.edited = "1"; });"""),
])
print("generator.html, generator.js and generator.css edited")
