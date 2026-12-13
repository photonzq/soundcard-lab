"""The Meters page and the Files page for the trend's log kept by the gateway (framework_plan.md, Section 55).

meters.html: the trend's Save CSV and Clear with hover texts saying that the trend plot and the gateway's log are
separate buffers, a Clear CSV button next to Save CSV, and a box "Log for Save CSV" with the length in hours (0.01 to
1000 h, 10 h at the start), the values kept and the megabytes on disk, and the gateway's reason when it cannot write.
meters.js: the trend's traces sent to the gateway on connecting and whenever they change; the box from the state's
meters_log; Save CSV from the gateway's log (with each trace's conversion when physical units are shown), or the
page's own hour where the gateway keeps no log; Clear CSV after a question; the trend's Clear question naming the
separate buffer. files.js: the log in the Files page's Meters group.

Run from the repository's root:  python notes/framework/scripts_archive/meters_log/page_meters_log.py
"""
from pathlib import Path

WEB = Path(__file__).resolve().parents[4] / "frontend" / "web"

SEPARATE = ("The trend plot on this page and the gateway's log behind the trend's Save CSV are separate buffers: each keeps its "
            "own values, and clearing one leaves the other.")


def edit(name, pairs):
    p = WEB / name
    s = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        assert s.count(old) == 1, (name, old[:80])
        s = s.replace(old, new)
    p.write_bytes(s.encode("utf-8"))
    print("edited", name)


edit("meters.html", [
    ("""</style>""", """#mt-log-info, #mt-log-err { min-height: 16px; margin: 2px 0; white-space: nowrap; overflow: hidden;
    text-overflow: ellipsis; }
</style>"""),
    ("""                    <button type="button" id="mt-tr-clear">Clear</button>
                    <button type="button" id="mt-tr-csv">Save CSV</button>""",
     f"""                    <button type="button" id="mt-tr-clear" title="Clears the trend plot's values on this page, after asking; the traces stay and collect again. {SEPARATE}">Clear</button>
                    <button type="button" id="mt-tr-csv" title="The gateway's log of the trend's traces, kept on disk for as long as Log for Save CSV says, in the units shown. {SEPARATE}">Save CSV</button>
                    <button type="button" id="mt-log-clear" title="Deletes the gateway's log behind Save CSV, after asking. {SEPARATE} The trend plot is not cleared.">Clear CSV</button>"""),
    ("""                <div id="mt-tr-list" class="trend-list small"></div>""",
     """                <details id="mt-log-box">
                    <summary id="mt-log-sum">Log for Save CSV</summary>
                    <div class="form">
                        <label for="mt-log-h">Kept by the gateway (h)</label>
                        <input id="mt-log-h" type="number" min="0.01" max="1000" step="any" value="10">
                    </div>
                    <p id="mt-log-info" class="small value"></p>
                    <p id="mt-log-err" class="small status-warning"></p>
                </details>
                <div id="mt-tr-list" class="trend-list small"></div>"""),
])

