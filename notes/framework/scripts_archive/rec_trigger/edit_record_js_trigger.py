"""The Record panel's part of recording on a trigger (recording.md, Section 7; interfaces.md, Section 15.6): Arm once
and Arm repeatedly beside Record, a folded Trigger box (the time after the last trigger and the panel's own trigger, the
scope's fields and words, following the gateway's settings, which follow the scope's until set), and an armed
recorder's three lines in the running list (its name with Disarm and Stop, its state, its progress bar). Argument: the
repository root."""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "frontend/web/record.js"
s = p.read_text(encoding="utf-8")
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:90]
    s = s.replace(a, b)

rep("""// The Record panel (notes/framework/interfaces.md, Sections 8 and 15.5): starts the recorder with the streams, the
// length, the time before the start and the folder; lists the recordings that run, with their length so far, missed
// frames and queue, and a Stop button each; and lists the finished recordings of the folder with an Export button.""",
"""// The Record panel (notes/framework/interfaces.md, Sections 8, 15.5 and 15.6): starts the recorder with the streams, the
// length, the time before the start and the folder, or arms it on a trigger, once or repeatedly (recording.md, Section
// 7); lists the recordings that run, with their length so far, missed frames and queue, an armed recorder with its
// state and progress bar, and a Stop (and Disarm) button each; and lists the finished recordings of the folder with an
// Export button.""")

rep("""An empty Folder is the default folder, ~/ the home folder; an empty Name is rec- with the date and time.</span></h2>""",
"""An empty Folder is the default folder, ~/ the home folder; an empty Name is rec- with the date and time. Arm once and Arm repeatedly start a recorder that waits for the Trigger (its box below) and records each event into files of its own, named by the Name as a prefix (rec when it is empty), the trigger's date and time and the event's number, NAME-YYYYMMDD-HHMMSS-N: from Start in the past (s) before the event's first trigger, as far as the ring reaches, to Time after the last trigger (s) after its last; a trigger within that time extends the event. Armed once, it ends after one event; armed repeatedly, it records every event until Disarm, which lets an event that runs finish, or Stop, which ends it at once. A length and a size limit apply to Record only. The bar shows the time since the event's last trigger against the time after it. Before arming, the folder's disk must hold one event of the two times, with its export.</span></h2>""")

