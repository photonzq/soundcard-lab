"""Reopen on the pages after a lost device (framework_plan.md, Section 61).

index.html and app.js: a Reopen button in the main page's Input panel and in its Output panel, beside "Refresh the
device list", enabled only while that stream is "device lost" or "error" (the engine runs on with its results). Input:
asks first, since the results kept since the loss are replaced by new ones, then sends the input in its mode on the
same device; Output: sends the output in its mode on the same device. generator.html and generator.js: the same for
the output.

Run from the repository's root:  python notes/framework/scripts_archive/device_loss/page_device_loss.py
"""
from pathlib import Path

WEB = Path(__file__).resolve().parents[4] / "frontend" / "web"

IN_TITLE = ("Opens the same input device again, in the mode shown, after it was disconnected or failed; enabled only "
            "then. The results kept since then are replaced by new ones.")
OUT_TITLE = ("Opens the same output device again, in the mode shown, after it was disconnected or failed; enabled only "
             "then.")

JS_COMMON = '''
// Reopen (plan Section 61): enabled while a stream is lost or failed, the engine running on with its results; it opens
// the same device in the mode shown again.
const streamGone = s => !!s && (s.state === "device lost" || s.state === "error");
function showReopen(id, s) {
    const el = $(id);
    if (!el) return;
    const gone = streamGone(s);
    if (el.disabled !== !gone) el.disabled = !gone;
}
'''


def edit(name, pairs):
    p = WEB / name
    s = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        assert s.count(old) == 1, (name, old[:80])
        s = s.replace(old, new)
    p.write_bytes(s.encode("utf-8"))
    print("edited", name)


edit("index.html", [
    ('<button id="in-refresh">Refresh the device list</button></div>',
     f'<button id="in-refresh">Refresh the device list</button><button id="in-reopen" type="button" disabled title="{IN_TITLE}">Reopen</button></div>'),
    ('<div class="buttons"><button id="out-refresh">Refresh the device list</button></div>',
     f'<div class="buttons"><button id="out-refresh">Refresh the device list</button><button id="out-reopen" type="button" disabled title="{OUT_TITLE}">Reopen</button></div>'),
])
edit("generator.html", [
    ('<div class="buttons"><button type="button" id="out-refresh">Refresh the device list</button></div>',
     f'<div class="buttons"><button type="button" id="out-refresh">Refresh the device list</button><button type="button" id="out-reopen" disabled title="{OUT_TITLE}">Reopen</button></div>'),
])
edit("app.js", [
    ("""function showDevices(m) {
    const dv = m.devices || {inputs: [], outputs: []};""",
     JS_COMMON.lstrip("\n") + """
function showDevices(m) {
    showReopen("in-reopen", m.input);
    showReopen("out-reopen", m.output);
    const dv = m.devices || {inputs: [], outputs: []};"""),
    ("""$("out-mode").addEventListener("change", () => sendOutput("mode"));
$("out-device").addEventListener("change", () => sendOutput("device"));""",
     """$("out-mode").addEventListener("change", () => sendOutput("mode"));
$("out-device").addEventListener("change", () => sendOutput("device"));
$("in-reopen").addEventListener("click", () => {
    const dev = state && state.input ? state.input.device : "the input device";
    if (!confirm(`Reopen ${dev}?\\n\\nThe results kept since the device was lost (the scope, the spectrum, the ` +
                 "measurements and an FRA run) are replaced by new ones: save what you need first.")) return;
    send({type: "input", action: $("in-mode").value});  // no device: the same one
});
$("out-reopen").addEventListener("click", () => send({type: "output", mode: $("out-mode").value, device: ""}));"""),
])
edit("generator.js", [
    ("""function showOutputDevice(m) {
    const sel = $("out-device"), outMode = $("out-mode");
    if (!sel || !outMode) return;""",
     JS_COMMON.lstrip("\n") + """
function showOutputDevice(m) {
    showReopen("out-reopen", m.output);
    const sel = $("out-device"), outMode = $("out-mode");
    if (!sel || !outMode) return;"""),
    ("""$("out-device").addEventListener("change", () => sendOutput("device"));""",
     """$("out-device").addEventListener("change", () => sendOutput("device"));
$("out-reopen").addEventListener("click", () => send({type: "output", mode: $("out-mode").value, device: ""}));"""),
])
