"""Open / Reopen on the pages: a stream opened when none is open (framework_plan.md, Section 62).

The Reopen button of the main page's Input and Output panels and of the Generator page (Section 61) is also enabled
while no stream is open and the device list holds a device, and reads "Open" then; it opens the device selected in the
Device list, in the mode shown, as choosing it there does (the list cannot: a device already selected changes nothing
when chosen again), without the question about the tone and the sources, which nothing plays then. After a loss it reads "Reopen" and the input's asks first, as before. Its width stays one, so that
the label's change moves nothing. The checks follow.

Run from the repository's root:  python notes/framework/scripts_archive/device_loss/page_no_device.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
WEB = ROOT / "frontend" / "web"
CHECKS = ROOT / "frontend" / "checks"

IN_TITLE_OLD = ("Opens the same input device again, in the mode shown, after it was disconnected or failed; enabled only "
                "then. The results kept since then are replaced by new ones.")
IN_TITLE = ("Opens the device selected in the Device list, in the mode shown: when no input is open (Open), or after the "
            "input device was disconnected or failed (Reopen); enabled only then. After a loss, the results kept since "
            "are replaced by new ones.")
OUT_TITLE_OLD = ("Opens the same output device again, in the mode shown, after it was disconnected or failed; enabled only "
                 "then.")
OUT_TITLE = ("Opens the device selected in the Device list, in the mode shown: when no output is open (Open), or after "
             "the output device was disconnected or failed (Reopen); enabled only then.")


def edit(path, pairs):
    s = path.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        assert s.count(old) == 1, (path.name, old[:80])
        s = s.replace(old, new)
    path.write_bytes(s.encode("utf-8"))
    print("edited", path.relative_to(ROOT))


SHOW_OLD = """// Reopen (plan Section 61): enabled while a stream is lost or failed, the engine running on with its results; it opens
// the same device in the mode shown again.
const streamGone = s => !!s && (s.state === "device lost" || s.state === "error");
function showReopen(id, s) {
    const el = $(id);
    if (!el) return;
    const gone = streamGone(s);
    if (el.disabled !== !gone) el.disabled = !gone;
}"""
SHOW_NEW = """// Open / Reopen (plan Sections 61 and 62): enabled while a stream is lost or failed, the engine running on with its
// results ("Reopen"), and while none is open and the device list holds a device ("Open"); it opens the device selected
// in the Device list, in the mode shown, as choosing it there does: the list cannot, since a device already selected
// changes nothing when chosen again.
const streamGone = s => !!s && (s.state === "device lost" || s.state === "error");
function showReopen(id, s, devices) {
    const el = $(id);
    if (!el) return;
    const on = streamGone(s) || (!s && (devices || []).length > 0);
    if (el.disabled !== !on) el.disabled = !on;
    const label = s ? "Reopen" : "Open";
    if (el.textContent !== label) el.textContent = label;
}"""

edit(WEB / "index.html", [
    (f'<button id="in-reopen" type="button" disabled title="{IN_TITLE_OLD}">Reopen</button>',
     f'<button id="in-reopen" type="button" disabled title="{IN_TITLE}">Open</button>'),
    (f'<button id="out-reopen" type="button" disabled title="{OUT_TITLE_OLD}">Reopen</button>',
     f'<button id="out-reopen" type="button" disabled title="{OUT_TITLE}">Open</button>'),
])
edit(WEB / "generator.html", [
    (f'<button type="button" id="out-reopen" disabled title="{OUT_TITLE_OLD}">Reopen</button>',
     f'<button type="button" id="out-reopen" disabled title="{OUT_TITLE}">Open</button>'),
])
for css, ids in [("index.css", "#in-reopen, #out-reopen"), ("generator.css", "#out-reopen")]:
    p = WEB / css
    s = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    if "reopen" not in s:
        s = s.rstrip() + nl + f"/* Open and Reopen keep one width, so that the label's change moves nothing (plan Section 62). */{nl}{ids} {{ min-width: 5.5em; }}{nl}"
        p.write_bytes(s.encode("utf-8"))
        print("edited", p.relative_to(ROOT))

edit(WEB / "app.js", [
    (SHOW_OLD, SHOW_NEW),
    ("""    showReopen("in-reopen", m.input);
    showReopen("out-reopen", m.output);""",
     """    showReopen("in-reopen", m.input, (m.devices || {}).inputs);
    showReopen("out-reopen", m.output, (m.devices || {}).outputs);"""),
    ("""$("in-device").addEventListener("change", () => {
    const id = $("in-device").value;
    if (!onLinux(state)) return reopenInput($("in-mode").value, id);
    reopenInput(cardId(state.devices ? state.devices.inputs : [], id) ? "exclusive" : "default", id);
});""",
     """// The device selected with its mode: on Linux a card with exclusive mode and PipeWire's default with shared mode.
