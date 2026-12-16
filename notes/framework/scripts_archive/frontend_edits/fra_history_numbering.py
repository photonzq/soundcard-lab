"""fra_page_check.js for the FRA history's own numbering (interfaces.md, Section 30.6; the user's choice): a measurement is
named by its number in the history, one above the largest number in the list when it arrives, in the list, the readout,
the result line ("Measurement N") and the files' names (fra-N.csv, fra-N-re-M.csv); the checks that expected the
engine's run number read the measurement's number instead, and a new check sees a deleted newest number come again.
Each anchor must occur exactly once; the file keeps its line ends.
Usage: python fra_history_numbering.py <repository root>
"""
import sys
from pathlib import Path

CHECK = Path(sys.argv[1]) / "frontend/checks/fra_page_check.js"
PICKED_RUN = 'vm.runInContext("FraHistory.last() ? FraHistory.last().result.run : 0", sandbox)'
MEASUREMENT = '/^Measurement \\d+ /.test($("result-info").textContent)'

EDITS = [
    ("// the measurement history keeps what was measured (Section 30.6): the one picked last stays shown, its run named\n"
     "check(\"reconnect to new engine PID: the history keeps the measurement picked last (1 = its run named)\",\n"
     "      /^Run \\d+ · /.test($(\"result-info\").textContent) ? 1 : 0, 1, 0);\n",
     "// the measurement history keeps what was measured (Section 30.6): the one picked last stays shown, its number named\n"
     "check(\"reconnect to new engine PID: the history keeps the measurement picked last (1 = its number named)\",\n"
     "      /^Measurement \\d+ · /.test($(\"result-info\").textContent) ? 1 : 0, 1, 0);\n"),
    ("    check(\"the gated result of run 7 on show (1 = yes)\", /^Run 7 /.test($(\"result-info\").textContent) ? 1 : 0, 1, 0);\n",
     f"    check(\"the gated result of run 7 on show (1 = yes)\", {PICKED_RUN} === 7 && {MEASUREMENT} ? 1 : 0, 1, 0);\n"),
    ("    check(\"FRA-12: and the result of run 7 stays on show (1 = yes)\", /^Run 7 /.test($(\"result-info\").textContent) ? 1 : 0,\n",
     f"    check(\"FRA-12: and the result of run 7 stays on show (1 = yes)\", {PICKED_RUN} === 7 && {MEASUREMENT} ? 1 : 0,\n"),
    ("    check(\"FRA-12: the reply: the result of run 8 (1 = yes)\", /^Run 8 /.test($(\"result-info\").textContent) ? 1 : 0, 1, 0);\n",
     f"    check(\"FRA-12: the reply: the result of run 8 (1 = yes)\", {PICKED_RUN} === 8 && {MEASUREMENT} ? 1 : 0, 1, 0);\n"),
    ("        const idOf = runNo => run(`FraHistory.list().find(e => e.result.run === ${runNo} && !e.result.stored_only).id`);\n",
     "        const idOf = runNo => run(`FraHistory.list().find(e => e.result.run === ${runNo} && !e.result.stored_only).id`);\n"
     "        // a measurement's number in the history, which names it on the page (the user's choice)\n"
     "        const noOf = runNo => run(`FraHistory.list().find(e => e.result.run === ${runNo} && !e.result.stored_only).no`);\n"),
    ("        check(\"history: the list newest first (1 = run 22's row first)\",\n"
     "              rowsNow()[0].textContent.includes(\"#22 stepped\") ? 1 : 0, 1, 0);\n",
     "        check(\"history: the list newest first (1 = run 22's row first)\",\n"
     "              rowsNow()[0].textContent.includes(`#${noOf(22)} stepped`) ? 1 : 0, 1, 0);\n"
     "        check(\"history: run 22 numbered one above the largest number before it\",\n"
     "              noOf(22), run(\"Math.max(...FraHistory.list().filter(e => e.result.run !== 22).map(e => e.no))\") + 1, 0);\n"),
    ('        checkText("Difference: each shown measurement\'s magnitude re the reference", md, "1000.0 Hz, #21 0.00, #22 1.00 dB re Ref");\n',
     '        const [n21, n22] = [noOf(21), noOf(22)];\n'
     '        checkText("Difference: each shown measurement\'s magnitude re the reference", md, `1000.0 Hz, #${n21} 0.00, #${n22} 1.00 dB re Ref`);\n'),
    ('        checkText("Difference: the phase re the reference", pd, "1000.0 Hz, #21 0.00, #22 -5.00 ° re Ref");\n',
     '        checkText("Difference: the phase re the reference", pd, `1000.0 Hz, #${n21} 0.00, #${n22} -5.00 ° re Ref`);\n'),
    ('        checkText("Ratio: 10^(1/20) = 1.12 times the reference", mr, "1000.0 Hz, #21 1.00, #22 1.12 × Ref");\n',
     '        checkText("Ratio: 10^(1/20) = 1.12 times the reference", mr, `1000.0 Hz, #${n21} 1.00, #${n22} 1.12 × Ref`);\n'),
    ('        checkText("Off: each measurement as measured", mo, "1000.0 Hz, #21 0.00, #22 1.00 dB");\n',
     '        checkText("Off: each measurement as measured", mo, `1000.0 Hz, #${n21} 0.00, #${n22} 1.00 dB`);\n'),
    ('        checkText("Save: run 22\'s CSV, its name", made.at(-1)?.download || "", "fra-run-22.csv");\n',
     '        checkText("Save: run 22\'s CSV, named by its number", made.at(-1)?.download || "", `fra-${n22}.csv`);\n'),
    ('        checkText("Save norm.: its name names both runs", made.at(-1)?.download || "", "fra-run-22-re-run-21.csv");\n',
     '        checkText("Save norm.: its name names both measurements", made.at(-1)?.download || "", `fra-${n22}-re-${n21}.csv`);\n'),
    ("        deliver({...res(24, [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]), normalized: true});\n"
     "        check(\"Delete: the same result sent again stays deleted (1 = not added)\",\n"
     "              rowsNow().some(b => b.textContent.includes(\"#24 \")) ? 0 : 1, 1, 0);\n",
     "        deliver({...res(24, [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]), normalized: true});\n"
     "        check(\"Delete: the same result sent again stays deleted (1 = not added)\",\n"
     "              run(\"FraHistory.list().some(e => e.result.run === 24)\") ? 0 : 1, 1, 0);\n"
     "        // the newest deleted, its number comes again: the next measurement is numbered from those left in the list\n"
     "        deliver(res(25, [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]));\n"
     "        check(\"numbering: after the newest was deleted, the next measurement takes its number again\",\n"
     "              run(\"FraHistory.last().no\"), no24, 0);\n"
     "        $(\"hist-del\").dispatch(\"click\");\n"),
    ("        $(\"hist-del\").dispatch(\"click\");\n"
     "        check(\"Delete: run 24 gone from the list (1 = gone)\", rowsNow().some(b => b.textContent.includes(\"#24 \")) ? 0 : 1, 1, 0);\n",
     "        const no24 = run(\"FraHistory.last().no\");\n"
     "        $(\"hist-del\").dispatch(\"click\");\n"
     "        check(\"Delete: run 24 gone from the list (1 = gone)\", run(\"FraHistory.list().some(e => e.result.run === 24)\") ? 0 : 1, 1, 0);\n"),
    ("              rowsNow()[0].textContent.includes(\"#7 stored\") && rowsNow()[0].textContent.endsWith(\"Ref\") ? 1 : 0, 1, 0);\n",
     "              rowsNow()[0].textContent.includes(`#${run(\"FraHistory.ref().no\")} stored`) &&\n"
     "              rowsNow()[0].textContent.endsWith(\"Ref\") ? 1 : 0, 1, 0);\n"),
    ("                  \"Run 7 · kept by Store before the history: gain and phase of H1 only\");\n",
     "                  `Measurement ${run(\"FraHistory.ref().no\")} · kept by Store before the history: gain and phase of H1 only`);\n"),
]


def main():
    raw = CHECK.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in EDITS:
        assert t.count(old) == 1, old[:80]
        t = t.replace(old, new)
    CHECK.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("done:", len(EDITS), "edits")


if __name__ == "__main__":
    main()
