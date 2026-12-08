"""Front end: the streams' counters reset (command 66) through the gateway (`counters` message) to a Reset counters
button in the main page's Engine panel (input) and the generator page's output box (output); the header's clip badge
says the count runs since the stream opened or its counters were reset. Argument: the frontend folder."""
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


patch("scm_client/layout.py", [
    ('''CMD_PING, CMD_TONE_SET, CMD_TONE_OFF, CMD_SHUTDOWN = 1, 20, 21, 99''',
     '''CMD_PING, CMD_TONE_SET, CMD_TONE_OFF, CMD_SHUTDOWN = 1, 20, 21, 99
# the streams' health counters back to zero: iargs[0] bit 0 input, bit 1 output (interfaces.md, Section 8)
CMD_COUNTERS_RESET = 66'''),
])

patch("gateway.py", [
    ('''    async def _meters_message(self, m):''',
     '''    async def _counters_message(self, m):
        """Page message {type: "counters", action: "reset", streams: "input", "output" or "both"}: the streams' health
        counters (packets, gaps, discontinuities, time-stamp errors, repeats, corrections, underruns, clipped samples)
        back to zero, each zeroed by its stream's own thread at the next packet (command 66). The reply is kept in the
        state as counters_message."""
        if m.get("action") != "reset":
            return
        streams = m.get("streams", "both")
        which = {"input": 1, "output": 2}.get(streams, 3)
        r = await self._cmd(L.CMD_COUNTERS_RESET, iargs=(which,))
        name = {1: "input", 2: "output", 3: "input and output"}[which]
        self.counters_message = (f"{name} counters reset at {time.strftime('%H:%M:%S')}" if self._ok(r)
                                 else f"{name} counters: {r['reply']}")
        self.state_dirty = True

    async def _meters_message(self, m):'''),
    ('''        elif kind == "meters":
            await self._meters_message(m)''',
     '''        elif kind == "meters":
            await self._meters_message(m)
        elif kind == "counters":
            await self._counters_message(m)'''),
    ('''             "events": list(self.events)[-12:], "accent_source": self.accent["source"],''',
     '''             "events": list(self.events)[-12:], "accent_source": self.accent["source"],
             "counters_message": self.counters_message,'''),
    ('''        self.tasks = set()''',
     '''        self.tasks = set()
        self.counters_message = ""  # the last reset of the streams' counters (command 66), as the pages show it'''),
])

patch("web/index.html", [
    ('''            <div id="engine" class="small value"></div>
            </details>''',
     '''            <div id="engine" class="small value"></div>
            <div class="buttons"><button id="counters-reset" title="Sets the input stream's counts (packets, gaps, discontinuities, time-stamp errors, repeats, corrections) back to zero; the engine zeroes them at the next packet">Reset counters</button></div>
            <p id="counters-msg" class="small"></p>
            </details>'''),
])

patch("web/app.js", [
    ('''    $("engine").innerHTML = e;''',
     '''    $("engine").innerHTML = e;
    $("counters-msg").textContent = m.counters_message || "";'''),
    ('''$("ttype").addEventListener("change", triggerFields);''',
     '''$("counters-reset").addEventListener("click", () => send({type: "counters", action: "reset", streams: "input"}));
$("ttype").addEventListener("change", triggerFields);'''),
])

patch("web/generator.html", [
    ('''            <table class="counters" id="out-table"></table>
        </details>''',
     '''            <table class="counters" id="out-table"></table>
            <div class="buttons"><button id="out-counters-reset" title="Sets the output stream's counts (packets, underruns, frames skipped, clipped samples) back to zero; the engine zeroes them at the next block it renders">Reset counters</button></div>
            <p id="out-counters-msg" class="small"></p>
        </details>'''),
])

patch("web/generator.js", [
    ('''        $("out-sum").textContent = `Output stream: ${m.output.device}, ${m.output.state}`;''',
     '''        $("out-sum").textContent = `Output stream: ${m.output.device}, ${m.output.state}`;
        $("out-counters-msg").textContent = m.counters_message || "";'''),
])

patch("web/header.js", [
    ('''        badge.title = `${n} clipped samples since the ${dir} stream opened`;''',
     '''        badge.title = `${n} clipped samples since the ${dir} stream opened or its counters were reset`;'''),
])
