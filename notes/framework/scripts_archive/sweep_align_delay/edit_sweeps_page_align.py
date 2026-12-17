"""The Sweeps page shares the FRA's delay (framework_plan.md, Section 89.7; the user's choice: the same controls as the
FRA page): Align time (s) after Dwell (the FRA's setting align_s, shared, in a form of its own so that Run does not
check it), Align delay beside Save CSV (a pilot at the sweep's highest level on its outputs, found on its response
input), and the line of the delay kept with x. The line's style moves from fra.css to style.css, which both pages load.
The tip sw-align-help is left empty here: info_tips_apply.py writes it. Run from the repository's root."""
import pathlib


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path}: expected one {old[:70]!r}, found {n}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


LINE_CSS_FRA = '''/* The delay kept for stepped runs with one input (framework_plan.md, Section 89): a fixed room of two lines, whichever
   its text, so that nothing below moves when a delay is kept or forgotten (its title holds the text whole), and the
   button that forgets it at the line's end. */
.fra-align-line { display: flex; align-items: flex-start; gap: 6px; margin: 4px 0; min-height: 32px; }
.fra-align-line > span { flex: 1 1 auto; min-width: 0; display: -webkit-box; -webkit-box-orient: vertical;
                         -webkit-line-clamp: 2; overflow: hidden; }
.fra-align-line > button { flex: none; }
'''
LINE_CSS_SHARED = '''/* The delay kept, shared by the FRA and the Sweeps page (framework_plan.md, Sections 89 and 89.7): a fixed room of two
   lines, whichever its text, so that nothing below moves when a delay is kept or forgotten (its title holds the text
   whole), and the button that forgets it at the line's end. */
.fra-align-line { display: flex; align-items: flex-start; gap: 6px; margin: 4px 0; min-height: 32px; }
.fra-align-line > span { flex: 1 1 auto; min-width: 0; display: -webkit-box; -webkit-box-orient: vertical;
                         -webkit-line-clamp: 2; overflow: hidden; }
.fra-align-line > button { flex: none; }
'''
edit("frontend/web/fra.css", [(LINE_CSS_FRA, "")])
edit("frontend/web/style.css", [(
    ".fra-settings .form { grid-template-columns: 1fr 145px; }\n",
    ".fra-settings .form { grid-template-columns: 1fr 145px; }\n" + LINE_CSS_SHARED)])

edit("frontend/web/sweeps.html", [
    ('''                        <input id="sw-dwell" type="number" min="0" step="any" value="500" required data-persist>
''', '''                        <input id="sw-dwell" type="number" min="0" step="any" value="500" required data-persist>
                        <label for="sw-align">Align time (s)<button type="button" class="info" id="sw-align-help-i" data-info="sw-align-help" aria-label="Information">&#xE946;</button><span id="sw-align-help" class="info-pop" popover="manual"></span></label>
                        <input id="sw-align" type="number" min="0.1" step="any" value="1" form="sw-align-form" required>
'''),
    ('''                    <button id="sw-export" type="button" disabled>Save CSV</button>
''', '''                    <button id="sw-export" type="button" disabled>Save CSV</button>
                    <button id="sw-align-run" type="button" disabled title="Plays a noise burst for the Align time at the sweep's highest level and keeps the delay found on the Response input, shared with the FRA page">Align delay</button>
'''),
    ('''            </form>
            <progress id="sw-progress"''', '''            </form>
            <form id="sw-align-form" hidden></form>
            <p id="sw-align-line" class="small fra-align-line"><span id="sw-align-text" class="value">No delay kept: a sweep without a reference input aligns first.</span><button id="sw-align-forget" type="button" disabled aria-label="Forget the delay kept" title="Forgets the delay kept, which the FRA page shares: the next sweep without a reference input aligns first">&#xD7;</button></p>
            <progress id="sw-progress"'''),
])