function selectedInput() {
    const id = $("in-device").value;
    if (!onLinux(state)) return {action: $("in-mode").value, device: id};
    return {action: cardId(state.devices ? state.devices.inputs : [], id) ? "exclusive" : "default", device: id};
}
$("in-device").addEventListener("change", () => {
    const s = selectedInput();
    reopenInput(s.action, s.device);
});"""),
    ("""$("in-reopen").addEventListener("click", () => {
    const dev = state && state.input ? state.input.device : "the input device";
    if (!confirm(`Reopen ${dev}?\\n\\nThe results kept since the device was lost (the scope, the spectrum, the ` +
                 "measurements and an FRA run) are replaced by new ones: save what you need first.")) return;
    send({type: "input", action: $("in-mode").value});  // no device: the same one
});
$("out-reopen").addEventListener("click", () => send({type: "output", mode: $("out-mode").value, device: ""}));""",
     """$("in-reopen").addEventListener("click", () => {
    if (state && state.input && !confirm(`Reopen ${state.input.device}?\\n\\nThe results kept since the device was lost ` +
        "(the scope, the spectrum, the measurements and an FRA run) are replaced by new ones: save what you need first."))
        return;
    send(Object.assign({type: "input"}, selectedInput()));  // the device selected, the lost one unless changed
});
$("out-reopen").addEventListener("click", () => send(Object.assign({type: "output"}, selectedOutput("device"))));"""),
    ("""    let mode = $("out-mode").value, device = $("out-device").value;
    if (onLinux(state)) {
        const list = state.devices ? state.devices.outputs : [];
        if (how === "device") mode = cardId(list, device) ? "exclusive" : "shared";
        else device = linuxDevice(list, $("out-device"), mode === "exclusive");
    }
    send({type: "output", mode, device});
}""",
     """    send(Object.assign({type: "output"}, selectedOutput(how)));
}

// The device selected with its mode (how: "device" when the device was chosen, "mode" when the mode was); on Linux a
// card with exclusive mode and PipeWire's default with shared mode.
function selectedOutput(how) {
    let mode = $("out-mode").value, device = $("out-device").value;
    if (onLinux(state)) {
        const list = state.devices ? state.devices.outputs : [];
        if (how === "device") mode = cardId(list, device) ? "exclusive" : "shared";
        else device = linuxDevice(list, $("out-device"), mode === "exclusive");
    }
    return {mode, device};
}"""),
])
edit(WEB / "generator.js", [
    (SHOW_OLD, SHOW_NEW),
    ("""    showReopen("out-reopen", m.output);""", """    showReopen("out-reopen", m.output, (m.devices || {}).outputs);"""),
    ("""$("out-reopen").addEventListener("click", () => send({type: "output", mode: $("out-mode").value, device: ""}));""",
     """$("out-reopen").addEventListener("click", () => send(Object.assign({type: "output"}, selectedOutput("device"))));"""),
    ("""    let mode = $("out-mode").value, device = $("out-device").value;
    if (onLinux(state)) {
        const list = state.devices ? state.devices.outputs : [];
        if (how === "device") mode = cardId(list, device) ? "exclusive" : "shared";
        else device = linuxOutDevice(list, $("out-device"), mode === "exclusive");
    }
    send({type: "output", mode, device});
}""",
     """    send(Object.assign({type: "output"}, selectedOutput(how)));
}

