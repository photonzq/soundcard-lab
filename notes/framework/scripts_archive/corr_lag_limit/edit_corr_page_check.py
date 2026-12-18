"""frontend/checks/page_logic_check.js: the correlation plot within 0.7 of the lags the record gives (framework_plan.md,
Section 91). Whole range: for 8192 frames at 48 kHz, +-0.7 x 42.7 ms = +-29.9 ms, the x labels from -20 to 20 ms, none
at 30 or 40 ms; a view wider than the limit (as one kept from a longer record) draws no lag beyond it.
Usage: python edit_corr_page_check.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/checks/page_logic_check.js"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")

old = '''    elements["corr-span"].value = "0";
    fire("corr-span");
'''
new = '''    elements["corr-span"].value = "0";
    fire("corr-span");
    // Whole range: 0.7 of the +-42.7 ms a record of 8192 frames gives at 48 kHz, +-29.9 ms (framework_plan.md, Section
    // 91): the x labels from -20 to 20 ms, none at 30 or 40 ms as over the whole +-42.7 ms
    cctx.texts = [];
    fire("corr-span");
    const wt = cctx.texts || [];
    check(`Whole range: 0.7 of the record's lags, labels to +-20 ms and none beyond (${wt.join(" ")}; 1 = yes)`,
          ["-20", "20", "ms"].every(t => wt.includes(t)) && !["-30", "30", "-40", "40"].some(t => wt.includes(t)) ? 1 : 0,
          1, 0);
    // a view wider than the limit, +-50 ms (as one kept from a longer record): the trace stops at +-29.9 ms, that is
    // between 0.201 and 0.799 of the plot's width
    const xs = [];
    cctx.moveTo = x => { if (cctx.strokeStyle === "--cross") xs.push(x); };
    cctx.lineTo = x => { if (cctx.strokeStyle === "--cross") xs.push(x); };
    run("corrZoom.group.x = [-0.05, 0.05]; drawCorrelation()");
    delete cctx.moveTo;
    delete cctx.lineTo;
    const ml = run("corrPlot.m.l"), pw = run("corrPlot.pw");
    const u0 = (Math.min(...xs) - ml) / pw, u1 = (Math.max(...xs) - ml) / pw;
    check(`a view of +-50 ms: the trace from ${u0.toFixed(3)} to ${u1.toFixed(3)} of the width, no lag beyond +-29.9 ms ` +
          "(1 = within 0.195 and 0.805)", xs.length > 0 && u0 >= 0.195 && u1 <= 0.805 ? 1 : 0, 1, 0);
    run("corrZoom.reset('x'); drawCorrelation()");
'''
if s.count(old) != 1:
    raise SystemExit(f"{s.count(old)} occurrences of the Whole range reset")
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("frontend/checks/page_logic_check.js edited;", "CRLF" if crlf else "LF")
