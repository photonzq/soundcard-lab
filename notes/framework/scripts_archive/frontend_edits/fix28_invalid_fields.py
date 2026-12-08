"""Usability review 2.8: empty or invalid fields are named instead of being dropped or replaced by a default. The pages
check their number fields (empty, or outside min and max) before sending and say which field to correct, next to the
button; the gateway no longer drops a malformed request in silence but reports it in the state (request_message),
which the shared header shows on every page. Argument: the frontend folder."""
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


CHECK_JS = '''// Number fields left empty or outside their min and max: their labels, so that the page names what to correct instead
// of sending nothing or a default (usability review 2.8). Hidden and disabled fields do not count.
function badFields(ids) {
    const label = id => {
        const l = document.querySelector(`label[for="${id}"]`);
        return (l && l.textContent && l.textContent.trim()) || id;
    };
    return ids.filter(id => {
        const el = $(id);
        if (!el || el.hidden || el.disabled) return false;
        if (String(el.value).trim() === "" || !Number.isFinite(parseFloat(el.value))) return true;
        return typeof el.checkValidity === "function" && !el.checkValidity();
    }).map(label);
}

function fieldNote(id, bad) {
    $(id).textContent = bad.length ? `Enter a valid value for: ${bad.join(", ")}.` : "";
    $(id).className = "small" + (bad.length ? " status-error" : "");
    return bad.length === 0;
}
'''

patch("web/index.html", [
    ('''            <div class="buttons"><button id="tone-toggle">Start</button></div>
            <p id="tone-state" class="small value"></p>''',
     '''            <div class="buttons"><button id="tone-toggle">Start</button></div>
            <p id="tone-msg" class="small"></p>
            <p id="tone-state" class="small value"></p>'''),
    ('''            <div class="buttons"><button id="src-start">Start</button></div>''',
     '''            <div class="buttons"><button id="src-start">Start</button></div>
            <p id="src-msg" class="small"></p>'''),
    ('''                    <input id="m-harm" type="number" min="1" max="50" step="1" value="9">
                </div>''',
     '''                    <input id="m-harm" type="number" min="1" max="50" step="1" value="9">
                </div>
                <p id="m-msg" class="small"></p>'''),
])

SRC_NUM = ('["src-freq", "src-freq2", "src-level", "src-value", "src-duty", "src-phase", "src-length", "src-fade", '
           '"src-repeat", "src-order", "src-seed", "src-ramp"]')

patch("web/app.js", [
    ('''function sendTone(on) {
    const mask = outputMask();''',
     CHECK_JS + '''
function sendTone(on) {
    if (on && !fieldNote("tone-msg", badFields(["freq", "level"]))) return;
    if (!on) fieldNote("tone-msg", []);
    const mask = outputMask();'''),
    ('''function startSource() {
    const m = sourceMessage();''',
     f'''function startSource() {{
    if (!fieldNote("src-msg", badFields({SRC_NUM}))) return;
    const m = sourceMessage();'''),
    ('''"tpcond", "tpmin", "tpmax", "tgtone", "tgphase"].forEach(id => $(id).addEventListener("change", () => {
    if (!state || state.scope.run_state === "running") scopeFrame = null;''',
     '''"tpcond", "tpmin", "tpmax", "tgtone", "tgphase"].forEach(id => $(id).addEventListener("change", () => {
    const bad = badFields(["tlevel", "thyst", "tholdoff", "twlow", "twhigh", "tpmin", "tpmax", "tgphase"].filter(f => f === id));
    if (bad.length) { showReply("scope-msg", `refused here: enter a valid value for ${bad.join(", ")}`); return; }
    if (!state || state.scope.run_state === "running") scopeFrame = null;'''),
    ('''["m-flo", "m-fhi", "m-harm"].forEach(id => $(id).addEventListener("change", sendMeasure));''',
     '''["m-flo", "m-fhi", "m-harm"].forEach(id => $(id).addEventListener("change", () => {
    if (fieldNote("m-msg", badFields(["m-flo", "m-fhi", "m-harm"]))) sendMeasure();
}));'''),
])

patch("gateway.py", [
    ('''        t = self.tone
        if "freq_hz" in m:
            t["requested_freq_hz"] = float(m["freq_hz"])''',
     '''        t = self.tone
        if "freq_hz" in m:  # an empty field arrives as null: kept as not a number, and said so below
            t["requested_freq_hz"] = _num(m["freq_hz"], math.nan)'''),
    ('''        if "dbfs" in m:
            t["dbfs"] = float(m["dbfs"])''',
     '''        if "dbfs" in m:
            t["dbfs"] = _num(m["dbfs"], math.nan)'''),
    ('''                        try:
                            await gw.handle(m)
                        except (TypeError, ValueError, KeyError, IndexError):
                            pass''',
     '''                        try:
                            await gw.handle(m)
                        except (TypeError, ValueError, KeyError, IndexError) as e:
                            # a malformed request is not dropped in silence: the shared header shows this on every page
                            gw.request_message = (f"{time.strftime('%H:%M:%S')}: a {m.get('type', 'page')} request "
                                                  f"was not understood ({type(e).__name__}: {e})")
                            gw.state_dirty = True'''),
    ('''             "counters_message": self.counters_message,''',
     '''             "counters_message": self.counters_message, "request_message": self.request_message,'''),
    ('''        self.counters_message = ""''',
     '''        self.request_message = ""  # the last page request the gateway could not understand, with its time
        self.counters_message = ""'''),
])

