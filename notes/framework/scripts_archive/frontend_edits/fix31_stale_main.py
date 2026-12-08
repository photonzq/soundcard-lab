"""Usability review 3.1, the main page and the shared plot helper: when the gateway connection is lost, the engine is
gone or the readouts stop, the plots say "no data since hh:mm:ss" in the error colour, the readouts show that instead
of their last values, and the tone and sources stop claiming to play; a change made while the gateway is unreachable
is said not to be sent. Argument: the frontend folder."""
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


patch("web/plot.js", [
    ('''    message(text) {
        const c = this.ctx;
        c.fillStyle = cssVar("--text-disabled");
        c.textAlign = "center"; c.textBaseline = "middle";
        c.fillText(text, this.m.l + this.pw / 2, this.m.t + this.ph / 2);
    }''',
     '''    message(text) {
        const c = this.ctx;
        c.fillStyle = cssVar("--text-disabled");
        c.textAlign = "center"; c.textBaseline = "middle";
        c.fillText(text, this.m.l + this.pw / 2, this.m.t + this.ph / 2);
    }

    // Data that stopped coming: a line at the top of the plot area in the error colour over the last trace, so that a
    // frozen trace is not taken for a live one (usability review 3.1).
    stale(text) {
        const c = this.ctx;
        c.font = FONT;
        const w = c.measureText(text).width + 12, x = this.m.l + this.pw / 2;
        c.fillStyle = cssVar("--plot");
        c.fillRect(x - w / 2, this.m.t + 2, w, 18);
        c.fillStyle = cssVar("--error");
        c.textAlign = "center"; c.textBaseline = "top";
        c.fillText(text, x, this.m.t + 5);
    }'''),
])

patch("web/app.js", [
    ('''function send(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(obj));
}''',
     '''function send(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify(obj));
        return;
    }
    const st = $("status");  // not dropped in silence: the change did not reach the gateway
    st.textContent = "the gateway is not reachable; the last change was not sent";
    st.className = "status-error";
}

// ---- data that stopped coming (usability review 3.1) ------------------------------------------------------------
// The readouts come five times a second while the engine runs; when the gateway connection is lost, the engine is
// gone, or no readout came for 3 s while the plots are not held, the plots and the readouts say since when there has
// been no data, instead of showing their last values as if live.
let lastReadoutAt = 0, staleSince = null, staleWhy = "";

function staleReason() {
    if (!ws || ws.readyState !== WebSocket.OPEN) return "the gateway is not reachable";
    if (!state) return "";
    if (!state.engine) return "no engine";
    if (state.running !== false && lastReadoutAt && Date.now() - lastReadoutAt > 3000) return "nothing from the engine";
    return "";
}

const clock = t => new Date(t).toTimeString().slice(0, 8);
const staleText = () => `no data since ${clock(staleSince)}: ${staleWhy}`;

function checkStale() {
    const why = staleReason();
    if (why && (!staleSince || why !== staleWhy)) {
        staleSince = staleSince || lastReadoutAt || Date.now();
        staleWhy = why;
        $("peaks").textContent = staleText();
        $("scope-info").textContent = staleText();
        $("m-wave").innerHTML = "";
        $("m-spec").innerHTML = "";
        $("m-source").textContent = staleText();
        if (why === "the gateway is not reachable") {  // the gateway's state is gone too: say nothing plays for sure
            $("tone-state").textContent = "unknown: the gateway is not reachable";
            $("src-state").textContent = "unknown: the gateway is not reachable";
        }
        requestDraw();
    } else if (!why && staleSince) {
        staleSince = null;
        staleWhy = "";
        requestDraw();
    }
}
setInterval(checkStale, 1000);'''),
    ('''function showReadout(m) {''',
     '''function showReadout(m) {
    lastReadoutAt = Date.now();
    if (staleSince) checkStale();'''),
    ('''    if (!scopeFrame) P.message("no data");''',
     '''    if (!scopeFrame) P.message("no data");
    if (staleSince) P.stale(staleText());'''),
    ('''    if (!specFrame) P.message("no data");''',
     '''    if (!specFrame) P.message("no data");
    if (staleSince) P.stale(staleText());'''),
    ('''    if (sg.count === 0) P.message("no data");''',
     '''    if (sg.count === 0) P.message("no data");
    if (staleSince) P.stale(staleText());'''),
])