edit("meters.js", [
    # the traces to the gateway: on connecting, and when they change (through viewsChanged)
    ("""function viewsChanged() {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    const v = wantedViews();
    if (!viewsSent || Object.keys(v).some(k => v[k] !== viewsSent[k])) sendViews();
}""",
     """function viewsChanged() {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    const v = wantedViews();
    if (!viewsSent || Object.keys(v).some(k => v[k] !== viewsSent[k])) sendViews();
    sendLogTraces();
}

// ---- the gateway's log of the trend's traces (plan Section 55; interfaces.md, Section 19.7) ------------------------
// The gateway logs the traces of every Meters page open, to disk, for Save CSV; this page names its own on connecting
// and whenever they change. The trend plot keeps its own hour in this page: the two are separate buffers.
const logKey = t => `${t.reading}|${t.ch}|${t.unit}` + (t.reading === "level" ? `|${t.weighting}|${t.time}` : "");
let logSent = null;  // the list last sent on this connection
function sendLogTraces() {
    const list = trend.traces.map(t => ({key: logKey(t), reading: t.reading, ch: t.ch, unit: t.unit,
                                         weighting: t.weighting || "a", time: t.time || "f", title: longTitle(t)}));
    const text = JSON.stringify(list);
    if (text === logSent || !ws || ws.readyState !== WebSocket.OPEN) return;
    logSent = text;
    send({type: "meters", log_traces: list});
}

// The box under the trend's tools: the length, what is kept, and why the gateway cannot write, from the state's
// meters_log; a gateway without it leaves Save CSV to this page's hour. Written only when it changes (LCK-34).
let logShown = null;
function showLog(lg) {
    const h = lg ? lg.seconds : undefined;
    const input = $("mt-log-h");
    if (h === undefined || h === null) {
        setText($("mt-log-sum"), "Log for Save CSV: this page's last hour (the gateway keeps none)");
        if (!input.disabled) input.disabled = true;
        setText($("mt-log-info"), "");
        setText($("mt-log-err"), "");
        return;
    }
    if (input.disabled) input.disabled = false;
    if (document.activeElement !== input) {
        const v = String(+(h / 3600).toPrecision(6));
        if (input.value !== v) input.value = v;
    }
    setText($("mt-log-sum"), `Log for Save CSV: ${+(h / 3600).toPrecision(4)} h`);
    const parts = [`${fnum(lg.kept || 0, 10, 0, false)} values kept`,
                   `${lg.traces || 0} trace${lg.traces === 1 ? "" : "s"} logged now`];
    if (lg.bytes) parts.push(`${fnum(lg.bytes / 1e6, 6, 1, false)} MB on disk`);
    const info = parts.join(", ");
    if (info !== logShown) {
        logShown = info;
        setText($("mt-log-info"), info);
        $("mt-log-info").title = info;
    }
    const err = lg.error ? lg.error.replace(/^./, ch => ch.toUpperCase()) +
        ". Save CSV writes the last hour this page holds." : "";
    setText($("mt-log-err"), err);
    $("mt-log-err").title = err;
}
function setText(el, text) { if (el.textContent !== text) el.textContent = text; }

// Each trace's conversion to the units shown (converter and unitLabel), for the gateway's CSV under physical units.
function logConversions() {
    return trend.traces.map(t => {
        const c = {key: logKey(t), unit: unitLabel(t.unit, t.ch, t.reading), a: 1, b: 0, exp: false};
        if (peakAsValue(t.unit, t.ch, t.reading)) { c.a = CalUnits.factor(t.ch, "input"); c.exp = true; }
        else if (t.unit === "dBFS") c.b = CalUnits.offset(t.ch, "input") ?? 0;
        else if (t.unit === "FS") c.a = CalUnits.factor(t.ch, "input") ?? 1;
        return c;
    });
}"""),
    ("""        send({type: "meters", harmonics: harmSetting()});  // the setting kept in this browser (Section 26.6)""",
     """        send({type: "meters", harmonics: harmSetting()});  // the setting kept in this browser (Section 26.6)
        logSent = null;  // a new connection knows none of this page's trend traces (plan Section 55)
        sendLogTraces();"""),
    ("""    globalThis.ScmHistogram?.state(m.histogram);
    // the calibration in force""",
     """    globalThis.ScmHistogram?.state(m.histogram);
    showLog(m.meters_log);
    // the calibration in force"""),
    # Save CSV: the gateway's log, else this page's hour
    ("""function saveCsv() {
    if (!trend.traces.some(t => t.ts.length)) return trendSay("Nothing to save yet.");""",
     """function saveCsv() {
    const lg = lastState && lastState.meters_log;
    if (lg && !lg.error) {  // the gateway's log from disk, converted as this page shows the values
        if (!lg.kept) return trendSay("Nothing to save yet.");
        const physical = CalUnits.system() !== "fs";
        const q = physical ? `?conv=${encodeURIComponent(JSON.stringify(logConversions()))}` +
            `&cal=${encodeURIComponent(CalUnits.describe())}` : "";
        const a = document.createElement("a");
        a.href = "/api/trace/meters_log.csv" + q;
        a.setAttribute("download", "");
        a.click();
        trendSay("");
        return;
    }
    if (!trend.traces.some(t => t.ts.length)) return trendSay("Nothing to save yet.");"""),
    # the trend's Clear names the separate buffer
    ("""    if (n && !confirm(`Clear the ${n} values of the trend? The traces stay and collect again; the trend's Save CSV ` +
                      "keeps the values first.")) return;""",
     """    if (n && !confirm(`Clear the ${n} values of the trend plot? The traces stay and collect again.\\n\\n` +
                      "The gateway's log behind the trend's Save CSV is a separate buffer and keeps its values.")) return;"""),
    ("""$("mt-tr-csv").addEventListener("click", saveCsv);""",
     """$("mt-tr-csv").addEventListener("click", saveCsv);
$("mt-log-clear").addEventListener("click", () => {
    const lg = lastState && lastState.meters_log;
    if (!lg) return trendSay("This gateway keeps no log; the trend's Clear clears this page's values.");
    if (!confirm(`Delete the gateway's log behind the trend's Save CSV (${lg.kept || 0} values)? This cannot be undone.\\n\\n` +
                 "The trend plot on this page is a separate buffer and keeps its values.")) return;
    send({type: "meters", log_clear: true});
});
$("mt-log-h").addEventListener("change", () => {  // hours on the page, 0.01 to 1000; seconds to the gateway
    let hours = parseFloat($("mt-log-h").value);
    if (!Number.isFinite(hours)) return;
    hours = Math.min(Math.max(hours, 0.01), 1000);
    $("mt-log-h").value = String(hours);
    send({type: "meters", log_s: hours * 3600});
});"""),
])

edit("files.js", [
    ("""    ["Meters", [["meters", "Meters", "The newest interval of the meters: a row per quantity, a column per input channel"]]],""",
     """    ["Meters", [["meters", "Meters", "The newest interval of the meters: a row per quantity, a column per input channel"],
        ["meters_log", "Trend log", "The gateway's log of the Meters trend's traces, in full-scale units: a row per value"]]],"""),
])