rep("""        <div id="rec-est"><p id="rec-est-size" class="small msg-line">Size: -</p><p id="rec-est-free" class="small msg-line">Free: -</p><p id="rec-est-file" class="small msg-line"></p></div>
        <div class="buttons"><button id="rec-start">Record</button></div>""",
"""        <details id="rec-trig-box">
            <summary id="rec-trig-sum" class="summary-line">Trigger: -</summary>
            <div class="form">
                <label for="rec-post">Time after the last trigger (s)</label>
                <input id="rec-post" type="number" min="0.001" max="86400" step="any" value="10">
                <label for="rec-ttype">Trigger type</label>
                <select id="rec-ttype">
                    <option value="edge" selected>Edge</option>
                    <option value="window">Window</option>
                    <option value="pulse">Pulse width</option>
                    <option value="generator">Generator tone</option>
                </select>
                <label for="rec-tchan" data-rtrig="edge window pulse">Trigger channel</label>
                <select id="rec-tchan" data-rtrig="edge window pulse">
                    <option value="0" selected>Ch1</option>
                    <option value="1">Ch2</option>
                </select>
                <label for="rec-tslope" data-rtrig="edge">Slope</label>
                <select id="rec-tslope" data-rtrig="edge">
                    <option value="rising" selected>Rising</option>
                    <option value="falling">Falling</option>
                    <option value="either">Either</option>
                </select>
                <label for="rec-tlevel" data-rtrig="edge pulse">Trigger level (FS)</label>
                <input id="rec-tlevel" data-rtrig="edge pulse" type="number" min="-1" max="1" step="0.001" value="0">
                <label for="rec-thyst" data-rtrig="edge window pulse">Hysteresis (FS)</label>
                <input id="rec-thyst" data-rtrig="edge window pulse" type="number" min="0" max="1" step="0.001" value="0">
                <label for="rec-twlow" data-rtrig="window">Window low (FS)</label>
                <input id="rec-twlow" data-rtrig="window" type="number" min="-1" max="1" step="0.001" value="-0.5">
                <label for="rec-twhigh" data-rtrig="window">Window high (FS)</label>
                <input id="rec-twhigh" data-rtrig="window" type="number" min="-1" max="1" step="0.001" value="0.5">
                <label for="rec-twwhen" data-rtrig="window">Fires when the signal</label>
                <select id="rec-twwhen" data-rtrig="window">
                    <option value="exit" selected>leaves the window</option>
                    <option value="enter">enters the window</option>
                </select>
                <label for="rec-tpneg" data-rtrig="pulse">Pulse polarity</label>
                <select id="rec-tpneg" data-rtrig="pulse">
                    <option value="0" selected>Above the level</option>
                    <option value="1">Below the level</option>
                </select>
                <label for="rec-tpcond" data-rtrig="pulse">Pulse width is</label>
                <select id="rec-tpcond" data-rtrig="pulse">
                    <option value="shorter" selected>shorter than the minimum</option>
                    <option value="longer">longer than the maximum</option>
                    <option value="inside">between the two</option>
                    <option value="outside">outside the two</option>
                </select>
                <label for="rec-tpmin" data-rtrig="pulse">Minimum width (ms)</label>
                <input id="rec-tpmin" data-rtrig="pulse" type="number" min="0" step="any" value="1">
                <label for="rec-tpmax" data-rtrig="pulse">Maximum width (ms)</label>
                <input id="rec-tpmax" data-rtrig="pulse" type="number" min="0" step="any" value="2">
                <label for="rec-tgtone" data-rtrig="generator">Tone</label>
                <select id="rec-tgtone" data-rtrig="generator">
                    <option value="0" selected>Tone 1 (the tone generator)</option>
                    <option value="1">Tone 2 (generator page)</option>
                    <option value="2">Tone 3 (generator page)</option>
                    <option value="3">Tone 4 (generator page)</option>
                </select>
                <label for="rec-tgphase" data-rtrig="generator">Trigger phase (degrees)</label>
                <input id="rec-tgphase" data-rtrig="generator" type="number" min="0" max="360" step="any" value="0">
            </div>
            <p id="rec-trig-est" class="small msg-line">Each event: -</p>
        </details>
        <div id="rec-est"><p id="rec-est-size" class="small msg-line">Size: -</p><p id="rec-est-free" class="small msg-line">Free: -</p><p id="rec-est-file" class="small msg-line"></p></div>
        <div class="buttons"><button id="rec-start">Record</button><button id="rec-arm-once">Arm once</button><button id="rec-arm-repeat">Arm repeatedly</button></div>""")

# the number fields: the time after the trigger, and the trigger's own while their type shows them
rep("""        {id: "rec-pre", label: "Start in the past (s)", min: 0, max: () => preTop(), shown: () => true}];""",
"""        {id: "rec-pre", label: "Start in the past (s)", min: 0, max: () => preTop(), shown: () => true},
        {id: "rec-post", label: "Time after the last trigger (s)", min: 0.001, max: 86400, shown: () => true},
        {id: "rec-tlevel", label: "Trigger level (FS)", min: -1, max: 1, shown: () => trigShown("rec-tlevel")},
        {id: "rec-thyst", label: "Hysteresis (FS)", min: 0, max: 1, shown: () => trigShown("rec-thyst")},
        {id: "rec-twlow", label: "Window low (FS)", min: -1, max: 1, shown: () => trigShown("rec-twlow")},
        {id: "rec-twhigh", label: "Window high (FS)", min: -1, max: 1, shown: () => trigShown("rec-twhigh")},
        {id: "rec-tpmin", label: "Minimum width (ms)", min: 0, max: null, shown: () => trigShown("rec-tpmin")},
        {id: "rec-tpmax", label: "Maximum width (ms)", min: 0, max: null, shown: () => trigShown("rec-tpmax")},
        {id: "rec-tgphase", label: "Trigger phase (degrees)", min: 0, max: 360, shown: () => trigShown("rec-tgphase")}];
    // a trigger field shows for the trigger types its data-rtrig names (all of them without one)
    function trigShown(id) {
        const t = $r(id).dataset.rtrig;
        return !t || t.split(" ").includes($r("rec-ttype").value);
    }""")

