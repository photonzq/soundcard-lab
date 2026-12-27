"""The low-latency checkbox's interfaces and page checks (with edit_low_latency.py, which builds it): interfaces.md's
command table gains code 101, its page messages the message `latency`, and Section 17.6 the status word
`low_latency_asked` with the gateway's `low_latency`; frontend/checks/page_logic_check.js checks the checkbox on
Android (shown, ticked as the status says, a change sent as the message and the shared streams reopened) and its
absence on Windows. Each edit is an exact text that must occur once; writes nothing unless every one is found; keeps
each file's line endings. Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

ROW_64_END = ("on the endpoint named or the default (answering as a reopen, or \"open failed; no output\") |\n")
ROW_101 = ("| 101 | `STREAM_LATENCY` | none (the engine's streams) | `iargs[0]`: 1 the low-latency mode, 0 the ordinary mode | "
           "none | Android: shared streams in AAudio's low-latency performance mode, or in its ordinary mode, for both "
           "directions, the low-latency mode from the start (the Settings dialog's checkbox, on by default). A shared "
           "stream takes it when it next opens, so the pages reopen the shared streams that are open; the streams' status "
           "shows it at once in `low_latency_asked` (Section 17.6). The other systems keep it and ignore it |\n")

EDITS = {
    "notes/framework/interfaces.md": [
        (ROW_64_END, ROW_64_END + ROW_101),
        ("""| `devices` | `action`: `refresh` (code 63) |
""", """| `devices` | `action`: `refresh` (code 63) |
| `latency` | `low_latency` (true or false): Android's shared streams in AAudio's low-latency mode, or in its ordinary mode (code 101); the Settings dialog's checkbox sends it, then reopens the shared streams that are open |
"""),
        ("""   version 6; the gateway's stream objects give it as `buffer_asked_ms`, with `asio` true for a stream on a driver.
""", """   version 6; the gateway's stream objects give it as `buffer_asked_ms`, with `asio` true for a stream on a driver.
   On Android the word after `processing_mode`, reserved in version 5, is `low_latency_asked`: 1 while shared streams
   are asked in AAudio's low-latency performance mode (code 101, the Settings dialog's checkbox, on by default), 0 on
   the other systems; the gateway's stream objects give it as `low_latency`.
"""),
    ],
    "frontend/checks/page_logic_check.js": [
        ("""// Windows again: the words of index.html, the raw choice back, a device sent with the mode in the list.
""", """{
    // the low-latency checkbox on Android (interfaces.md, code 101 and Section 17.6): shown on Android, ticked as the
    // streams' status says, a change sent as the message `latency` and the shared streams then reopened
    const withLatency = on => {
        const m = androidState("shared", true);
        m.input.low_latency = on;
        m.output.low_latency = on;
        return m;
    };
    deliver(JSON.stringify(withLatency(true)));
    check("Android: the low-latency line is shown (1 = yes)", elements["lowlat-line"].hidden ? 0 : 1, 1, 0);
    check("  and its box is ticked as the streams' status says (1 = yes)", elements["lowlat"].checked ? 1 : 0, 1, 0);
    deliver(JSON.stringify(withLatency(false)));
    check("  and unticked when the status says so (1 = yes)", elements["lowlat"].checked ? 0 : 1, 1, 0);
    const keep = sandbox.confirm, before = sent.length;
    sandbox.confirm = text => { confirms.push(text); return true; };
    elements["lowlat"].checked = true;
    fire("lowlat");
    sandbox.confirm = keep;
    const after = sent.slice(before);
    check("  a tick sends {type: latency, low_latency: true} first (1 = yes)",
          after.length > 0 && after[0].type === "latency" && after[0].low_latency === true ? 1 : 0, 1, 0);
    check("  then reopens the shared input and the shared output (1 = yes)",
          after.some(q => q.type === "input") && after.some(q => q.type === "output") ? 1 : 0, 1, 0);
    const windows = withLatency(true);
    windows.platform = "windows";
    deliver(JSON.stringify(windows));
    check("Windows: the low-latency line is hidden (1 = yes)", elements["lowlat-line"].hidden ? 1 : 0, 1, 0);
}
// Windows again: the words of index.html, the raw choice back, a device sent with the mode in the list.
"""),
    ],
}


def main():
    staged = {}
    for rel, edits in EDITS.items():
        path = ROOT / rel
        raw = path.read_bytes().decode("utf-8")
        nl = "\r\n" if "\r\n" in raw else "\n"
        t = raw.replace("\r\n", "\n")
        for old, new in edits:
            n = t.count(old)
            if n != 1:
                sys.exit(f"{rel}: a text to change occurs {n} times, nothing written:\n{old[:200]}")
            t = t.replace(old, new)
        staged[rel] = (path, t.replace("\n", nl))
    for rel, (path, text) in staged.items():
        path.write_bytes(text.encode("utf-8"))
        print(f"{rel}: edited")


if __name__ == "__main__":
    main()
