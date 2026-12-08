"""Usability review 2.9: the tone with no output ticked says so (as sources do) and the last output box of a playing
tone cannot be unticked; cancelling an output change puts the dropdowns back at once; Refresh the device list says how
many devices it found; Stop output names the gateway when the gateway is the one unreachable; the consent text for
Windows' enhancements reads as one sentence. Argument: the frontend folder."""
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
    # the tone without an output
    ('''    const mask = outputMask();
    // The engine reads a mask of 0 as every channel, so a tone with no output ticked is switched off instead.
    if (mask === 0) on = false;''',
     '''    const mask = outputMask();
    // The engine reads a mask of 0 as every channel, so a tone with no output ticked is not started; the page says so,
    // as it does for the sources.
    if (mask === 0 && on && document.querySelectorAll("#outs input").length > 0) {
        $("tone-msg").textContent = "Tick at least one output.";
        $("tone-msg").className = "small status-error";
        return;
    }
    if (mask === 0) on = false;'''),
    ('''        cb.addEventListener("change", () => { if (state && state.tone.on) sendTone(true); });''',
     '''        cb.addEventListener("change", () => {
            if (state && state.tone.on && outputMask() === 0) {  // a playing tone keeps at least one output
                cb.checked = true;
                $("tone-msg").textContent = "The tone keeps at least one output; Stop switches it off.";
                $("tone-msg").className = "small";
                return;
            }
            if (state && state.tone.on) sendTone(true);
        });'''),
    # cancelling an output change
    ('''    if (playing && !confirm("Changing the output stops the tone and the signal sources. Change it?")) {
        showDevices(state);  // back to the output in use
        return;
    }''',
     '''    if (playing && !confirm("Changing the output stops the tone and the signal sources. Change it?")) {
        // back to the output in use at once: the dropdowns are not refilled while they have focus, so let go of it
        if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
        showDevices(state);
        return;
    }'''),
    # the consent text
    ('''        if (!confirm(`Switch off Windows' audio enhancements for ${dev}?\\n\\nThis changes a Windows setting that " +
                     "applies to every program using this device, until you restore it here or the engine closes. " +
                     "The engine notes the old value first, puts it back if the switch does not help, and puts it " +
                     "back at its next start if it stopped unexpectedly.`)) return;''',
     '''        if (!confirm(`Switch off Windows' audio enhancements for ${dev}?\\n\\nThis changes a Windows setting that ` +
                     "applies to every program using this device, until you restore it here or the engine closes. " +
                     "The engine notes the old value first, puts it back if the switch does not help, and puts it " +
                     "back at its next start if it stopped unexpectedly.")) return;'''),
    # the device list refresh
    ('''for (const id of ["in-refresh", "out-refresh"]) $(id).addEventListener("click", () => send({type: "devices", action: "refresh"}));''',
     '''// Refresh the device list: the page notes the list's count of refreshes and says what the new list holds once it comes.
let refreshAsked = null, refreshNote = null;
for (const id of ["in-refresh", "out-refresh"]) $(id).addEventListener("click", () => {
    refreshAsked = state && state.devices ? state.devices.refreshes : 0;
    send({type: "devices", action: "refresh"});
});'''),
    ('''    $("proc-reply").textContent = m.input_message || "";''',
     '''    if (refreshAsked !== null && m.devices && m.devices.refreshes > refreshAsked) {
        refreshNote = {text: `Device list refreshed: ${m.devices.inputs.length} inputs, ${m.devices.outputs.length} ` +
                             "outputs.", at: Date.now()};
        refreshAsked = null;
    }
    const note = refreshNote && Date.now() - refreshNote.at < 6000 ? " " + refreshNote.text : "";
    $("proc-reply").textContent = (m.input_message || "") + note;'''),
    ('''        $("out-reply").textContent = m.output_message || "";''',
     '''        $("out-reply").textContent = (m.output_message || "") +
            (refreshNote && Date.now() - refreshNote.at < 6000 ? " " + refreshNote.text : "");'''),
])

patch("web/header.js", [
    ('''            if (id === request) say("Could not reach the engine.", false);''',
     '''            if (id === request) say("Could not reach the gateway.", false);  // the fetch itself failed'''),
])