rep("""    const FORM = ["rec-streams", "rec-length", "rec-seconds", "rec-limit", "rec-limit-gb", "rec-export", "rec-pre", "rec-dir"];
    function stateValues(rec) {
        const c = rec.settings || {};
        return {"rec-streams": c.streams, "rec-length": c.seconds ? "time" : "stop", "rec-seconds": c.seconds || null,
                "rec-limit": c.limit_gb ? "size" : "none", "rec-limit-gb": c.limit_gb || null,
                "rec-export": c.export || "none", "rec-pre": c.pre,
                "rec-dir": c.dir === undefined || c.dir === null ? null : c.dir === rec.default_dir ? "" : c.dir};
    }""",
"""    // The trigger's fields (recording.md, Section 7) and the settings' fields they show (rec.settings.trigger, the
    // scope's own names; widths in ms on the page and in s in the settings).
    const TRIG = {"rec-ttype": "type", "rec-tchan": "channel", "rec-tslope": "slope", "rec-tlevel": "level",
                  "rec-thyst": "hysteresis", "rec-twlow": "low", "rec-twhigh": "high", "rec-twwhen": "window_when",
                  "rec-tpneg": "pulse_negative", "rec-tpcond": "pulse_condition", "rec-tpmin": "width_min",
                  "rec-tpmax": "width_max", "rec-tgtone": "gen_tone", "rec-tgphase": "gen_phase_deg"};
    const ms = v => typeof v === "number" ? Number((v * 1000).toPrecision(12)) : null;
    const FORM = ["rec-streams", "rec-length", "rec-seconds", "rec-limit", "rec-limit-gb", "rec-export", "rec-pre", "rec-dir",
                  "rec-post", ...Object.keys(TRIG)];
    function stateValues(rec) {
        const c = rec.settings || {}, t = c.trigger || {};
        const out = {"rec-streams": c.streams, "rec-length": c.seconds ? "time" : "stop", "rec-seconds": c.seconds || null,
                     "rec-limit": c.limit_gb ? "size" : "none", "rec-limit-gb": c.limit_gb || null,
                     "rec-export": c.export || "none", "rec-pre": c.pre,
                     "rec-dir": c.dir === undefined || c.dir === null ? null : c.dir === rec.default_dir ? "" : c.dir,
                     "rec-post": c.post === undefined ? null : c.post};
        for (const [id, key] of Object.entries(TRIG)) out[id] = t[key] === undefined ? null : t[key];
        out["rec-tpneg"] = t.pulse_negative === undefined ? null : t.pulse_negative ? "1" : "0";
        out["rec-tpmin"] = ms(t.width_min);
        out["rec-tpmax"] = ms(t.width_max);
        return out;
    }""")

rep("""    function settings() {
        const pre = parseFloat($r("rec-pre").value), sec = parseFloat($r("rec-seconds").value);
        const gb = parseFloat($r("rec-limit-gb").value);
        return {type: "record", streams: $r("rec-streams").value,
                seconds: $r("rec-length").value === "time" && isFinite(sec) && sec > 0 ? sec : null,
                pre: isFinite(pre) && pre > 0 ? pre : 0, dir: $r("rec-dir").value,
                limit_gb: $r("rec-limit").value === "size" && isFinite(gb) && gb > 0 ? gb : null,
                export: $r("rec-export").value};
    }""",
"""    function settings() {
        const pre = parseFloat($r("rec-pre").value), sec = parseFloat($r("rec-seconds").value);
        const gb = parseFloat($r("rec-limit-gb").value), post = parseFloat($r("rec-post").value);
        return {type: "record", streams: $r("rec-streams").value,
                seconds: $r("rec-length").value === "time" && isFinite(sec) && sec > 0 ? sec : null,
                pre: isFinite(pre) && pre > 0 ? pre : 0, dir: $r("rec-dir").value,
                limit_gb: $r("rec-limit").value === "size" && isFinite(gb) && gb > 0 ? gb : null,
                export: $r("rec-export").value, post: isFinite(post) && post > 0 ? post : 10};
    }
    // The panel's own trigger, sent only when one of its fields changed: until then the gateway's follows the scope's.
    function trigger() {
        const num = id => parseFloat($r(id).value);
        return {type: $r("rec-ttype").value, channel: parseInt($r("rec-tchan").value, 10), slope: $r("rec-tslope").value,
                level: num("rec-tlevel"), hysteresis: num("rec-thyst"), low: num("rec-twlow"), high: num("rec-twhigh"),
                window_when: $r("rec-twwhen").value, pulse_negative: $r("rec-tpneg").value === "1",
                pulse_condition: $r("rec-tpcond").value, width_min: num("rec-tpmin") / 1000,
                width_max: num("rec-tpmax") / 1000, gen_tone: parseInt($r("rec-tgtone").value, 10),
                gen_phase_deg: num("rec-tgphase")};
    }
    const TRIG_WORDS = {edge: "edge", window: "window", pulse: "pulse width", generator: "generator tone"};
    // the trigger's summary in the words of its fields
    function trigText() {
        const t = $r("rec-ttype").value, ch = `Ch${parseInt($r("rec-tchan").value, 10) + 1}`;
        if (t === "edge") return `${$r("rec-tslope").value} edge on ${ch} at ${$r("rec-tlevel").value} FS`;
        if (t === "window") return `${ch} ${$r("rec-twwhen").value === "enter" ? "enters" : "leaves"} ` +
                                   `${$r("rec-twlow").value} to ${$r("rec-twhigh").value} FS`;
        if (t === "pulse") return `pulse width on ${ch} at ${$r("rec-tlevel").value} FS`;
        return `tone ${parseInt($r("rec-tgtone").value, 10) + 1} at ${$r("rec-tgphase").value} degrees`;
    }""")

