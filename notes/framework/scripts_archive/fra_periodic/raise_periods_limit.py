"""Raise the FRA's periods averaged from 64 to 65535 (the command's 16 bits) across engine, page, checks and notes."""
from pathlib import Path


def edit(path, pairs):
    p = Path(path)
    t = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert t.count(old) == 1, (path, old[:80])
        t = t.replace(old, new)
    p.write_text(t, encoding="utf-8")


edit("engine/src/fra_run.cpp", [
    ('if (periodic && (cfg.points < 1 || cfg.points > 64)) return fit("Periods averaged: 1 to 64.");',
     '// up to the 16 bits of the command (interfaces.md, Section 13); the run reads one period at a time, so the count\n'
     '    // costs time, not memory (framework_plan.md, Section 40)\n'
     '    if (periodic && (cfg.points < 1 || cfg.points > 65535)) return fit("Periods averaged: 1 to 65535.");'),
])
edit("notes/framework/scripts_archive/engine_diagnostics/dsp_checks.cpp", [
    ('c = swept; c.excitation = 4; c.order = 12; c.points = 65; add("MLS averaged 65 times", c, "Periods averaged: 1 to 64.");',
     'c = swept; c.excitation = 4; c.order = 12; c.points = 65536; add("MLS averaged 65536 times", c, "Periods averaged: 1 to 65535.");'),
])
edit("frontend/web/fra.html", [
    ('<input id="fra-repeats" type="number" min="1" max="64" value="4"',
     '<input id="fra-repeats" type="number" min="1" max="65535" value="4"'),
    ('raise the order for a longer response.</span>',
     'raise the order for a longer response. The run lasts P + 1 periods of 2^order samples (2^order - 1 for the MLS): '
     'at 48 kHz, 64 periods of order 17 take about 3 minutes and 1000 periods of order 10 about 21 seconds. The '
     "field's tooltip gives the length of the run as set, the progress line the time left, and Cancel keeps the "
     'average of the periods measured so far.</span>'),
])
edit("frontend/web/fra.js", [
    ('''    else if (next.phase === "measuring" && periodicMode() && next.total > 1)  // the periods averaged, then the analysis
        putHtml(message, "Averaged " + fnum(next.done, 2, 0, false) + " of " + fnum(next.total - 1, 2, 0, false) +
            " periods.");''',
     '''    else if (next.phase === "measuring" && periodicMode() && next.total > 1) {  // the periods averaged, then the analysis
        const left = periodicRunSeconds(next.total - 1 - next.done, 0);  // the periods still to play
        putHtml(message, "Averaged " + fnum(next.done, 5, 0, false) + " of " + fnum(next.total - 1, 5, 0, false) +
            " periods" + (left > 0 ? ", about " + durationText(left) + " left." : "."));
    }'''),
    ('''el("excitation").addEventListener("change", showState);''',
     '''el("excitation").addEventListener("change", showState);
// The length of a periodic run as set, in the tooltip of Periods averaged (up to 65535 periods: a run can take hours)
for (const name of ["repeats", "order", "excitation"]) el(name).addEventListener("input", showRunLength);'''),
    ('''function showState() {''',
     '''// The time of `periods` periods of the periodic excitation as set, plus `lead` lead-in periods (a run plays one), at
// the input's rate: 2^order frames a period, 2^order - 1 for the MLS (code 4; interfaces.md, Section 13). Null while
// the rate or the order is not known.
function periodicRunSeconds(periods = Number(el("repeats").value), lead = 1) {
    const rate = deviceState?.input?.rate, order = Number(el("order").value);
    if (!(rate > 0) || !(order >= 10 && order <= 17) || !(periods >= 0)) return null;
    const n = 2 ** order - (Number(el("excitation").value) === 4 ? 1 : 0);
    return (periods + lead) * n / rate;
}

function durationText(s) {
    if (s >= 3600) return (s / 3600).toFixed(1) + " h";
    if (s >= 59.95) { const r = Math.round(s); return Math.floor(r / 60) + " min " + (r % 60) + " s"; }
    return s.toFixed(1) + " s";
}

function showRunLength() {
    const s = periodicMode() ? periodicRunSeconds() : null;
    put(el("repeats"), "title", s === null ? "" : `The run as set lasts about ${durationText(s)} (one lead-in period ` +
        `and the periods averaged)`);
}

function showState() {'''),
    ("""    outputBoxes(Math.min(outs?.channels ?? 0, 32));
    showShared();
""", """    outputBoxes(Math.min(outs?.channels ?? 0, 32));
    showShared();
    showRunLength();  // the rate or the method may have changed
"""),
])
edit("frontend/checks/fra_page_check.js", [
    ('check("periods averaged: 1 to 64", Number($("repeats").max), 64, 0);',
     'check("periods averaged: 1 to 65535 (the command\'s 16 bits)", Number($("repeats").max), 65535, 0);'),
    ('        $("repeats").value = "16";\n        $("start").click();\n', '        // the run\'s length as set, in the field\'s tooltip: (P + 1) periods of 2^order frames (2^order - 1 for the MLS)\n        const runLength = (p, order, exc) => {\n            $("repeats").value = String(p);\n            $("order").value = String(order);\n            $("excitation").value = String(exc);\n            $("excitation").dispatch("change");\n            $("repeats").dispatch("input");\n            return $("repeats").title;\n        };\n        checkText("run length: 1000 periods of order 10 at 48 kHz, 1001 x 1024 / 48000 = 21.355 s", runLength(1000, 10, 2),\n                  "The run as set lasts about 21.4 s (one lead-in period and the periods averaged)");\n        checkText("run length: the MLS, 64 periods of order 17, 65 x 131071 / 48000 = 177.49 s", runLength(64, 17, 4),\n                  "The run as set lasts about 2 min 57 s (one lead-in period and the periods averaged)");\n        checkText("run length: 65535 periods of order 17, 65536 x 131072 / 48000 = 178957 s", runLength(65535, 17, 2),\n                  "The run as set lasts about 49.7 h (one lead-in period and the periods averaged)");\n        checkText("run length: none for the logarithmic sweep", runLength(16, 15, 0), "");\n        runLength(16, 15, 2);\n' + '        $("start").click();\n'),
    ('        checkText("measuring: the periods averaged so far", $("message").textContent, "Averaged 5 of 16 periods.");',
     '        checkText("measuring: the periods averaged so far and the time left, 11 x 32768 / 48000 = 7.509 s",\n                  $("message").textContent, "Averaged 5 of 16 periods, about 7.5 s left.");'),
])
edit("notes/framework/interfaces.md", [
    ("`repeats` (the periods averaged, 1 to 64)", "`repeats` (the periods averaged, 1 to 65535)"),
    ("(bits 0 to 15; 1 to 64 for the periodic excitations)", "(bits 0 to 15; 1 to 65535 for the periodic excitations)"),
    ("the $P$ periods averaged (1 to 64), ramped", "the $P$ periods averaged (1 to 65535), ramped"),
])
edit("notes/framework/framework_plan.md", [
    ("$m$ the sequence order (10 to 17) and $P$ the periods averaged (1 to 64).",
     "$m$ the sequence order (10 to 17) and $P$ the periods averaged (1 to 65535, the command's 16 bits; first 1 to 64,\n"
     "raised at the user's request, since the run reads one period at a time and the count costs time, not memory)."),
    ('the refusals "Periods averaged: 1 to 64.",', 'the refusals "Periods averaged: 1 to 65535." (first "1 to 64."),'),
    ("| Periods averaged | 1 to 64 | 64 periods of order 17 at 48 kHz take $65 \\times 2.73 = 177$ s; the noise falls by $10\\log_{10} 64 = 18$ dB in power |",
     "| Periods averaged | 1 to 65535 | A run lasts $(P + 1) N / f_s$: 64 periods of order 17 at 48 kHz take $65 \\times 2.73 = 177$ s, and 1000 periods of order 10 take $1001 \\times 1024 / 48\\,000 = 21.4$ s; the noise falls by $10\\log_{10} P$ dB in power, 18 dB for 64 periods and 30 dB for 1000. The page gives the run's length in the field's tooltip and the time left while it runs, and Cancel keeps the average so far. The engine publishes the average so far after every period, and the gateway "
     "reads it at most every 0.25 s, so many short periods do not flood the page |"),
])
print("ok")
