"""Meters page: the trend's CSV log length ("Kept by the gateway (h)") and its status lines move out of the folding box
"Log for Save CSV" into the trend's tools, right of Clear CSV; Start saving loses its 8em minimum width and becomes as
wide as its longer label; the status line's numbers are written as markup (they were shown as raw markup text) with a
plain-text hover. Edits meters.html, meters.js, checks/meters_page_check.js, framework_plan.md (Sections 55.4, 55.5)
and interfaces.md. Each replacement must match exactly once. Argument: the repository root.

    python edit_meters_log_row.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: expected one match, found {n}: {old[:80]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


HTML = "frontend/web/meters.html"
JS = "frontend/web/meters.js"
CHECK = "frontend/checks/meters_page_check.js"
PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"

edit(HTML, [
    ("""#mt-log-rec { min-width: 8em; }  /* one width for Start saving and Stop saving (plan Section 56) */
#mt-log-info, #mt-log-err { min-height: 16px; margin: 2px 0; white-space: nowrap; overflow: hidden;
    text-overflow: ellipsis; }
""",
     """/* The CSV log's controls (Start saving, Save CSV, Clear CSV and the length) in one group that wraps as a whole, the
   buttons 12 px apart as the row's others, so that the length stays right of Clear CSV; the log's status right of the
   group in room of its own, two lines of 16 px (what is kept; the gateway's reason when it cannot write), cut with an
   ellipsis and whole on hover, so that no message moves a control (plan Section 55.5). */
.mt-log-group { gap: 12px; }
#mt-log-rec { min-width: 6.6em; }  /* as wide as Start saving, the longer label, so Stop saving moves nothing (Section 56) */
#mt-log-h { width: 9ch; }
#mt-log-status { flex: 1 1 32ch; min-width: 24ch; display: flex; flex-direction: column; }
#mt-log-info, #mt-log-err { min-height: 16px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
"""),
    ("""                    <button type="button" id="mt-log-rec" aria-pressed="false" title="Starts or stops the gateway's log of the trend's traces behind Save CSV, written to the data folder for as long as Log for Save CSV says;""",
     """                    <span class="meter-group mt-log-group"><button type="button" id="mt-log-rec" aria-pressed="false" title="Starts or stops the gateway's log of the trend's traces behind Save CSV, written to the data folder for as long as Kept by the gateway (h) says;"""),
    ("""                    <button type="button" id="mt-tr-csv" title="The gateway's log of the trend's traces, kept on disk for as long as Log for Save CSV says,""",
     """                        <button type="button" id="mt-tr-csv" title="The gateway's log of the trend's traces, kept on disk for as long as Kept by the gateway (h) says,"""),
    ("""                    <button type="button" id="mt-log-clear" title=""",
     """                        <button type="button" id="mt-log-clear" title="""),
    ("""The trend plot is not cleared.">Clear CSV</button>
                    <span id="mt-tr-info" class="small value" role="status"></span>
                </div>
                <details id="mt-log-box">
                    <summary id="mt-log-sum">Log for Save CSV</summary>
                    <div class="form">
                        <label for="mt-log-h">Kept by the gateway (h)</label>
                        <input id="mt-log-h" type="number" min="0.01" max="1000" step="any" value="10">
                    </div>
                    <p id="mt-log-info" class="small value"></p>
                    <p id="mt-log-err" class="small status-warning"></p>
                </details>
""",
     """The trend plot is not cleared.">Clear CSV</button>
                        <span class="meter-group"><label for="mt-log-h">Kept by the gateway (h)</label>
                            <input id="mt-log-h" type="number" min="0.01" max="1000" step="any" value="10" title="How long the gateway keeps its log behind Save CSV, in hours, from 0.01 to 1000; 10 when the gateway starts"></span></span>
                    <span id="mt-log-status"><span id="mt-log-info" class="small value"></span>
                        <span id="mt-log-err" class="small status-warning"></span></span>
                    <span id="mt-tr-info" class="small value" role="status"></span>
                </div>
"""),
])