rep("""    // Only the length's field where a length is set; the summary states what a recording started now would be.
    function fields() {
        const timed = $r("rec-length").value === "time";
        root.querySelectorAll("[data-reclen]").forEach(el => { el.hidden = !timed; });
        const sized = $r("rec-limit").value === "size";
        root.querySelectorAll("[data-reclimit]").forEach(el => { el.hidden = !sized; });""",
"""    // Only the length's field where a length is set, and the trigger's fields of its type; the summaries state what a
    // recording started or armed now would be.
    function fields() {
        const timed = $r("rec-length").value === "time";
        root.querySelectorAll("[data-reclen]").forEach(el => { el.hidden = !timed; });
        const sized = $r("rec-limit").value === "size";
        root.querySelectorAll("[data-reclimit]").forEach(el => { el.hidden = !sized; });
        const ttype = $r("rec-ttype").value;
        root.querySelectorAll("[data-rtrig]").forEach(el => { el.hidden = !el.dataset.rtrig.split(" ").includes(ttype); });
        const own = rstate && rstate.settings && rstate.settings.trigger_own;
        const pre = parseFloat($r("rec-pre").value), post = parseFloat($r("rec-post").value);
        const tt = `Trigger: ${trigText()}${own ? "" : " (the scope's)"}; ${isFinite(pre) ? pre : 0} s before, ` +
                   `${isFinite(post) ? post : "-"} s after the last`;
        if ($r("rec-trig-sum").textContent !== tt) $r("rec-trig-sum").textContent = tt;
        if ($r("rec-trig-sum").title !== tt) $r("rec-trig-sum").title = tt;"""),

# one event's least size, in the trigger box
rep("""        estimateLine($r("rec-est-file"), esc(file), "small msg-line" + (warn ? " status-warning" : ""));
    }""",
"""        estimateLine($r("rec-est-file"), esc(file), "small msg-line" + (warn ? " status-warning" : ""));
        // one event of a recording on a trigger at its least: the times before and after (recording.md, Section 7.9)
        estimateLine($r("rec-trig-est"), esc(e && e.event_bytes ? `Each event: at least ${bytes(e.event_bytes)}` : "Each event: -"),
                     "small msg-line");
    }"""),

# the running list: an armed recorder's lines
rep("""        for (const r of list) {
            out.push(line(esc(r.name), r.alive ? `<button data-act="stop" data-pid="${r.pid}">Stop</button>`
                                               : `<button data-act="forget" data-pid="${r.pid}">Forget</button>`));
            if (!r.alive) {
                out.push(`<div class="small">ended without removing its status file</div>`);
                continue;
            }""",
"""        for (const r of list) {
            const t = r.trigger && r.alive ? r.trigger : null;
            const acts = !r.alive ? `<button data-act="forget" data-pid="${r.pid}">Forget</button>`
                : (t && t.armed ? `<button data-act="disarm" data-pid="${r.pid}">Disarm</button> ` : "") +
                  `<button data-act="stop" data-pid="${r.pid}">Stop</button>`;
            out.push(line(esc(r.name), acts));
            if (!r.alive) {
                out.push(`<div class="small">ended without removing its status file</div>`);
                continue;
            }
            if (t) {  // armed (interfaces.md, Section 15.6): its state, then its bar, each line always there
                out.push(armedLines(t, r.streams || [], stale, why));
                continue;
            }"""),