edit("frontend/web/sweeps.js", [
    ('''const measuring = () => status.phase === "measuring";
''', '''const measuring = () => status.phase === "measuring";
// The delay kept, shared with the FRA page (fra_align; framework_plan.md, Section 89.7; interfaces.md, Section 13.5),
// or null before the gateway has said; and the run of an alignment this page started, whose status it shows.
let alignment = null, alignRun = 0;
const fraBusy = () => ["aligning", "measuring", "analyzing"].includes(deviceState?.fra_phase);
'''),
    ('''    put($("sw-start"), "disabled", !available || rates || active || pending);
''', '''    put($("sw-start"), "disabled", !available || rates || active || pending);
    // Align delay plays its burst as a sweep would play its tones; x forgets the delay kept (Section 89.7)
    put($("sw-align-run"), "disabled", !available || rates || active || pending || fraBusy() || levelCount() === null);
    put($("sw-align-forget"), "disabled", !alignment?.have || active || pending || fraBusy());
'''),
    ('''function onReply(m) {''', '''// The delay kept on its line (fra_align): in ms and frames, its quality and when it was taken; the title adds where and
// how (framework_plan.md, Section 89.7).
function showAlign() {
    const a = alignment;
    let text = "No delay kept: a sweep without a reference input aligns first.", tip = text;
    if (a?.have) {
        const at = new Date(a.at * 1000).toLocaleTimeString();
        text = "Delay kept: " + (Number.isFinite(a.ms) ? a.ms.toFixed(3) + " ms (" + a.frames.toFixed(2) + " frames)" :
            a.frames.toFixed(2) + " frames") + ", quality " + a.quality.toFixed(3) + ", " + at;
        tip = text + ": from " + (a.by === "run" ? "a run's own " + a.seconds + " s burst" :
            "Align delay, " + a.seconds + " s") + ", output " + (a.output + 1) + " to input " + (a.response + 1) +
            (a.filtered ? " (filtered)" : "") + "; kept until either stream reopens, shared with the FRA page.";
    }
    put($("sw-align-text"), "textContent", text);
    put($("sw-align-text"), "title", tip);
}

// The status of an alignment this page started (fra_status with kind "align") on the message line.
function onAlignStatus(m) {
    if (m.kind !== "align" || m.run !== alignRun) return;
    if (m.phase === "aligning") say(m.message || "", "");
    else say(m.message || "", m.phase === "failed" ? "status-error" : "");
}

// The FRA's reply to this page's Align delay or x.
function onFraReply(m) {
    if (m.action !== "align" && m.action !== "forget") return;
    pending = false;
    if (m.ok && m.action === "align") {
        alignRun = m.run;
        say(m.message || "", "");
    } else if (!m.ok) say(m.message || "", "status-error");
    showState();
}

function onReply(m) {'''),
    ('''        else if (m.type === "state") {
            deviceState = m;''', '''        else if (m.type === "state") {
            deviceState = m;
            const align = m.fra_settings?.align_s;  // the Align time, the FRA's setting, shared (Section 89.7)
            if (Number.isFinite(align) && document.activeElement !== $("sw-align") &&
                Number($("sw-align").value) !== align) put($("sw-align"), "value", String(align));'''),
    ('''        else if (m.type === "sweep_reply") onReply(m);
    };''', '''        else if (m.type === "sweep_reply") onReply(m);
        else if (m.type === "fra_align") {
            alignment = m;
            showAlign();
            showState();
        } else if (m.type === "fra_status") onAlignStatus(m);
        else if (m.type === "fra_reply") onFraReply(m);
    };'''),
    ('''    socket.onclose = () => {
        deviceState = null;
        pending = false;''', '''    socket.onclose = () => {
        deviceState = null;
        pending = false;
        alignment = null;  // said again when the page connects (fra_views_added)
        showAlign();'''),
    ('''for (const id of SETUP_FIELDS) $(id).addEventListener("change", sendSetup);''',
     '''for (const id of SETUP_FIELDS) $(id).addEventListener("change", sendSetup);
// Align time (s) is the FRA's setting align_s, shared by both pages (Section 89.7)
$("sw-align").addEventListener("change", () => {
    const v = Number($("sw-align").value);
    if ($("sw-align").value === "" || !Number.isFinite(v) || !socket || socket.readyState !== WebSocket.OPEN) return;
    socket.send(JSON.stringify({type: "fra", action: "settings", settings: {align_s: v}}));
});
// Align delay (framework_plan.md, Section 89.7): a noise burst for the Align time at the sweep's highest level on its
// outputs, found on its Response input; the engine keeps the delay for the FRA's stepped runs and the sweeps.
$("sw-align-run").addEventListener("click", () => {
    if ($("sw-align-run").disabled || !socket || socket.readyState !== WebSocket.OPEN) return;
    if (typeof $("sw-align").reportValidity === "function" && !$("sw-align").reportValidity()) return;
    const nl = levelCount();
    if (nl === null) return;
    const mask = outputMask();
    pending = true;
    showState();
    socket.send(JSON.stringify({
        type: "fra", action: "align", seconds: num("sw-align"), dbfs: num("sw-lstart") + (nl - 1) * num("sw-lstep"),
        output: Math.max(0, 31 - Math.clz32(mask & -mask)), outputs: mask, response: num("sw-response"),
        filtered: $("sw-input").value === "filtered",
    }));
});
$("sw-align-forget").addEventListener("click", () => {
    if ($("sw-align-forget").disabled || !socket || socket.readyState !== WebSocket.OPEN) return;
    pending = true;
    showState();
    socket.send(JSON.stringify({type: "fra", action: "forget"}));
});'''),
])
