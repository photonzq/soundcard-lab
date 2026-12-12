"""The pages' part of the first fixes of the performance review (notes/framework/performance_review.md):

- the readout as a view: the main page and the Meters page ask for it (readout: true), every other page, the header's
  connection and the recorder's say readout: false, so that the gateway sends it only where it is shown;
- one connection per tab: each page registers the WebSocket it opens with (globalThis.scmSockets ||= []).push(ws), and
  header.js listens for the state on that connection (a listener of its own, reading only messages that start as a
  state message) instead of opening a second one; it opens its own only when no page has registered one within a
  second (a page without a connection of its own).

Each edit is an exact text replacement in the file's own line endings. Run from the repository root:

    python notes/framework/scripts_archive/perf/perf_fixes_pages.py
"""
import sys

REG = "  // the header listens for the state on this connection (header.js)"


def reg(var, indent="    "):
    return f"{indent}(globalThis.scmSockets ||= []).push({var});{REG}\n"


HEADER_OLD = """    function connect() {
        const ws = new WebSocket(`ws://${location.host}/ws`);
        ws.onopen = () => ws.send(JSON.stringify({type: "views", scope: false, spectrum: false, spectrogram: false}));
        // this connection's own `page` message is left alone: the replies a page shows are those of the page's own
        // connection (replies.js)
        ws.onmessage = ev => {
            if (typeof ev.data !== "string") return;
            const m = JSON.parse(ev.data);
            if (m.type === "state") show(m);
        };
        ws.onclose = () => {
            for (const id of ["hdr-clip-in", "hdr-clip-out"]) badgeOff($(id), true);
            outputIcon("none", "The gateway is not reachable");
            lastState = null;
            setTimeout(connect, 2000);
        };
    }
    connect();
"""
HEADER_NEW = """    // The state comes on the page's own connection (performance_review.md: a connection of the header's own doubled
    // every state and readout a tab received). A page registers each WebSocket it opens with
    // (globalThis.scmSockets ||= []).push(ws), before this script runs or after (a reconnection); the header listens on
    // the newest one for the messages that start as a state message, and parses only those. A page that registers
    // none within a second gets a connection of the header's own, as before.
    let own = null, pageSocket = null;
    function lost() {
        for (const id of ["hdr-clip-in", "hdr-clip-out"]) badgeOff($(id), true);
        outputIcon("none", "The gateway is not reachable");
        lastState = null;
    }
    function onText(data) {
        if (typeof data !== "string" || !data.startsWith('{"type":"state"')) return;
        show(JSON.parse(data));
    }
    function attach(ws) {
        if (!ws || typeof ws.addEventListener !== "function") return;
        pageSocket = ws;
        ws.addEventListener("message", ev => { if (pageSocket === ws) onText(ev.data); });
        ws.addEventListener("close", () => { if (pageSocket === ws) lost(); });
        if (own) {  // a page registered late: its connection replaces the header's own
            const o = own;
            own = null;
            o.onclose = null;
            o.close();
        }
    }
    function connect() {
        if (pageSocket) return;
        const ws = new WebSocket(`ws://${location.host}/ws`);
        own = ws;
        ws.onopen = () => ws.send(JSON.stringify({type: "views", scope: false, spectrum: false, spectrogram: false,
                                                  readout: false}));
        // this connection's own `page` message is left alone: the replies a page shows are those of the page's own
        // connection (replies.js)
        ws.onmessage = ev => onText(ev.data);
        ws.onclose = () => {
            if (own !== ws) return;
            own = null;
            lost();
            setTimeout(connect, 2000);
        };
    }
    const registered = Array.isArray(globalThis.scmSockets) ? globalThis.scmSockets : [];
    globalThis.scmSockets = {push(ws) { attach(ws); return 1; }};
    registered.forEach(attach);
    if (!pageSocket) setTimeout(connect, 1000);
"""

