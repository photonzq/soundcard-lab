"""Page checks of three of the code faults fixed after the sweep of the information tips (framework_plan.md, Section
83.6): the Files page's Impedance group (files_page_check.js), the FRA's run length for Sequence orders 4 and 20
(fra_page_check.js), and an arbitrary waveform's peak and rms in volts with Normalise peak unticked
(generator_page_check.js). Each anchor must match exactly once. Argument: the repository root.

    python fix_code_faults_83_checks.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def insert_after(name, anchor, text):
    p = ROOT / "frontend" / "checks" / name
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    if s.count(text) == 1:
        print(f"{name}: already there")
        return
    if s.count(anchor) != 1:
        raise SystemExit(f"{name}: anchor found {s.count(anchor)} times")
    s = s.replace(anchor, anchor + text)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{name}: inserted")


insert_after("files_page_check.js", """check("FIL-14: the details in the links' titles (1 = yes)",
      /href="\\/api\\/trace\\/lockin_stream.csv" download title="The lock-in's history: X and Y/.test($("trace-links").innerHTML)
          ? 1 : 0, 1, 0);
""", """// the Impedance page's result in a group of its own, named as that page names it, not under Other (plan Section 83.6)
socket.onmessage({data: JSON.stringify({type: "state", files: Object.assign({}, FILES, {available: ["scope", "impedance"]})})});
check("FIL-14: the Impedance page's result under Impedance, as Result, not under Other (1 = yes)",
      /<div>Impedance: <a [^>]*>Result<\\/a>/.test($("trace-links").innerHTML) &&
      !/Other/.test($("trace-links").innerHTML) ? 1 : 0, 1, 0);
socket.onmessage({data: JSON.stringify({type: "state", files: Object.assign({}, FILES, {available: ["scope", "spectrum",
    "measurements", "out_scope", "fra", "fra_gated", "lockin_stream", "meters"]})})});
""")

insert_after("fra_page_check.js", """        checkText("run length: none for the logarithmic sweep", runLength(16, 15, 0), "");
""", """        // every Sequence order the field takes, 4 to 20 (plan Section 83.6)
        checkText("run length: 1 period of order 20, 2 x 1048576 / 48000 = 43.69 s", runLength(1, 20, 2),
                  "The run as set lasts about 43.7 s (one lead-in period and the periods averaged)");
        checkText("run length: given for order 4 too, 1001 x 16 / 48000 = 0.334 s", /^The run as set lasts about /.test(
            runLength(1000, 4, 2)) ? "given" : "none", "given");
""")

insert_after("generator_page_check.js", """    check("phase trigger offered for cycle table (1 = yes)", trigCyc.includes("gen:source:0") ? 1 : 0, 1, 0);
""", """    // An arbitrary waveform's peak and rms in volts take the prepared table's peak and rms (plan Section 83.6): with
    // Normalise peak unticked, a table of raw peak 0.5 FS and rms 0.2 FS at a = 0.5 FS and K = 2 V/FS plays a peak of
    // 2 x 0.5 x 0.5 = 0.5 V and an rms of 2 x 0.5 x 0.2 = 0.2 V; a normalised table is as before.
    const rawTable = JSON.stringify({table_peak: 0.5, table_rms: 0.2, sub: 0});
    check("an unnormalised table: its rms per unit of level, the table's rms 0.2 (value)",
          run(`peakRms("table", 0, 0.5, ${rawTable})`), 0.2, 1e-12);
    check("  its peak per unit of level, the table's peak 0.5 (value)", run(`tablePeak("table", ${rawTable})`), 0.5, 1e-12);
    check("  Peak (V) at 0 dBFS, K x 0.5 = 1 V (V)", run(`voltsConv({k: 2}, "table", "0", 0.5).show(0)`), 1, 1e-12);
    const rawLine = run(`levelText(20 * Math.log10(0.5), "table", {volts: true, k: 2, off: 20 * Math.log10(2 / Math.SQRT2),
                                    unit: "dBV"}, ${rawTable})`);
    check(`  its level line gives 500 mV peak and 200 mV rms ("${rawLine}"; 1 = yes)`,
          /500 mV peak, 200 mV rms/.test(rawLine) ? 1 : 0, 1, 0);
    check("a normalised table: its rms per unit of level as before, 0.707 (value)",
          run(`peakRms("table", 0, 0.5, {table_peak: 1, table_rms: 0.707})`), 0.707, 1e-12);
""")
