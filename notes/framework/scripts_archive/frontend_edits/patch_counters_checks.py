"""Stand-in page checks of the Reset counters buttons (main page: input; generator page: output). Argument: the checks
folder."""
import sys

root = sys.argv[1]
END = 'console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");'


def add(rel, block):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    if s.count(END) != 1:
        raise SystemExit(f"{rel}: end anchor found {s.count(END)} times")
    s = s.replace(END, block.replace("\n", nl) + nl + END)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


add("page_logic_check.js", '''// ---- Reset counters in the Engine panel (command 66 through the gateway's counters message) ---------------------------
fire("counters-reset");
const cr = sent.filter(m => m.type === "counters").pop();
check("Reset counters sends a counters reset for the input (1 = yes)",
      cr && cr.action === "reset" && cr.streams === "input" ? 1 : 0, 1, 0);
deliver(JSON.stringify(Object.assign(JSON.parse(JSON.stringify(baseState)),
                                     {counters_message: "input counters reset at 12:00:00"})));
check("the gateway's reply shows under the button (1 = yes)",
      elements["counters-msg"].textContent === "input counters reset at 12:00:00" ? 1 : 0, 1, 0);
''')

add("generator_page_check.js", '''// ---- Reset counters in the output box (command 66 through the gateway's counters message) ----------------------------
fire(elements["out-counters-reset"], "click");
const cr = sent.filter(m => m.type === "counters").pop();
check("Reset counters sends a counters reset for the output (1 = yes)",
      cr && cr.action === "reset" && cr.streams === "output" ? 1 : 0, 1, 0);
deliver(JSON.stringify(Object.assign(JSON.parse(stateMsg(stream("output", 2), [])),
                                     {counters_message: "output counters reset at 12:00:00"})));
check("the gateway's reply shows under the button (1 = yes)",
      elements["out-counters-msg"].textContent === "output counters reset at 12:00:00" ? 1 : 0, 1, 0);
''')
