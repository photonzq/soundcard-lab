"""Usability review 3.1, the generator page: when the gateway connection is lost or the output stream is gone, the
preview's plots say since when there has been no data and its table empties, instead of showing the last output as if
live; a change made while the gateway is unreachable is said not to be sent. Argument: the frontend folder."""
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


patch("web/generator.js", [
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
// The preview comes several times a second while the output plays; when the gateway connection is lost, the output
// stream is gone, or no preview came for 3 s, the plots say since when and the table empties.
let lastPreviewAt = 0, staleSince = null, staleWhy = "";

function staleReason() {
    if (!ws || ws.readyState !== WebSocket.OPEN) return "the gateway is not reachable";
    if (state && !state.output) return "no output stream";
    if (lastPreviewAt && Date.now() - lastPreviewAt > 3000) return "nothing from the gateway";
    return "";
}

const staleText = () => `no data since ${new Date(staleSince).toTimeString().slice(0, 8)}: ${staleWhy}`;

function checkStale() {
    const why = staleReason();
    if (why && (!staleSince || why !== staleWhy)) {
        staleSince = staleSince || lastPreviewAt || Date.now();
        staleWhy = why;
        $("pv-table").innerHTML = "";
        $("pv-meas-note").textContent = staleText();
        requestDraw();
    } else if (!why && staleSince) {
        staleSince = null;
        staleWhy = "";
        requestDraw();
    }
}
setInterval(checkStale, 1000);'''),
    ('''    if (!timeFrame) P.message(state && !state.output ? "no output stream" : "no data");''',
     '''    if (!timeFrame) P.message(state && !state.output ? "no output stream" : "no data");
    if (staleSince && timeFrame) P.stale(staleText());'''),
    ('''            if (f.kind === KIND_OUT_SCOPE) timeFrame = f;''',
     '''            if (f.kind === KIND_OUT_SCOPE) {
                timeFrame = f;
                lastPreviewAt = Date.now();
                if (staleSince) checkStale();
            }'''),
    ('''    if (!specFrame) P.message(state && !state.output ? "no output stream" : "no data");''',
     '''    if (!specFrame) P.message(state && !state.output ? "no output stream" : "no data");
    if (staleSince && specFrame) P.stale(staleText());'''),
])
