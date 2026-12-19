"""header.js, waterfall.js, xy.js and header_check.js: the status line of a window without a connection of its own (the
3D waterfall's and the X-Y window's, whose data come from the main page) kept "connecting to the gateway" for good,
since a page's script writes the line (ScmHeader.gateway) from the states of its own connection and these windows have
none (the user's report on the 3D window). Such a window says so (globalThis.scmStatusFromHeader = true, set by its
script before header.js runs), and the header then writes the line from the states of its own connection, and
"not reachable; retrying" when that connection closes. header_check checks it on a header of its own.
Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{rel}: not found once: {a[:80]!r}")
        s = s.replace(a, b)
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


edit("frontend/web/header.js", [
    ("""// gateway that asks for no traces, so that it works the same on every page without the page's script. The status line
// is the one part the page's script writes, through ScmHeader below, since the page knows its own connection and its
// own state.""",
     """// gateway that asks for no traces, so that it works the same on every page without the page's script. The status line
// is the one part the page's script writes, through ScmHeader below, since the page knows its own connection and its
// own state; a window without a connection of its own (the 3D waterfall's and the X-Y window's, whose data come from the
// main page) sets globalThis.scmStatusFromHeader, and the header writes the line from its own connection's states."""),
    ("""    function onText(data) {
        if (typeof data !== "string") return;
        if (data.startsWith('{"type":"queue"')) { onQueue(JSON.parse(data)); return; }
        // a preset's load report, to the page that asked (settings.js; framework_plan.md, Section 86.13)
        if (data.startsWith('{"type":"preset_report"')) { S?.presetReport?.(JSON.parse(data)); return; }
        if (!data.startsWith('{"type":"state"')) return;
        const m = JSON.parse(data);
        show(m);
        S?.state(m);
    }""",
     """    function onText(data) {
        if (typeof data !== "string") return null;
        if (data.startsWith('{"type":"queue"')) { onQueue(JSON.parse(data)); return null; }
        // a preset's load report, to the page that asked (settings.js; framework_plan.md, Section 86.13)
        if (data.startsWith('{"type":"preset_report"')) { S?.presetReport?.(JSON.parse(data)); return null; }
        if (!data.startsWith('{"type":"state"')) return null;
        const m = JSON.parse(data);
        show(m);
        S?.state(m);
        return m;
    }
    // A window without a connection of its own (scmStatusFromHeader, above): the header's own connection writes the
    // status line, as a page's script writes it from its own (ScmHeader.gateway, ScmHeader.retrying).
    const statusFromHeader = () => globalThis.scmStatusFromHeader === true && !pageSocket;"""),
    ("""        ws.onmessage = ev => {
            const pageMessage = typeof ev.data === "string" && ev.data.startsWith('{"type":"page"');
            if (pageMessage) ownReplies?.hello(JSON.parse(ev.data));
            onText(ev.data);
        };
        ws.onclose = () => {
            if (own !== ws) return;
            own = null;
            lost();
            if (!shutDown) setTimeout(connect, 2000);  // shut down from this page: nothing to connect to
        };""",
     """        ws.onmessage = ev => {
            const pageMessage = typeof ev.data === "string" && ev.data.startsWith('{"type":"page"');
            if (pageMessage) ownReplies?.hello(JSON.parse(ev.data));
            const m = onText(ev.data);
            if (m && statusFromHeader()) status(m.status, m.level, "", m.status_detail, true);
        };
        ws.onclose = () => {
            if (own !== ws) return;
            own = null;
            lost();
            if (statusFromHeader()) status(UNREACHABLE + "; retrying", "error");
            if (!shutDown) setTimeout(connect, 2000);  // shut down from this page: nothing to connect to
        };"""),
])

edit("frontend/web/waterfall.js", [
    ("""const $ = id => document.getElementById(id);
const plot = new Plot($("wf"), 72,""",
     """const $ = id => document.getElementById(id);
// This window has no connection of its own: the header writes the gateway's status from its own (header.js).
globalThis.scmStatusFromHeader = true;
const plot = new Plot($("wf"), 72,"""),
])

edit("frontend/web/xy.js", [
    ("""const $ = id => document.getElementById(id);
const XY_MAX_FRAMES""",
     """const $ = id => document.getElementById(id);
// This window has no connection of its own: the header writes the gateway's status from its own (header.js).
globalThis.scmStatusFromHeader = true;
const XY_MAX_FRAMES"""),
])

edit("frontend/checks/header_check.js", [
    ("""    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
    process.exit(failed.length ? 1 : 0);
})();""",
     """    {
        // A window without a connection of its own (the 3D waterfall's, the X-Y window's) asks the header to write the
        // status line from its own connection's states (scmStatusFromHeader), which a page's script does otherwise.
        const ids7 = {"status": node({textContent: "connecting to the gateway", className: ""}),
                      "hdr-output": node({}), "hdr-clip-in": badge(), "hdr-clip-out": badge()};
        let clock7 = 0;
        const timers7 = [];
        const sandbox7 = Object.assign({}, sandbox, {
            document: {getElementById: id => ids7[id] || null, querySelector: () => node({}), querySelectorAll: () => []},
            window: {localStorage: {getItem: () => null, setItem: () => {}}},
            Date: {now: () => clock7},
            setTimeout: (fn, ms) => { timers7.push({at: clock7 + ms, fn, every: 0}); return timers7.length; },
            clearTimeout: id => { if (timers7[id - 1]) timers7[id - 1].fn = null; },
            setInterval: (fn, ms) => { timers7.push({at: clock7 + ms, fn, every: ms}); return timers7.length; },
            scmSockets: undefined, scmStatusFromHeader: true,
        });
        const advance7 = ms => {
            const end = clock7 + ms;
            for (;;) {
                const due = timers7.filter(t => t.fn && t.at <= end).sort((a, b) => a.at - b.at)[0];
                if (!due) break;
                clock7 = due.at;
                const fn = due.fn;
                if (due.every) due.at += due.every; else due.fn = null;
                fn();
            }
            clock7 = end;
        };
        vm.createContext(sandbox7);
        vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "web", "header.js"), "utf8"), sandbox7,
                        {filename: "header.js"});
        const before7 = sockets.length;
        advance7(1000);
        const ws7 = sockets[sockets.length - 1];
        check("a window without a connection: the header's own after a second (count)", sockets.length - before7, 1, 0);
        ws7.onopen();
        ws7.readyState = 1;
        const line7 = ids7.status;
        check("  before any state the line keeps its first text (1 = 'connecting to the gateway')",
              line7.textContent === "connecting to the gateway" ? 1 : 0, 1, 0);
        ws7.onmessage({data: JSON.stringify(state({status: "running", level: "ok"}))});
        check(`  the gateway's 'running' at the level ok empties it ("${line7.textContent}"; 1 = empty)`,
              line7.textContent === "" ? 1 : 0, 1, 0);
        ws7.onmessage({data: JSON.stringify(state({status: "input stream open", level: "warning"}))});
        check(`  a warning shows ("${line7.textContent}"; 1 = input stream open, in the caution colour)`,
              line7.textContent === "input stream open" && line7.className === "status-warning" ? 1 : 0, 1, 0);
        ws7.onclose();
        check(`  its connection lost: "${line7.textContent}" (1 = the gateway is not reachable; retrying)`,
              line7.textContent === "the gateway is not reachable; retrying" && line7.className === "status-error" ?
              1 : 0, 1, 0);
    }

    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
    process.exit(failed.length ? 1 : 0);
})();"""),
])
