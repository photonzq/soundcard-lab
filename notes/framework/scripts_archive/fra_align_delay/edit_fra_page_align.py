"""The FRA page's Align delay (framework_plan.md, Section 89; interfaces.md, Section 13.5): the Align time (s) field
(kept as align_s, in a form of its own so that Run's check of the setup does not read it), the Align delay button by
Run, and the line of the delay kept with x to forget it; all for the stepped sine with one input. The tip
fra-align-help is left empty here: info_tips_apply.py writes it from info_tips_texts_fra.py. Run from the
repository's root."""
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


edit("frontend/web/fra.html", [
    ('''                        <input id="fra-dwell" type="number" min="0" step="any" value="240" data-fra-step required>
''', '''                        <input id="fra-dwell" type="number" min="0" step="any" value="240" data-fra-step required>
                        <label for="fra-align" data-fra-single data-fra-step>Align time (s)<button type="button" class="info" id="fra-align-help-i" data-info="fra-align-help" aria-label="Information">&#xE946;</button><span id="fra-align-help" class="info-pop" popover="manual"></span></label>
                        <input id="fra-align" type="number" min="0.1" step="any" value="1" form="fra-align-form" data-fra-single data-fra-step required>
'''),
    ('''                    <button id="fra-cancel" type="button" disabled>Cancel</button>
''', '''                    <button id="fra-cancel" type="button" disabled>Cancel</button>
                    <button id="fra-align-run" type="button" data-fra-single data-fra-step disabled title="Plays a noise burst for the Align time at the stimulus peak and keeps the delay found on the Response input; stepped runs with one input then play no burst of their own">Align delay</button>
'''),
    ('''            </form>
            <progress id="fra-progress"''', '''            </form>
            <form id="fra-align-form" hidden></form>
            <p id="fra-align-line" class="small fra-align-line" data-fra-single data-fra-step><span id="fra-align-text" class="value">No delay kept: the next stepped run aligns first.</span><button id="fra-align-forget" type="button" disabled aria-label="Forget the delay kept" title="Forgets the delay kept: the next stepped run aligns on a burst of its own">&#xD7;</button></p>
            <progress id="fra-progress"'''),
])

edit("frontend/web/fra.css", [
    ('''.fra-main #fra-devices { margin-bottom: 8px; }
''', '''.fra-main #fra-devices { margin-bottom: 8px; }
/* The delay kept for stepped runs with one input (framework_plan.md, Section 89): one line, cut with an ellipsis (its
   title holds it whole), and the button that forgets it at the line's end. */
.fra-align-line { display: flex; align-items: center; gap: 6px; margin: 4px 0; }
.fra-align-line > span { flex: 1 1 auto; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.fra-align-line > button { flex: none; }
'''),
])

