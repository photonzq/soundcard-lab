"""Usability review 3.1, the Meters page: a panel's value shows "-" once its data stopped coming (the gateway
connection lost, or no meters message or readout for a few intervals), the readout-based panels say "held" while the
main page's spectrum average is held or complete or its scope stopped, the trend adds no point for a frozen or stale
reading, and the toolbar says since when there has been no data. Argument: the frontend folder."""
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


patch("web/meters.js", [
    ('''function send(obj) {''',
     '''// ---- data that stopped coming, and readings that are frozen (usability review 3.1) ---------------------------------
// A reading is "live", "held" (its source still answers but does not change: the main page's spectrum average held or
// complete, or its scope stopped) or "stale" (the gateway connection lost, or nothing from its source for a while). A
// stale value shows as "-", a held one with "held", and the trend takes points only from live readings.
let lastMetersAt = 0, lastReadoutAt = 0, staleSince = null;

function sourceState(src) {
    if (!ws || ws.readyState !== WebSocket.OPEN) return "stale";
    if (src === "meters" || src === "level") {
        const interval = parseFloat($("mt-interval").value) || 0.1;
        return lastMetersAt && Date.now() - lastMetersAt > Math.max(2000, 4000 * interval) ? "stale" : "live";
    }
    if (!lastReadout) return "live";  // nothing yet: the panel shows "-" anyway
    if (Date.now() - lastReadoutAt > 2000) return "stale";
    if (src === "spectrum" && (lastReadout.hold || lastReadout.complete)) return "held";
    if (src === "waveform" && lastReadout.run_state === "stopped") return "held";
    return "live";
}

// Once a second: the panels again (a value that stopped coming becomes "-"), and the toolbar's note.
function checkStale() {
    panels.forEach(render);
    const stale = sourceState("meters") === "stale";
    if (stale && !staleSince) staleSince = lastMetersAt || Date.now();
    if (!stale) staleSince = null;
    if (staleSince) {
        const why = !ws || ws.readyState !== WebSocket.OPEN ? "the gateway is not reachable" : "nothing from the engine";
        $("mt-info").textContent = `no data since ${new Date(staleSince).toTimeString().slice(0, 8)}: ${why}`;
        $("mt-info").className = "small status-error";
    }
}

function send(obj) {'''),
    ('''    const r = READINGS[p.reading];
    let v = null;
    if (r.src === "meters" || r.src === "level") {''',
     '''    const r = READINGS[p.reading];
    let v = null;
    if (sourceState(r.src) === "stale") return null;
    if (r.src === "meters" || r.src === "level") {'''),
    ('''function render(p) {
    const v = valueOf(p);
    p.el.querySelector(".meter-value .num").innerHTML = valueBox(v, p.unit, p.digits);
    drawHistory(p);
}''',
     '''function render(p) {
    const v = valueOf(p);
    p.el.querySelector(".meter-value .num").innerHTML = valueBox(v, p.unit, p.digits);
    const held = v !== null && sourceState(READINGS[p.reading].src) === "held";
    const unit = p.el.querySelector(".meter-value .unit");
    unit.textContent = (p.unit === "ratio" ? "" : p.unit) + (held ? " held" : "");
    unit.className = "unit small" + (held ? " status-warning" : "");
    unit.title = held ? "The main page's average is held or complete, or its scope stopped: this value does not change" : "";
    drawHistory(p);
}'''),
    ('''    for (const tr of trend.traces) {
        if (!feeds(tr.reading, source)) continue;
        tr.ts.push(now);''',
     '''    for (const tr of trend.traces) {
        if (!feeds(tr.reading, source)) continue;
        if (sourceState(READINGS[tr.reading].src) !== "live") continue;  // no frozen value stamped as a new sample
        tr.ts.push(now);'''),
    ('''function showMeters(m) {
    lastMeters = m;''',
     '''function showMeters(m) {
    lastMeters = m;
    lastMetersAt = Date.now();
    staleSince = null;
    $("mt-info").className = "small value";'''),
    ('''        else if (m.type === "readout") { lastReadout = m; onUpdate("readout"); }''',
     '''        else if (m.type === "readout") { lastReadout = m; lastReadoutAt = Date.now(); onUpdate("readout"); }'''),
    ('''setInterval(scheduleTrend, 1000);  // the time axis moves on while no values arrive''',
     '''setInterval(scheduleTrend, 1000);  // the time axis moves on while no values arrive
setInterval(checkStale, 1000);'''),
])
