"""fra_page_check.js for the FRA page's measurement history (interfaces.md, Section 30.6): a helper that leaves only the
measurement picked last shown (onlyNewest), used where a check reads one measurement's values; the impulse result
given through showResult, so that it enters the history; FRA-19 now that an engine restart keeps the history; the
"stepped method" check through a stepped measurement picked last; run 22's gated result before its room results.
Each anchor must occur exactly once; the file keeps its line ends.
Usage: python fra_history_check_edits.py <repository root>
"""
import sys
from pathlib import Path

CHECK = Path(sys.argv[1]) / "frontend/checks/fra_page_check.js"

EDITS = [
    # the helper, after deliver
    ("const deliver = m => sockets[sockets.length - 1].fire(\"message\", {data: JSON.stringify(m)});\n",
     "const deliver = m => sockets[sockets.length - 1].fire(\"message\", {data: JSON.stringify(m)});\n"
     "// Every new measurement is shown and kept shown (the history, interfaces.md, Section 30.6): where a check reads one\n"
     "// measurement's values, every other one is hidden first.\n"
     "const onlyNewest = () => vm.runInContext(\"(() => { const l = FraHistory.last(); \" +\n"
     "    \"for (const e of FraHistory.shown()) if (!l || e.id !== l.id) FraHistory.toggle(e.id); })()\", sandbox);\n"),
    # the linear scale's check reads one measurement
    ("    deliver({...steppedRes, run: 3, filtered: false, rows: [steppedRes.rows[0], [0, -6.020599913], ...steppedRes.rows.slice(2)]});\n",
     "    deliver({...steppedRes, run: 3, filtered: false, rows: [steppedRes.rows[0], [0, -6.020599913], ...steppedRes.rows.slice(2)]});\n"
     "    onlyNewest();\n"),
    # the impulse result through showResult
    ("vm.runInContext(`gatedResult = {run: 2, method: \"impulse\", excitation: 0, sweep_s: 2, at_peak: false, output: 0,\n"
     "    response: 0, reference: -1, level_dbfs: -20.1234, sample_rate: 48000, filter_corrected: true,\n"
     "    rows: [[100, 1000], [0, 0], [0, 0], [null, null], [null, null], [null, null]]}; displayResult()`, sandbox);\n",
     "vm.runInContext(`showResult({type: \"fra_result\", run: 2, method: \"impulse\", excitation: 0, sweep_s: 2, at_peak: false,\n"
     "    output: 0, response: 0, reference: -1, level_dbfs: -20.1234, sample_rate: 48000, filter_corrected: true, low_hz: 100,\n"
     "    high_hz: 1000, rows: [[100, 1000], [0, 0], [0, 0], [null, null], [null, null], [null, null]]})`, sandbox);\n"),
    # FRA-19: the live results go, the history stays
    ("checkText(\"reconnect to new engine PID: result-info reset\", $(\"result-info\").textContent,\n"
     "          \"Run a measurement to display its response.\");\n",
     "// the measurement history keeps what was measured (Section 30.6): the one picked last stays shown, its run named\n"
     "check(\"reconnect to new engine PID: the history keeps the measurement picked last (1 = its run named)\",\n"
     "      /^Run \\d+ · /.test($(\"result-info\").textContent) ? 1 : 0, 1, 0);\n"),
    # FRA-18 reads one measurement's H1 and H2
    ("             rows: [[100, 1000], [-3, -3], [0, 0], [-3.1, -3.1], [0, 0], [1, 1]]});\n"
     "    elements[\"fra-magnitude\"].dispatch(\"pointermove\", {offsetX: 1000});\n",
     "             rows: [[100, 1000], [-3, -3], [0, 0], [-3.1, -3.1], [0, 0], [1, 1]]});\n"
     "    onlyNewest();\n"
     "    elements[\"fra-magnitude\"].dispatch(\"pointermove\", {offsetX: 1000});\n"),
    # the stepped method's Distortion plot: a stepped measurement picked last
    ("        // the stepped method keeps its own Distortion plot, without the sweep's controls\n"
     "        $(\"method\").value = \"stepped\";\n"
     "        $(\"method\").dispatch(\"change\");\n"
     "        check(\"the stepped method: the sweep's Save CSV, line and key \\\"noise\\\" hidden (1 = hidden)\",\n"
     "              $(\"dist-csv\").hidden && $(\"dist-note\").hidden && $(\"dist-noise-key\").hidden ? 1 : 0, 1, 0);\n"
     "        $(\"method\").value = \"impulse\";\n"
     "        $(\"method\").dispatch(\"change\");\n",
     "        // a stepped measurement picked last keeps its own Distortion plot, without the sweep's controls\n"
     "        deliver({...steppedRes, run: 23});\n"
     "        check(\"a stepped measurement picked last: the sweep's Save CSV, line and key \\\"noise\\\" hidden (1 = hidden)\",\n"
     "              $(\"dist-csv\").hidden && $(\"dist-note\").hidden && $(\"dist-noise-key\").hidden ? 1 : 0, 1, 0);\n"
     "        vm.runInContext(\"FraHistory.toggle(FraHistory.last().id)\", sandbox);  // hidden again: run 21's sweep picked last\n"),
    # run 22's gated result before its room results
    ("        deliver(roomMsg(22, sampleBands));\n"
     "        check(\"fra_room for run 22: Room acoustics panel shown (1 = shown)\"",
     "        deliver(gated(22, lastGate().revision));  // run 22's measurement, picked last: the room results follow it\n"
     "        deliver(roomMsg(22, sampleBands));\n"
     "        check(\"fra_room for run 22: Room acoustics panel shown (1 = shown)\""),
]


def main():
    raw = CHECK.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    assert "const onlyNewest" not in t, "done already"
    for old, new in EDITS:
        assert t.count(old) == 1, old[:70]
        t = t.replace(old, new)
    CHECK.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("done:", len(EDITS), "edits")


if __name__ == "__main__":
    main()