edit("frontend/web/fra.js", [
    ('''const start = el("start");
const cancel = el("cancel");
''', '''const start = el("start");
const cancel = el("cancel");
const alignRun = el("align-run");
const alignForget = el("align-forget");
'''),
    ('''let status = {run: 0, phase: "idle", done: 0, total: 0};
let pending = false;
''', '''let status = {run: 0, phase: "idle", done: 0, total: 0};
let pending = false;
// The gateway's fra_align: the delay the engine keeps for stepped runs with one input (framework_plan.md, Section 89;
// interfaces.md, Section 13.5), or null before the gateway has said
let alignment = null;
'''),
    ('''    put(cancel, "disabled", !available || !active || pending);
''', '''    put(cancel, "disabled", !available || !active || pending);
    // Align delay plays its burst as Run would play the stimulus (Section 89); x forgets a delay kept
    put(alignRun, "disabled", !available || active || pending || incompatible || external);
    put(alignForget, "disabled", !alignment?.have || active || pending);
'''),
    ('''function showResult(data) {
''', '''// The delay kept (fra_align; framework_plan.md, Section 89) on its line: in ms and frames, its quality and when it was
// taken; the line's title adds where and how.
function showAlign() {
    const a = alignment;
    let text = "No delay kept: the next stepped run aligns first.", tip = text;
    if (a?.have) {
        const at = new Date(a.at * 1000).toLocaleTimeString();
        text = "Delay " + (Number.isFinite(a.ms) ? a.ms.toFixed(3) + " ms (" + a.frames.toFixed(2) + " frames)" :
            a.frames.toFixed(2) + " frames") + ", quality " + a.quality.toFixed(3) + ", " + at;
        tip = text + ": from " + (a.by === "run" ? "a run's own " + a.seconds + " s burst" :
            "Align delay, " + a.seconds + " s") + ", output " + (a.output + 1) + " to input " + (a.response + 1) +
            (a.filtered ? " (filtered)" : "") + "; kept until either stream reopens.";
    }
    put(el("align-text"), "textContent", text);
    put(el("align-text"), "title", tip);
}

function showResult(data) {
'''),
    ('''    const said = next.phase === "complete" ? "" : next.message || "";''',
     '''    // an alignment's end, "Delay aligned.", says what was done: no result bar repeats it (Section 89)
    const said = next.phase === "complete" && next.kind !== "align" ? "" : next.message || "";'''),
    ('''            if (pid !== null && lastEnginePid !== null && pid !== lastEnginePid) {
                status = {run: 0, phase: "idle", done: 0, total: 0};
                impulse = impulseSamples = gatedResult = steppedResult = loadingImpulse = sweepHarmonics = roomResult = null;
                displayResult();''', '''            if (pid !== null && lastEnginePid !== null && pid !== lastEnginePid) {
                status = {run: 0, phase: "idle", done: 0, total: 0};
                impulse = impulseSamples = gatedResult = steppedResult = loadingImpulse = sweepHarmonics = roomResult = null;
                alignment = null;  // the delay was the old engine's; the gateway says the new one's
                showAlign();
                displayResult();'''),
    ('''        } else if (m.type === "fra_status") showStatus(m);
''', '''        } else if (m.type === "fra_status") showStatus(m);
        else if (m.type === "fra_align") {
            alignment = m;
            showAlign();
            showState();
        }
'''),
    ('''            if (m.ok && m.action === "start" && m.run > status.run)
                showStatus({run: m.run, phase: "aligning", done: 0, total: m.total, message: m.message});''',
     '''            if (m.ok && (m.action === "start" || m.action === "align") && m.run > status.run)
                showStatus({run: m.run, phase: "aligning", done: 0, total: m.total, message: m.message,
                            ...(m.action === "align" ? {kind: "align"} : {})});'''),
    ('''    socket.addEventListener("close", () => {
        deviceState = null;
        pending = false;''', '''    socket.addEventListener("close", () => {
        deviceState = null;
        pending = false;
        alignment = null;  // said again when the page connects (fra_views_added)
        showAlign();'''),
    ('''cancel.addEventListener("click", () => {
    pending = true;
    showState();
    socket.send(JSON.stringify({type: "fra", action: "cancel"}));
});''', '''cancel.addEventListener("click", () => {
    pending = true;
    showState();
    socket.send(JSON.stringify({type: "fra", action: "cancel"}));
});
// Align delay (framework_plan.md, Section 89; interfaces.md, Section 13.5): a noise burst for the Align time at the
// stimulus peak on the outputs Run drives, found on the Response input; the engine keeps the delay for the stepped runs
// with one input that follow, until either stream reopens.
alignRun.addEventListener("click", () => {
    if (!el("align").reportValidity() || !levelFields[0].input.reportValidity()) return;
    if (alignRun.disabled || socket.readyState !== WebSocket.OPEN) return;
    pending = true;
    showState();
    socket.send(JSON.stringify({
        type: "fra", action: "align", seconds: Number(el("align").value), dbfs: levelDbfs("level"),
        output: Math.max(0, Math.clz32(0) - 1 - Math.clz32(outputMask() & -outputMask())), outputs: outputMask(),
        response: Number(el("response").value), filtered: el("filtered").checked,
    }));
});
alignForget.addEventListener("click", () => {
    if (alignForget.disabled || socket.readyState !== WebSocket.OPEN) return;
    pending = true;
    showState();
    socket.send(JSON.stringify({type: "fra", action: "forget"}));
});'''),
    ('''    timeout_s: "timeout", trigger_level: "trigger", tail_s: "tail", filtered: "filtered"};
const NUMERIC_SETTINGS = new Set(["excitation", "response", "reference", "low_hz", "high_hz", "points", "settle_ms",
    "dwell_ms", "sweep_s", "order", "repeats", "timeout_s", "trigger_level", "tail_s"]);''',
     '''    timeout_s: "timeout", trigger_level: "trigger", tail_s: "tail", align_s: "align", filtered: "filtered"};
const NUMERIC_SETTINGS = new Set(["excitation", "response", "reference", "low_hz", "high_hz", "points", "settle_ms",
    "dwell_ms", "sweep_s", "order", "repeats", "timeout_s", "trigger_level", "tail_s", "align_s"]);'''),
])
