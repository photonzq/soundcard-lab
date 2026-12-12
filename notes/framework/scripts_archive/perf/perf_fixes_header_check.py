"""header_check.js for one connection per tab (perf_fixes_pages.py): with no page connection registered the header opens
its own after a second, asking for no traces and no readout; a page's registered connection carries the state to the
header, which then opens none of its own and leaves the other messages unparsed; a page that registers after the
header's own connection is open replaces it. Exact text replacement in the file's own line endings.
Run from the repository root:

    python notes/framework/scripts_archive/perf/perf_fixes_header_check.py
"""
import sys

PATH = "frontend/checks/header_check.js"
EDITS = [
    ("const sockets = [];\n"
     "class FakeSocket {\n"
     "    constructor(url) { this.url = url; this.sent = []; sockets.push(this); }\n"
     "    send(m) { this.sent.push(JSON.parse(m)); }\n"
     "}\n",
     "const sockets = [];\n"
     "class FakeSocket {\n"
     "    constructor(url) { this.url = url; this.sent = []; this.closed = false; sockets.push(this); }\n"
     "    send(m) { this.sent.push(JSON.parse(m)); }\n"
     "    close() { this.closed = true; }\n"
     "}\n"),
    ("const ws = sockets[0];\n"
     "ws.onopen();\n"
     "const v = ws.sent[0];\n"
     "check(\"the header's connection asks for no traces (1 = yes)\",\n"
     "      v.type === \"views\" && !v.scope && !v.spectrum && !v.spectrogram ? 1 : 0, 1, 0);\n",
     "// no page registered a connection (this stand-in page has none): the header opens its own after a second\n"
     "check(\"no page connection registered: no connection of the header's own at once (count)\", sockets.length, 0, 0);\n"
     "advance(1000);\n"
     "check(\"  one of its own after a second (count)\", sockets.length, 1, 0);\n"
     "const ws = sockets[0];\n"
     "ws.onopen();\n"
     "const v = ws.sent[0];\n"
     "check(\"the header's connection asks for no traces and no readout (1 = yes)\",\n"
     "      v.type === \"views\" && !v.scope && !v.spectrum && !v.spectrogram && v.readout === false ? 1 : 0, 1, 0);\n"),
    ("    console.log(failed.length ? `${failed.length} checks failed: ${failed.join(\"; \")}` : \"all checks passed\");\n"
     "    process.exit(failed.length ? 1 : 0);\n",
     "    // ---- one connection per tab (performance_review.md) ----------------------------------------------------------\n"
     "    console.log(\"one connection per tab\");\n"
     "    {\n"
     "        const ids3 = {\"hdr-output\": node({}), \"hdr-clip-in\": badge(), \"hdr-clip-out\": badge(),\n"
     "                      \"status\": node({textContent: \"\", className: \"\"})};\n"
     "        const own3 = [], timers3 = [];\n"
     "        let clock3 = 0;\n"
     "        class Sock3 {\n"
     "            constructor() { this.sent = []; this.closed = false; own3.push(this); }\n"
     "            send(m) { this.sent.push(JSON.parse(m)); }\n"
     "            close() { this.closed = true; }\n"
     "        }\n"
     "        const pageSocket = () => {\n"
     "            const ls = {message: [], close: []};\n"
     "            return {ls, addEventListener: (t, fn) => (ls[t] = ls[t] || []).push(fn),\n"
     "                    fire: (t, ev) => (ls[t] || []).forEach(fn => fn(ev))};\n"
     "        };\n"
     "        const early = pageSocket();\n"
     "        const sandbox3 = Object.assign({}, sandbox, {\n"
     "            document: {getElementById: id => ids3[id] || null, querySelector: () => node({}),\n"
     "                       querySelectorAll: () => []},\n"
     "            window: {localStorage: {getItem: () => null, setItem: () => {}}},\n"
     "            Date: {now: () => clock3},\n"
     "            setTimeout: (fn, ms) => { timers3.push({at: clock3 + ms, fn, every: 0}); return timers3.length; },\n"
     "            clearTimeout: id => { if (timers3[id - 1]) timers3[id - 1].fn = null; },\n"
     "            setInterval: (fn, ms) => { timers3.push({at: clock3 + ms, fn, every: ms}); return timers3.length; },\n"
     "            WebSocket: Sock3,\n"
     "            scmSockets: [early],  // the page's connection, registered before header.js runs\n"
     "        });\n"
     "        const advance3 = ms => {\n"
     "            const end = clock3 + ms;\n"
     "            for (;;) {\n"
     "                const due = timers3.filter(t => t.fn && t.at <= end).sort((a, b) => a.at - b.at)[0];\n"
     "                if (!due) break;\n"
     "                clock3 = due.at;\n"
     "                const fn = due.fn;\n"
     "                if (due.every) due.at += due.every; else due.fn = null;\n"
     "                fn();\n"
     "            }\n"
     "            clock3 = end;\n"
     "        };\n"
     "        vm.createContext(sandbox3);\n"
     "        vm.runInContext(fs.readFileSync(path.join(__dirname, \"..\", \"web\", \"header.js\"), \"utf8\"), sandbox3,\n"
     "                        {filename: \"header.js\"});\n"
     "        advance3(3000);\n"
     "        check(\"a page's registered connection: the header opens none of its own (count)\", own3.length, 0, 0);\n"
     "        early.fire(\"message\", {data: JSON.stringify(state({}))});\n"
     "        check(\"  the state on it reaches the header: the output icon drawn (1 = yes)\",\n"
     "              ids3[\"hdr-output\"].textContent === \"\\uE74F\" ? 1 : 0, 1, 0);\n"
     "        early.fire(\"message\", {data: '{\"type\":\"readout\",\"broken\": '});  // not a state: not even parsed\n"
     "        early.fire(\"message\", {data: new ArrayBuffer(8)});  // a binary trace: left alone\n"
     "        check(\"  the other messages are left unparsed (no error; 1 = yes)\", 1, 1, 0);\n"
     "        early.fire(\"close\", {});\n"
     "        check(\"  the page's connection closing says the gateway is not reachable (1 = yes)\",\n"
     "              ids3[\"hdr-output\"].title === \"The gateway is not reachable\" ? 1 : 0, 1, 0);\n"
     "        // a page that registers after the header's own connection opened: its connection replaces it\n"
     "        const sandbox4 = Object.assign({}, sandbox3, {scmSockets: undefined});\n"
     "        vm.createContext(sandbox4);\n"
     "        vm.runInContext(fs.readFileSync(path.join(__dirname, \"..\", \"web\", \"header.js\"), \"utf8\"), sandbox4,\n"
     "                        {filename: \"header.js\"});\n"
     "        const before = own3.length;\n"
     "        advance3(1000);\n"
     "        check(\"no page connection: the header's own after a second (count)\", own3.length - before, 1, 0);\n"
     "        const late = pageSocket();\n"
     "        vm.runInContext(\"globalThis.scmSockets\", sandbox4).push(late);\n"
     "        check(\"  a page registering later closes it and is listened to instead (1 = yes)\",\n"
     "              own3[own3.length - 1].closed && late.ls.message.length === 1 ? 1 : 0, 1, 0);\n"
     "    }\n"
     "\n"
     "    console.log(failed.length ? `${failed.length} checks failed: ${failed.join(\"; \")}` : \"all checks passed\");\n"
     "    process.exit(failed.length ? 1 : 0);\n"),
]


def main():
    t = open(PATH, encoding="utf-8", newline="").read()
    eol = "\r\n" if "\r\n" in t else "\n"
    for old, new in EDITS:
        old, new = old.replace("\n", eol), new.replace("\n", eol)
        if t.count(old) != 1:
            sys.exit(f"{t.count(old)} matches of {old[:70]!r}; nothing written")
        t = t.replace(old, new)
    open(PATH, "w", encoding="utf-8", newline="").write(t)
    print(f"{PATH}: {len(EDITS)} edits")


if __name__ == "__main__":
    main()