EDITS = {
    "frontend/web/header.js": [(HEADER_OLD, HEADER_NEW)],
    "frontend/web/app.js": [
        ("    ws = new WebSocket(`ws://${location.host}/ws`);\n    ws.binaryType = \"arraybuffer\";\n",
         "    ws = new WebSocket(`ws://${location.host}/ws`);\n" + reg("ws") + "    ws.binaryType = \"arraybuffer\";\n"),
        ('          spectrogram: $("show-spectrogram").checked, persist: $("show-scope").checked});\n',
         '          spectrogram: $("show-spectrogram").checked, persist: $("show-scope").checked, readout: true});\n'),
    ],
    "frontend/web/meters.js": [
        ("    ws = new WebSocket(`ws://${location.host}/ws`);\n",
         "    ws = new WebSocket(`ws://${location.host}/ws`);\n" + reg("ws")),
        ('        send({type: "views", scope: false, spectrum: false, spectrogram: false, meters: true});\n',
         '        send({type: "views", scope: false, spectrum: false, spectrogram: false, meters: true, readout: true});\n'),
    ],
    "frontend/web/calibration.js": [
        ('    socket = new WebSocket(protocol + "//" + location.host + "/ws");\n',
         '    socket = new WebSocket(protocol + "//" + location.host + "/ws");\n' + reg("socket")),
        ("        type: \"views\", calibration: true, scope: false, spectrum: false, spectrogram: false,\n",
         "        type: \"views\", calibration: true, scope: false, spectrum: false, spectrogram: false, readout: false,\n"),
    ],
    "frontend/web/files.js": [
        ("    ws = new WebSocket(`ws://${location.host}/ws`);\n",
         "    ws = new WebSocket(`ws://${location.host}/ws`);\n" + reg("ws")),
        ('        send({type: "views", scope: false, spectrum: false, spectrogram: false});  // the state only\n',
         '        send({type: "views", scope: false, spectrum: false, spectrogram: false, readout: false});  // the state only\n'),
    ],
    "frontend/web/filters.js": [
        ("    ws = new WebSocket(`ws://${location.host}/ws`);\n",
         "    ws = new WebSocket(`ws://${location.host}/ws`);\n" + reg("ws")),
        ('        send({type: "views", scope: false, spectrum: false, spectrogram: false, filter: true});\n',
         '        send({type: "views", scope: false, spectrum: false, spectrogram: false, filter: true, readout: false});\n'),
    ],
    "frontend/web/fra.js": [
        ('    socket = new WebSocket(protocol + "//" + location.host + "/ws");\n',
         '    socket = new WebSocket(protocol + "//" + location.host + "/ws");\n' + reg("socket")),
        ("        type: \"views\", fra: true, scope: false, spectrum: false, spectrogram: false,\n",
         "        type: \"views\", fra: true, scope: false, spectrum: false, spectrogram: false, readout: false,\n"),
    ],
    "frontend/web/generator.js": [
        ("    ws = new WebSocket(`ws://${location.host}/ws`);\n    ws.binaryType = \"arraybuffer\";\n",
         "    ws = new WebSocket(`ws://${location.host}/ws`);\n" + reg("ws") + "    ws.binaryType = \"arraybuffer\";\n"),
        ('        send({type: "views", scope: false, spectrum: false, spectrogram: false, out_scope: true, out_spectrum: true});\n',
         '        send({type: "views", scope: false, spectrum: false, spectrogram: false, out_scope: true, out_spectrum: true,\n'
         '              readout: false});\n'),
    ],
    "frontend/web/impedance.js": [
        ('    socket = new WebSocket(protocol + "//" + location.host + "/ws");\n',
         '    socket = new WebSocket(protocol + "//" + location.host + "/ws");\n' + reg("socket")),
        ("        type: \"views\", impedance: true, scope: false, spectrum: false, spectrogram: false,\n",
         "        type: \"views\", impedance: true, scope: false, spectrum: false, spectrogram: false, readout: false,\n"),
    ],
    "frontend/web/lockin.js": [
        ("    ws = new WebSocket(`ws://${location.host}/ws`);\n    ws.binaryType = \"arraybuffer\";\n",
         "    ws = new WebSocket(`ws://${location.host}/ws`);\n" + reg("ws") + "    ws.binaryType = \"arraybuffer\";\n"),
        ('        send({type: "views", scope: false, spectrum: false, spectrogram: false, lockin: true});\n',
         '        send({type: "views", scope: false, spectrum: false, spectrogram: false, lockin: true, readout: false});\n'),
    ],
    "frontend/web/sweeps.js": [
        ("    socket = new WebSocket(`ws://${location.host}/ws`);\n",
         "    socket = new WebSocket(`ws://${location.host}/ws`);\n" + reg("socket")),
        ('        socket.send(JSON.stringify({type: "views", sweep: true, scope: false, spectrum: false, spectrogram: false}));\n',
         '        socket.send(JSON.stringify({type: "views", sweep: true, scope: false, spectrum: false, spectrogram: false,\n'
         '                                    readout: false}));\n'),
    ],
    "frontend/web/record.js": [
        ('            sock.send(JSON.stringify({type: "views", scope: false, spectrum: false, spectrogram: false}));\n',
         '            sock.send(JSON.stringify({type: "views", scope: false, spectrum: false, spectrogram: false, readout: false}));\n'),
    ],
}


def main():
    texts = {}
    for path, edits in EDITS.items():
        t = open(path, encoding="utf-8", newline="").read()
        eol = "\r\n" if "\r\n" in t else "\n"
        for old, new in edits:
            old, new = old.replace("\n", eol), new.replace("\n", eol)
            if t.count(old) != 1:
                sys.exit(f"{path}: {t.count(old)} matches of {old[:80]!r}; nothing written")
            t = t.replace(old, new)
        texts[path] = t
    for path, t in texts.items():
        open(path, "w", encoding="utf-8", newline="").write(t)
        print(f"{path}: {len(EDITS[path])} edits")


if __name__ == "__main__":
    main()
