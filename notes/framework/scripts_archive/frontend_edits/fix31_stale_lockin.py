"""Usability review 3.1, the Lock-in page: when the gateway connection is lost, the engine is gone or the snapshots
stop, the readout table, the PLL, fast-demodulator and controller lines and the statistics say since when there has
been no data, and the three plots say so over their last picture; a change made while the gateway is unreachable is
said not to be sent. Argument: the frontend folder."""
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


patch("web/lockin.js", [
    ('''    message(text) {
        const c = this.ctx;
        c.fillStyle = cssVar("--text-disabled"); c.textAlign = "center"; c.textBaseline = "middle";
        c.fillText(text, this.m.l + this.pw / 2, this.m.t + this.ph / 2);
    }
}''',
     '''    message(text) {
        const c = this.ctx;
        c.fillStyle = cssVar("--text-disabled"); c.textAlign = "center"; c.textBaseline = "middle";
        c.fillText(text, this.m.l + this.pw / 2, this.m.t + this.ph / 2);
    }

    // Data that stopped coming: a line at the top of the plot area in the error colour over the last picture
    // (usability review 3.1; the same as plot.js).
    stale(text) {
        const c = this.ctx;
        c.font = FONT;
        const tm = c.measureText(text), w = (tm && tm.width ? tm.width : 7 * text.length) + 12;
        const x = this.m.l + this.pw / 2;
        c.fillStyle = cssVar("--plot");
        c.fillRect(x - w / 2, this.m.t + 2, w, 18);
        c.fillStyle = cssVar("--error");
        c.textAlign = "center"; c.textBaseline = "top";
        c.fillText(text, x, this.m.t + 5);
    }
}'''),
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
// The snapshot comes ten times a second while the engine runs the lock-in; when the gateway connection is lost, the
// engine is gone or no snapshot came for 2 s, the readouts and the plots say since when there has been no data.
let lastSnapAt = 0, staleSince = null, staleWhy = "", engineSeen = true;

function staleReason() {
    if (!ws || ws.readyState !== WebSocket.OPEN) return "the gateway is not reachable";
    if (!engineSeen) return "no engine";
    if (lastSnapAt && Date.now() - lastSnapAt > 2000) return "nothing from the engine";
    return "";
}

const clock = t => new Date(t).toTimeString().slice(0, 8);
const staleText = () => `no data since ${clock(staleSince)}: ${staleWhy}`;

function checkStale() {
    const why = staleReason();
    if (why && (!staleSince || why !== staleWhy)) {
        staleSince = staleSince || lastSnapAt || Date.now();
        staleWhy = why;
        const tb = $("li-read"), tr = document.createElement("tr"), td = document.createElement("td");
        tb.textContent = "";
        td.colSpan = 11; td.className = "small status-error"; td.textContent = staleText();
        tr.appendChild(td); tb.appendChild(tr);
        for (const id of ["li-pll-read", "li-f-read", "li-c-read"]) $(id).textContent = "";
        $("li-stats").textContent = "";
        $("li-pll-read").textContent = staleText();
        requestDraw();
    } else if (!why && staleSince) {
        staleSince = null;
        staleWhy = "";
        requestDraw();
    }
}
setInterval(checkStale, 1000);'''),
    ('''function showSnapshot(m) {
    snap = m;''',
     '''function showSnapshot(m) {
    lastSnapAt = Date.now();
    if (staleSince) checkStale();
    snap = m;'''),
    ('''    P.frame("s (0: latest)", show === "theta" ? "θ (°)" : plotUnit(on));''',
     '''    P.frame("s (0: latest)", show === "theta" ? "θ (°)" : plotUnit(on));
    if (staleSince) P.stale(staleText());'''),
    ('''    c.fillText(`R (${plotUnit(on)})`, sq.ox + sq.side, sq.oy + 4);''',
     '''    c.fillText(`R (${plotUnit(on)})`, sq.ox + sq.side, sq.oy + 4);
    if (staleSince) P.stale(staleText());'''),
    ('''function showState(m) {''',
     '''function showState(m) {
    engineSeen = !!m.engine;'''),
])