// The device selected with its mode (how: "device" when the device was chosen, "mode" when the mode was); on Linux a
// card with exclusive mode and PipeWire's default with shared mode.
function selectedOutput(how) {
    let mode = $("out-mode").value, device = $("out-device").value;
    if (onLinux(state)) {
        const list = state.devices ? state.devices.outputs : [];
        if (how === "device") mode = cardId(list, device) ? "exclusive" : "shared";
        else device = linuxOutDevice(list, $("out-device"), mode === "exclusive");
    }
    return {mode, device};
}"""),
])

# the checks: the lost case now sends the device selected; the none case enables "Open"
edit(CHECKS / "page_logic_check.js", [
    ("""check("  then sends the input in the mode shown, on the same device (1 = yes)",
      reIn && reIn.action === elements["in-mode"].value && reIn.device === undefined ? 1 : 0, 1, 0);""",
     """check("  then sends the input in the mode shown, on the device selected (1 = yes)",
      reIn && reIn.action === elements["in-mode"].value && reIn.device === elements["in-device"].value ? 1 : 0, 1, 0);
check("  the button reads Reopen after a loss (1 = yes)", elements["in-reopen"].textContent === "Reopen" ? 1 : 0, 1, 0);"""),
    ("""check("  and sends the output in the mode shown, on the same device (1 = yes)",
      reOut && reOut.device === "" && reOut.mode === elements["out-mode"].value ? 1 : 0, 1, 0);""",
     """check("  and sends the output in the mode shown, on the device selected (1 = yes)",
      reOut && reOut.device === elements["out-device"].value && reOut.mode === elements["out-mode"].value ? 1 : 0, 1, 0);"""),
    ("""check("Reopen: disabled again once both run (1 = yes)",
      elements["in-reopen"].disabled === true && elements["out-reopen"].disabled === true ? 1 : 0, 1, 0);""",
     """check("Reopen: disabled again once both run (1 = yes)",
      elements["in-reopen"].disabled === true && elements["out-reopen"].disabled === true ? 1 : 0, 1, 0);
// no input open, the device list holding one (plan Section 62): "Open", which opens the device selected
const noIn = JSON.parse(JSON.stringify(state0));
delete noIn.input;
noIn.devices = {inputs: [{id: "in-1", name: "USB interface", in_use: false}], outputs: [], refreshes: 2};
deliver(JSON.stringify(noIn));
check("Open: enabled while no input is open and the list holds a device, and reads Open (1 = yes)",
      elements["in-reopen"].disabled === false && elements["in-reopen"].textContent === "Open" ? 1 : 0, 1, 0);
nReopen = sent.length;
const qOpen = confirms.length;
fire("in-reopen");
const opened = sent.slice(nReopen).filter(m => m.type === "input").pop();
check("  it opens the device selected without asking (1 = yes)",
      opened && opened.device === elements["in-device"].value && confirms.length === qOpen ? 1 : 0, 1, 0);
noIn.devices.inputs = [];
deliver(JSON.stringify(noIn));
check("  and stays disabled while the list holds none (1 = yes)", elements["in-reopen"].disabled === true ? 1 : 0, 1, 0);
deliver(JSON.stringify(state0));"""),
])
edit(CHECKS / "generator_page_check.js", [
    ("""    check("  and sends the output in the mode shown, on the same device (1 = yes)",
          re && re.device === "" && re.mode === elements["out-mode"].value ? 1 : 0, 1, 0);""",
     """    check("  and sends the output in the mode shown, on the device selected (1 = yes)",
          re && re.device === elements["out-device"].value && re.mode === elements["out-mode"].value ? 1 : 0, 1, 0);"""),
])