patch("web/header.js", [
    ('''    let lastState = null;
    function show(m) {
        lastState = m;''',
     '''    let lastState = null, lastRequestMessage = "";
    function show(m) {
        lastState = m;
        // a page request the gateway could not understand, said once on every page (usability review 2.8)
        if (m.request_message && m.request_message !== lastRequestMessage) {
            lastRequestMessage = m.request_message;
            say(m.request_message, false);
        }'''),
])

LOCKIN_IDS = {
    "li-set": ('["li-a", "li-b", "li-refn", "li-freq", "li-harm", "li-phase", "li-tau", "li-periods"]', "li-msg"),
}

patch("web/lockin.js", [
    ('''// Each panel's own reply from the gateway (usability review 2.2)''',
     CHECK_JS.replace("function fieldNote(id, bad) {\n    $(id).textContent = bad.length ? `Enter a valid value for: ${bad.join(\", \")}.` : \"\";\n    $(id).className = \"small\" + (bad.length ? \" status-error\" : \"\");\n    return bad.length === 0;\n}\n",
                      '''// A page note in a panel's reply line, kept for 8 s against the gateway's replies, which showReplies writes there.
const notes = {};
function fieldNote(id, bad) {
    if (!bad.length) { delete notes[id]; return true; }
    notes[id] = {text: `Enter a valid value for: ${bad.join(", ")}.`, at: Date.now()};
    $(id).textContent = notes[id].text;
    $(id).className = "small status-error";
    return false;
}
''') + '''
// Each panel's own reply from the gateway (usability review 2.2)'''),
    ('''function reply(id, text, hint) {
    const bad = isRefusal(text);''',
     '''function reply(id, text, hint) {
    if (notes[id] && Date.now() - notes[id].at < 8000) return;  // the page's own note about a field stays a while
    const bad = isRefusal(text);'''),
    ('''function sendDemod(action, extra) {''',
     '''function sendDemod(action, extra) {
    if (action === "set" && !fieldNote("li-msg", badFields(["li-a", "li-b", "li-refn", "li-freq", "li-harm", "li-phase",
                                                             "li-tau", "li-periods"]))) return;'''),
    ('''$("li-c-set").addEventListener("click", () => send({type: "lockin", action: "ctl_set", settings: {''',
     '''$("li-c-set").addEventListener("click", () => fieldNote("li-c-msg", badFields(["li-c-tone", "li-c-sp", "li-c-kp", "li-c-ki",
    "li-c-min", "li-c-max", "li-c-slew"])) && send({type: "lockin", action: "ctl_set", settings: {'''),
    ('''$("li-f-set").addEventListener("click", () => send({type: "lockin", action: "fast_set", index: fbIndex(), settings: {''',
     '''$("li-f-set").addEventListener("click", () => fieldNote("li-f-msg", badFields(["li-f-in", "li-f-tone", "li-f-freq",
    "li-f-harm", "li-f-phase", "li-f-tau"])) && send({type: "lockin", action: "fast_set", index: fbIndex(), settings: {'''),
])

patch("web/generator.html", [
    ('''    <p id="d-state" class="small value"></p>''',
     '''    <p id="d-msg" class="small"></p>
    <p id="d-state" class="small value"></p>'''),
])

patch("web/generator.js", [
    ('''function dialogMessage() {''',
     CHECK_JS + '''
// The source dialog's number fields, checked before anything is sent; and a note when the multitone list holds more
// than the four tones the engine plays.
const DIALOG_NUM = ["d-freq", "d-freq2", "d-level", "d-value", "d-duty", "d-phase", "d-length", "d-fade", "d-repeat",
                    "d-order", "d-seed", "d-ramp", "d-bperiod", "d-bon"];
function dialogOk() {
    if (!fieldNote("d-msg", badFields(DIALOG_NUM))) return false;
    const n = $("d-tones").value.split(/[\\s,;]+/).filter(x => x).length;
    if ($("d-kind").value === "multitone" && n > 4) {
        $("d-msg").textContent = `Only the first four of the ${n} tones are played.`;
        $("d-msg").className = "small status-warning";
    }
    return true;
}

function dialogMessage() {'''),
    ('''    $(id).addEventListener("change", () => send(dialogMessage())));''',
     '''    $(id).addEventListener("change", () => { if (dialogOk()) send(dialogMessage()); }));'''),
    ('''    else send(Object.assign(dialogMessage(), {on: true}));''',
     '''    else if (dialogOk()) send(Object.assign(dialogMessage(), {on: true}));'''),
    ('''$("d-burst").addEventListener("click", () => send(Object.assign(dialogMessage(), {burst: true})));''',
     '''$("d-burst").addEventListener("click", () => { if (dialogOk()) send(Object.assign(dialogMessage(), {burst: true})); });'''),
])
