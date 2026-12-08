"""Usability review 2.7: the FRA page's header shows the gateway's status as every page does, so that warnings such as
breaks in the input appear where sweeps are run; the FRA's own state goes into the setup panel and names what is
missing (the input, the output, or both) or that the rates differ. Argument: the frontend folder."""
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


patch("web/fra.js", [
    ('''    if (available) {
        const inputMode = ins.processing.mode === "exclusive" ? "exclusive" :
            ins.processing.raw_active ? "shared raw" : "shared processed";
        el("devices").textContent = (external ? "" : outs.device + " → ") + ins.device + " (" + inputMode + ")";
        endpoint.className = incompatible ? "status-warning" : "status-ok";
        endpoint.textContent = incompatible ? "Input and output rates differ" :
            "Connected · " + (ins.rate / 1000).toLocaleString() + " kHz";
    } else {
        el("devices").textContent = "Open the input and output from Scope and spectrum.";
        endpoint.className = "status-error";
        endpoint.textContent = socket?.readyState !== WebSocket.OPEN ? "Gateway disconnected" :
            deviceState?.engine && !deviceState.fra_available ? "FRA unavailable on this engine" : "Waiting for audio streams";
    }''',
     '''    // The header gives the gateway's status as on every page (warnings such as breaks in the input included); the
    // setup panel says what the FRA has, or what it lacks (usability review 2.7).
    if (socket?.readyState !== WebSocket.OPEN || !deviceState) {
        endpoint.className = "status-error";
        endpoint.textContent = "the gateway is not reachable; retrying";
    } else {
        endpoint.className = "status-" + (deviceState.level || "ok");
        endpoint.textContent = deviceState.status || "";
    }
    const devices = el("devices");
    if (available) {
        const inputMode = ins.processing.mode === "exclusive" ? "exclusive" :
            ins.processing.raw_active ? "shared raw" : "shared processed";
        devices.textContent = (external ? "" : outs.device + " → ") + ins.device + " (" + inputMode + "), " +
            (incompatible ? `rates differ: output ${outs.rate} Hz, input ${ins.rate} Hz` : `${ins.rate} Hz`);
        devices.className = "small" + (incompatible ? " status-warning" : "");
    } else {
        const missing = deviceState?.engine && !deviceState.fra_available ? "This engine offers no FRA." :
            !ins && !outs ? "No input and no output stream: open both from Scope and spectrum." :
            !ins ? "No input stream: open it from Scope and spectrum." :
            "No output stream: open it from Scope and spectrum.";
        devices.textContent = socket?.readyState !== WebSocket.OPEN ? "The gateway is not reachable." : missing;
        devices.className = "small status-error";
    }'''),
])