edit(JS, [
    ("""// The box under the trend's tools: the length, what is kept, and why the gateway cannot write, from the state's
// meters_log; a gateway without it leaves Save CSV to this page's hour. Written only when it changes (LCK-34).
let logShown = null, logRecShown = null;
function showLog(lg) {
    const h = lg ? lg.seconds : undefined;
    const input = $("mt-log-h");
    if (h === undefined || h === null) {
        setText($("mt-log-sum"), "Log for Save CSV: this page's last hour (the gateway keeps none)");
        if (!input.disabled) input.disabled = true;
        if (!$("mt-log-rec").disabled) $("mt-log-rec").disabled = true;
        setText($("mt-log-info"), "");
        setText($("mt-log-err"), "");
        return;
    }
""",
     """// The CSV log's length and status in the trend's tools, right of Clear CSV (plan Section 55.5): the length, what is
// kept, and why the gateway cannot write, from the state's meters_log; a gateway without it leaves Save CSV to this
// page's hour. Written only when it changes (LCK-34).
let logShown = null, logRecShown = null;
function showLog(lg) {
    const h = lg ? lg.seconds : undefined;
    const input = $("mt-log-h");
    if (h === undefined || h === null) {
        if (!input.disabled) input.disabled = true;
        if (!$("mt-log-rec").disabled) $("mt-log-rec").disabled = true;
        showLogInfo("Save CSV writes this page's last hour (the gateway keeps no log)");
        setText($("mt-log-err"), "");
        $("mt-log-err").title = "";
        return;
    }
"""),
    ("""    setText($("mt-log-sum"), `Log for Save CSV: ${+(h / 3600).toPrecision(4)} h, ${rec ? "saving" : "not saving"}`);
    const parts = !rec && !lg.kept ? ["not saving: Save CSV writes the last hour this page holds"] :
        [`${fnum(lg.kept || 0, 10, 0, false)} values kept`, `${lg.traces || 0} trace${lg.traces === 1 ? "" : "s"} logged now`];
    if (lg.bytes && (rec || lg.kept)) parts.push(`${fnum(lg.bytes / 1e6, 6, 1, false)} MB on disk`);
    const info = parts.join(", ");
    if (info !== logShown) {
        logShown = info;
        setText($("mt-log-info"), info);
        $("mt-log-info").title = info;
    }
""",
     """    // the numbers in boxes of fixed width (fnum's markup), so that the line holds still as they grow; the hover the
    // same words in plain text
    const kept = lg.kept || 0, traces = `${lg.traces || 0} trace${lg.traces === 1 ? "" : "s"} logged now`;
    if (!rec && !kept) {
        showLogInfo("not saving: Save CSV writes the last hour this page holds");
    } else {
        const mb = (lg.bytes || 0) / 1e6;
        showLogInfo(`${kept} values kept, ${traces}` + (lg.bytes ? `, ${fixedText(mb, 1)} MB on disk` : ""),
                    `${fnum(kept, 10, 0, false)} values kept, ${traces}` +
                    (lg.bytes ? `, ${fnum(mb, 6, 1, false)} MB on disk` : ""));
    }
"""),
    ("""function setText(el, text) { if (el.textContent !== text) el.textContent = text; }""",
     """function showLogInfo(text, html) {  // the log's status line: plain text, or markup with the same words as its hover
    const el = $("mt-log-info"), key = html === undefined ? "t:" + text : "h:" + html;
    if (key === logShown) return;
    logShown = key;
    if (html === undefined) el.textContent = text; else el.innerHTML = html;
    el.title = text;
}
function setText(el, text) { if (el.textContent !== text) el.textContent = text; }"""),
])

