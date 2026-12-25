"""One-off edit for the user's report that the main page's Input panel lists the levels (Ch, Peak, RMS, Headroom) of
every input channel, where it should list only the channels selected in the global settings: the active inputs of the
Settings dialog (interfaces.md, Section 41.9), which already bound the scope's and the spectrum's ticks and every input
list. `showInputLevels` (frontend/web/app.js) takes the state's active list and lists those channels alone, each under
its own number, every channel while the gateway holds no list; page_logic_check.js checks it.

Argument: the repository root (the Drive checkout or a copy of it).
"""
import sys
from pathlib import Path

EDITS = {
    "frontend/web/app.js": [
        ("""// These readings follow capture even while Scope holds an older trace.
let levelTimeout;
function showInputLevels(input) {
""", """// These readings follow capture even while Scope holds an older trace. The table lists the active inputs alone, the
// channels the Settings dialog keeps for the device, as the plots' ticks offer them (interfaces.md, Sections 28.7 and
// 41.9), each under its own number; every channel while the gateway holds no list.
let levelTimeout;
function showInputLevels(input, active) {
"""),
        ("""    const rows = input.levels.map(({peak, rms}, i) => {
        const room = peak === 0 ? "∞" : (-20 * Math.log10(peak)).toFixed(1);
        return `<tr><th>${i + 1}</th><td>${db(peak)}</td><td>${db(Math.SQRT2 * rms)}</td><td>${room}</td></tr>`;
    });
""", """    const all = input.levels.map(({peak, rms}, i) => ({ch: i + 1, peak, rms}));
    const act = Array.isArray(active?.inputs) ? active.inputs : null;
    const listed = act ? all.filter(r => act.includes(r.ch)) : all;
    // the dialog keeps one input active; a list naming none of the stream's channels leaves every channel shown
    const rows = (listed.length ? listed : all).map(({ch, peak, rms}) => {
        const room = peak === 0 ? "∞" : (-20 * Math.log10(peak)).toFixed(1);
        return `<tr><th>${ch}</th><td>${db(peak)}</td><td>${db(Math.SQRT2 * rms)}</td><td>${room}</td></tr>`;
    });
"""),
        ("""    showInputLevels(m.input);
""", """    showInputLevels(m.input, m.active);
"""),
    ],
    "frontend/checks/page_logic_check.js": [
        ("""let nSent = sent.length;
fire("input-clips-clear");
""", """// the levels table lists the active inputs alone, each under its own number, as the plots' ticks offer them
// (interfaces.md, Sections 28.7 and 41.9); every channel while the gateway holds no list
const levelRows = () => (elements["input-levels"].innerHTML.match(/<tr><th>\\d+<\\/th>/g) || [])
    .map(s => s.replace(/\\D/g, "")).join(",");
const withActive = inputs => Object.assign(JSON.parse(JSON.stringify(clipState)), {active: {inputs, outputs: [1, 2]}});
deliver(JSON.stringify(withActive([1])));
check(`input 1 active alone: the levels table lists channel 1 only ("${levelRows()}")`,
      levelRows() === "1" ? 1 : 0, 1, 0);
deliver(JSON.stringify(withActive([2])));
check(`input 2 active alone: channel 2 only, under its own number ("${levelRows()}")`,
      levelRows() === "2" ? 1 : 0, 1, 0);
deliver(JSON.stringify(withActive([1, 2])));
check(`inputs 1 and 2 active: both channels ("${levelRows()}")`, levelRows() === "1,2" ? 1 : 0, 1, 0);
deliver(JSON.stringify(clipState));
check(`no active list from the gateway: every channel ("${levelRows()}")`, levelRows() === "1,2" ? 1 : 0, 1, 0);
let nSent = sent.length;
fire("input-clips-clear");
"""),
    ],
}


def main():
    root = Path(sys.argv[1])
    for rel, edits in EDITS.items():
        path = root / rel
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"{rel}: the text to replace is there {text.count(old)} times: {old[:80]!r}")
            text = text.replace(old, new)
        if crlf:
            text = text.replace("\n", "\r\n")
        path.write_bytes(text.encode("utf-8"))
        print(rel, "edited")


if __name__ == "__main__":
    main()