rep("""    function showFinished(list, dir) {""",
"""    // An armed recorder's two lines of fixed room: its state (waiting, or the event with its length so far, its bursts
    // and its missed frames) and the bar, the time since the event's last trigger against the time after it, as the
    // recorder reports it (record.trigger.progress), empty while it waits.
    function armedLines(t, streams, stale, why) {
        const how = t.mode === "once" ? "once" : "repeatedly";
        let st;
        if (stale) st = "-";
        else if (t.event !== null && t.event !== undefined) {
            const missed = streams.reduce((a, s) => a + (s.frames_missed || 0), 0);
            st = `Event ${esc(t.event)}: ${box(runDur(t.event_seconds), 12)}, ${box(t.bursts, 4)} burst` +
                 (t.bursts === 1 ? "" : "s") + (missed ? `, <span class="status-warning">${missed} missed frames</span>` : "") +
                 (t.armed ? "" : ", disarmed");
        } else if (!t.trigger_on) st = `<span class="status-warning">Armed ${how}, but no trigger is set in the engine</span>`;
        else st = `Armed ${how}, waiting for a trigger; ${box(t.events, 4)} event` + (t.events === 1 ? "" : "s") + " so far";
        const p = !stale && typeof t.progress === "number" ? Math.min(Math.max(t.progress, 0), 1) : 0;
        const since = !stale && typeof t.progress === "number" ? fix(t.progress * t.post_seconds, 1) : "-";
        const errors = streams.filter(s => s.error).map(s => `<div class="small msg-line status-error" title="${esc(s.error)}">` +
                                                         `${esc(s.error)}</div>`).join("");
        return `<div class="small msg-line"${why}>${st}</div>` +
               `<div class="small rec-bar"${why}><progress max="1" value="${p}"></progress> ` +
               `${box(since, 6)} of ${esc(fix(t.post_seconds, 1))} s</div>` + errors;
    }

    function showFinished(list, dir) {"""),

# a changed field: the trigger goes with the message when a trigger field changed
rep("""    // A changed setting is stored by the gateway; one that a field shown cannot give is named and not sent.
    function changed() {
        fields();
        filteredChoices();  // a filtered stream left while no filter is on leaves the list
        const problems = fieldProblems();
        if (problems) {
            refuse(problems);
            return;
        }
        ownMsg = null;
        showMsg();
        if (send(settings())) markSent();
    }""",
"""    // A changed setting is stored by the gateway; one that a field shown cannot give is named and not sent. A change of
    // a trigger field sends the whole trigger, which makes it the panel's own (recording.md, Section 7.9).
    function changed(ev) {
        fields();
        filteredChoices();  // a filtered stream left while no filter is on leaves the list
        const problems = fieldProblems();
        if (problems) {
            refuse(problems);
            return;
        }
        ownMsg = null;
        showMsg();
        const m = settings();
        if (ev && ev.target && TRIG[ev.target.id] !== undefined) m.trigger = trigger();
        if (send(m)) markSent();
    }"""),
rep("""    FORM.forEach(id => {
        $r(id).addEventListener("change", changed);""",
"""    FORM.forEach(id => {
        $r(id).addEventListener("change", ev => changed(Object.assign({target: $r(id)}, ev)));"""),
# the arm buttons
rep("""    $r("rec-running").addEventListener("click", onListClick);""",
"""    // Arm once and Arm repeatedly (recording.md, Section 7.6): the name is the events' prefix, kept for the next arming.
    for (const [id, mode] of [["rec-arm-once", "once"], ["rec-arm-repeat", "repeat"]])
        $r(id).addEventListener("click", () => {
            const problems = fieldProblems();
            if (problems) {
                refuse(problems);
                return;
            }
            ownMsg = null;
            showMsg();
            if (send(Object.assign(settings(), {action: "arm", mode, name: $r("rec-name").value.trim()}))) markSent();
        });
    $r("rec-running").addEventListener("click", onListClick);"""),
rep("""        ["rec-box", "rec-done-box"].forEach(id => {""", """        ["rec-box", "rec-trig-box", "rec-done-box"].forEach(id => {"""),
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
