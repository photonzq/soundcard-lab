"""The Rate lists of the input and the output on the main page and the Generator page (interfaces.md, Section 17.6):
the rows in index.html and generator.html, rates.js loaded before the pages' scripts, and in app.js and generator.js
the lists filled from the device list (ScmRates.fill) and a rate chosen sent as `rate` with the `input` or `output`
message, which reopens the direction in exclusive mode on the same device. Each anchor must occur exactly once; the
files' line endings are kept. Argument: the repository root.

    python edit_pages_rate.py <repository root>"""
import sys
from pathlib import Path

WEB = Path(sys.argv[1]).resolve() / "frontend" / "web"


def edit(name, pairs):
    p = WEB / name
    b = p.read_bytes()
    nl = "\r\n" if b"\r\n" in b else "\n"
    t = b.decode("utf-8").replace(nl, "\n")
    for old, new in pairs:
        if t.count(old) != 1:
            raise SystemExit(f"{name}: anchor found {t.count(old)} times: {old[:70]!r}")
        t = t.replace(old, new, 1)
    p.write_bytes(t.replace("\n", nl).encode("utf-8"))
    print(f"{name}: {len(pairs)} edits")


edit("index.html", [
    ("""                    <option value="exclusive" title="This program alone uses the device, without Windows' mixing or effects">Exclusive</option>
                </select>
            </div>""",
     """                    <option value="exclusive" title="This program alone uses the device, without Windows' mixing or effects">Exclusive</option>
                </select>
                <label for="in-rate">Rate</label>
                <select id="in-rate"></select>
            </div>"""),
    ("""                <select id="out-mode">
                    <option value="shared">Shared</option>
                    <option value="exclusive">Exclusive</option>
                </select>
            </div>""",
     """                <select id="out-mode">
                    <option value="shared">Shared</option>
                    <option value="exclusive">Exclusive</option>
                </select>
                <label for="out-rate">Rate</label>
                <select id="out-rate"></select>
            </div>"""),
    ("""<script src="/static/app.js"></script>""",
     """<script src="/static/rates.js"></script>
<script src="/static/app.js"></script>"""),
])

edit("generator.html", [
    ("""                <select id="out-mode">
                    <option value="shared">Shared</option>
                    <option value="exclusive">Exclusive</option>
                </select>
            </div>""",
     """                <select id="out-mode">
                    <option value="shared">Shared</option>
                    <option value="exclusive">Exclusive</option>
                </select>
                <label for="out-rate">Rate</label>
                <select id="out-rate"></select>
            </div>"""),
    ("""<script src="/static/generator.js"></script>""",
     """<script src="/static/rates.js"></script>
<script src="/static/generator.js"></script>"""),
])

edit("app.js", [
    # the Input panel's Rate list, with the device in use, also without a stream
    ("""    const usedIn = fillDevices($("in-device"), dv.inputs, "input");  // also without a stream (MAIN-20)
""",
     """    const usedIn = fillDevices($("in-device"), dv.inputs, "input");  // also without a stream (MAIN-20)
    ScmRates.fill($("in-rate"), m.input || null, usedIn);  // the rates it accepts in exclusive mode (Section 17.6)
"""),
    ("""    const usedOut = fillDevices($("out-device"), dv.outputs, "output");  // also without a stream (MAIN-20)
""",
     """    const usedOut = fillDevices($("out-device"), dv.outputs, "output");  // also without a stream (MAIN-20)
    ScmRates.fill($("out-rate"), out || null, usedOut);
"""),
    # the output: a rate chosen reopens it in exclusive mode on the device in use at that rate
    ("""    let mode = $("out-mode").value, device = $("out-device").value;
    if (onLinux(state)) {
        const list = state.devices ? state.devices.outputs : [];
        if (how === "device") mode = cardId(list, device) ? "exclusive" : "shared";
        else device = linuxDevice(list, $("out-device"), mode === "exclusive");
    }
    send({type: "output", mode, device});
}""",
     """    let mode = $("out-mode").value, device = $("out-device").value;
    if (how === "rate") {  // the device in use, in exclusive mode, at the rate chosen (Section 17.6)
        send({type: "output", mode: "exclusive", device, rate: Number($("out-rate").value)});
        return;
    }
    if (onLinux(state)) {
        const list = state.devices ? state.devices.outputs : [];
        if (how === "device") mode = cardId(list, device) ? "exclusive" : "shared";
        else device = linuxDevice(list, $("out-device"), mode === "exclusive");
    }
    send({type: "output", mode, device});
}"""),
    # the input: reopenInput takes a rate too
    ("""function reopenInput(action, device) {""",
     """function reopenInput(action, device, rate) {"""),
    ("""    send(device === undefined ? {type: "input", action} : {type: "input", action, device});
}""",
     """    const msg = {type: "input", action};
    if (device !== undefined) msg.device = device;
    if (rate) msg.rate = rate;  // the exclusive-mode rate to ask (Section 17.6)
    send(msg);
}"""),
    ("""$("out-mode").addEventListener("change", () => sendOutput("mode"));
$("out-device").addEventListener("change", () => sendOutput("device"));""",
     """$("out-mode").addEventListener("change", () => sendOutput("mode"));
$("out-device").addEventListener("change", () => sendOutput("device"));
$("out-rate").addEventListener("change", () => sendOutput("rate"));
// A rate chosen reopens the input on the device in use in exclusive mode at that rate (Section 17.6).
$("in-rate").addEventListener("change", () =>
    reopenInput("exclusive", state && state.input && state.input.device_id ? state.input.device_id : undefined,
                Number($("in-rate").value)));"""),
])

edit("generator.js", [
    ("""    const used = fillOutDevices(sel, dv.outputs);
    const out = m.output;
""",
     """    const used = fillOutDevices(sel, dv.outputs);
    const out = m.output;
    ScmRates.fill($("out-rate"), out || null, used);  // the rates it accepts in exclusive mode (Section 17.6)
"""),
    ("""    let mode = $("out-mode").value, device = $("out-device").value;
    if (onLinux(state)) {
        const list = state.devices ? state.devices.outputs : [];
        if (how === "device") mode = cardId(list, device) ? "exclusive" : "shared";
        else device = linuxOutDevice(list, $("out-device"), mode === "exclusive");
    }
    send({type: "output", mode, device});
}""",
     """    let mode = $("out-mode").value, device = $("out-device").value;
    if (how === "rate") {  // the device in use, in exclusive mode, at the rate chosen (Section 17.6)
        send({type: "output", mode: "exclusive", device, rate: Number($("out-rate").value)});
        return;
    }
    if (onLinux(state)) {
        const list = state.devices ? state.devices.outputs : [];
        if (how === "device") mode = cardId(list, device) ? "exclusive" : "shared";
        else device = linuxOutDevice(list, $("out-device"), mode === "exclusive");
    }
    send({type: "output", mode, device});
}"""),
    ("""$("out-mode").addEventListener("change", () => sendOutput("mode"));
$("out-device").addEventListener("change", () => sendOutput("device"));""",
     """$("out-mode").addEventListener("change", () => sendOutput("mode"));
$("out-device").addEventListener("change", () => sendOutput("device"));
$("out-rate").addEventListener("change", () => sendOutput("rate"));"""),
])