edit(CHECK, [
    ("""check("a gateway without the log: the box says Save CSV writes this page's hour (1 = yes)",
      L.byId("mt-log-sum").textContent === "Log for Save CSV: this page's last hour (the gateway keeps none)" &&
      L.byId("mt-log-h").disabled === true ? 1 : 0, 1, 0);""",
     """check("a gateway without the log: the line says Save CSV writes this page's hour, the length is off (1 = yes)",
      L.byId("mt-log-info").textContent === "Save CSV writes this page's last hour (the gateway keeps no log)" &&
      L.byId("mt-log-h").disabled === true ? 1 : 0, 1, 0);
// the log's length and status sit in the trend's tools right of Clear CSV, in no folding box (plan Section 55.5)
const toolsHtml = pageHtml.slice(pageHtml.indexOf('id="mt-tr-ch"'), pageHtml.indexOf('id="mt-tr-list"'));
const toolAt = id => toolsHtml.indexOf(`id="${id}"`);
check("the log's length and its two status lines follow Clear CSV in the trend's tools, no folding box (1 = yes)",
      toolAt("mt-log-clear") > 0 && toolAt("mt-log-clear") < toolAt("mt-log-h") &&
      toolAt("mt-log-h") < toolAt("mt-log-info") && toolAt("mt-log-info") < toolAt("mt-log-err") &&
      toolAt("mt-log-err") < toolAt("mt-tr-info") && !toolsHtml.includes("<details") &&
      !pageHtml.includes("mt-log-box") && !pageHtml.includes("mt-log-sum") ? 1 : 0, 1, 0);"""),
    ("""check("the gateway's log: 10 h in the box and its summary (1 = yes)",
      L.byId("mt-log-h").value === "10" && L.byId("mt-log-sum").textContent === "Log for Save CSV: 10 h, not saving" &&
      L.byId("mt-log-h").disabled === false ? 1 : 0, 1, 0);
check("  the values kept, the traces and the megabytes on disk (1 = yes)",
      /values kept, 1 trace logged now, .*MB on disk$/.test(L.byId("mt-log-info").textContent) ? 1 : 0, 1, 0);""",
     """check("the gateway's log: 10 h in the length's box, which is on (1 = yes)",
      L.byId("mt-log-h").value === "10" && L.byId("mt-log-h").disabled === false ? 1 : 0, 1, 0);
check("  the values kept, the traces and the megabytes on disk, as text and not as markup (1 = yes)",
      L.byId("mt-log-info").textContent === "1234 values kept, 1 trace logged now, 5.2 MB on disk" &&
      L.byId("mt-log-info").title === "1234 values kept, 1 trace logged now, 5.2 MB on disk" &&
      (L.byId("mt-log-info").innerHTML.match(/class="fw"/g) || []).length === 2 ? 1 : 0, 1, 0);"""),
    ("""check("saving: the button reads Stop saving, the summary says saving (1 = yes)",
      L.byId("mt-log-rec").textContent === "Stop saving" &&
      L.byId("mt-log-sum").textContent === "Log for Save CSV: 10 h, saving" ? 1 : 0, 1, 0);""",
     """check("saving: the button reads Stop saving (1 = yes)", L.byId("mt-log-rec").textContent === "Stop saving" ? 1 : 0,
      1, 0);"""),
])

edit(PLAN, [
    ("""gateway without the log, or one that cannot write it, leaves Save CSV to the hour the page holds, and the box says so.""",
     """gateway without the log, or one that cannot write it, leaves Save CSV to the hour the page holds, and the page says so."""),
    ("""Under the trend's tools a folding box, "Log for Save CSV", sets the length as "Kept by the gateway (h)", from 0.01 h to
1000 h, 10 h at the start, and gives the values kept, the traces logged now and the megabytes on disk, with a line of
its own for the gateway's reason when it cannot write.""",
     """In the trend's tools, right of Clear CSV, the entry "Kept by the gateway (h)" sets the length, from 0.01 h to 1000 h,
10 h at the start, and a status line right of it gives the values kept, the traces logged now and the megabytes on
disk, with a line of its own under it for the gateway's reason when it cannot write. These first sat in a folding box,
"Log for Save CSV", under the tools; the user asked for them beside Clear CSV. Start saving, Save CSV, Clear CSV and
the entry wrap to a new line together, so that the entry and the status stay right of Clear CSV at any width of the
window, and the status keeps two lines of 16 px of its own, cut with an ellipsis and whole on hover, so that no message
moves a control. Start saving is as wide as its longer label, no wider. Save CSV stays a button and does not become a
link like the Lock-in page's: when the log holds nothing or cannot be written it writes the hour the page holds, and
under physical units its address carries the page's conversions, both made by the page's script."""),
])

edit(IFACE, [
    ("""sends `log_clear`; the box "Log for Save CSV" sends `log_s` in seconds from hours, 0.01 to 1000.""",
     """sends `log_clear`; the entry "Kept by the gateway (h)", right of Clear CSV, sends `log_s` in seconds from hours, 0.01
to 1000."""),
])
