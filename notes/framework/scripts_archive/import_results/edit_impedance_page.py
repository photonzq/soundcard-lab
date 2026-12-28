"""The Impedance page's half of the ZMA import (plan Section 169; interfaces.md, Section 13.1): the button Import ZMA...
with its file input and its information in the Sweep panel, the file's text sent to the gateway as device_import with
the page's own refusal of a file too large for a page message, the result bar and the T/S captures naming an imported
file, and the measured-only readouts (H_m, the uncorrected curve) left out for it. Each edit is an exact replacement
that must occur once; the files keep their CRLF line ends.

    python edit_impedance_page.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
WEB = ROOT / "frontend" / "web"

HELP = (
    "Import ZMA… reads a text file of one line per frequency: the frequency in Hz, |Z| in Ω and the phase in degrees, "
    "separated by spaces, tabs, commas or semicolons, with a decimal point (a decimal comma is refused). A line that "
    "does not start with a number, such as a header or a comment starting with *, # or ;, is skipped. The points are "
    "sorted by frequency, a frequency repeated is kept once, and the file must hold 2 to 200 000 points in at most "
    "about 1 MB. This is the layout of the .zma files that loudspeaker programs exchange and that Save ZMA writes. The "
    "gateway shows the file as the device's result, as written, without applying the calibration, until the device's "
    "next sweep or Clear; the representations, Save result CSV, Save ZMA, the Files page and the T/S captures take it "
    "as they take a sweep. A ZMA file holds no coherence, no measured ratio and no uncorrected impedance, so those "
    "readouts stay empty.")

HTML = [
    ("""                <button id="imp-zma" type="button" disabled title="Frequency, |Z| and phase, for loudspeaker programs">Save ZMA</button>
            </div>
""",
     """                <button id="imp-zma" type="button" disabled title="Frequency, |Z| and phase, for loudspeaker programs">Save ZMA</button>
            </div>
            <div class="buttons imp-save">
                <button id="imp-zma-import" type="button" disabled title="Shows a ZMA file as the device's result until its next sweep">Import ZMA…</button><button type="button" class="info" id="imp-zma-help-i" data-info="imp-zma-help" aria-label="Information">&#xE946;</button><span id="imp-zma-help" class="info-pop" popover="manual">""" + HELP + """</span>
                <input id="imp-zma-file" type="file" accept=".zma,.txt,.dat,text/plain" hidden>
            </div>
"""),
]

CSS = [
    (""".imp-main .imp-save { margin-top: 6px; }  /* two rows: Save result CSV and Save ZMA, then Snapshot and Clear,
   which do not fit one line of the 320 px side bar together (impedance_plan.md, Section 9.4) */""",
     """.imp-main .imp-save { margin-top: 6px; }  /* rows of two: Save result CSV and Save ZMA, then Import ZMA… with its
   information (framework_plan.md, Section 169), then Snapshot and Clear, which do not fit one line of the 320 px side
   bar together (impedance_plan.md, Section 9.4) */"""),
]

JS = [
    # the measured ratio at the cursor: none for an imported file (its h_re and h_im are nulls)
    ("""    if (key === "h_m") {
        const a = Math.hypot(result.h_re[i], result.h_im[i]);""",
     """    if (key === "h_m") {
        if (!Number.isFinite(result.h_re[i]) || !Number.isFinite(result.h_im[i])) return "-";  // an imported file's
        const a = Math.hypot(result.h_re[i], result.h_im[i]);"""),
    # the uncorrected curve: none for an imported file
    ("""    if ($("show-raw").checked && result.raw_re && result.raw_im)""",
     """    if ($("show-raw").checked && result.raw_re && result.raw_im && !result.imported)"""),
    ("""    const showRaw = has && $("show-raw").checked;""",
     """    const showRaw = has && $("show-raw").checked && !result.imported;  // a ZMA file has no uncorrected impedance"""),
    # Clear's question
    ("""    if (confirm("Clear the device's sweep? It is gone unless it was saved or snapshotted."))""",
     """    if (confirm(result?.imported ? `Clear the imported file ${result.imported.name}? The file itself stays.` :
        "Clear the device's sweep? It is gone unless it was saved or snapshotted."))"""),
    # the result bar
    ("""    if (result) {
        const t = clock(result.measured_at);
        put(info, `Run ${result.run} at ${t}""",
     """    if (result?.imported) {  // a ZMA file (framework_plan.md, Section 169): as written, no correction applied
        put(info, `Imported from ${result.imported.name} at ${clock(result.measured_at)} · ${result.f.length} ` +
            "points · |Z| and phase as the file gives them, no calibration applied");
        return;
    }
    if (result) {
        const t = clock(result.measured_at);
        put(info, `Run ${result.run} at ${t}"""),
    # the T/S captures
    ("""    return `run ${sw.run}${when ? " (" + when + ")" : ""}, ${sw.points} pts${range}`;""",
     """    const what = sw.imported ? `imported ${sw.imported}` : `run ${sw.run}`;  // a ZMA file by its name (Section 169)
    return `${what}${when ? " (" + when + ")" : ""}, ${sw.points} pts${range}`;"""),
    # the Sweep panel's line: the page's own refusal of a file first
    ("""    const said = panelReply("device"), fraHolds = otherRun && said?.kind !== "error";""",
     """    const said = deviceLocal ? {text: deviceLocal, kind: "error"} : panelReply("device"),
        fraHolds = otherRun && said?.kind !== "error";"""),
    ("""    $("csv").disabled = $("zma").disabled = !has;""",
     """    $("csv").disabled = $("zma").disabled = !has;
    // the gateway refuses a file while the device is swept, whose result would replace it (Section 169)
    $("zma-import").disabled = socket?.readyState !== WebSocket.OPEN || imp.pending === "device";"""),
    # the button and the file
    ("""$("csv").addEventListener("click", () => download("/impedance/result.csv"));
$("zma").addEventListener("click", () => download("/impedance/result.zma"));
""",
     """$("csv").addEventListener("click", () => download("/impedance/result.csv"));
$("zma").addEventListener("click", () => download("/impedance/result.zma"));
// Import ZMA (framework_plan.md, Section 169; interfaces.md, Section 13.1): the file's text goes to the gateway, which
// reads it and shows it as the device's result until the device's next sweep or Clear, its reply in the Sweep panel's
// line. A page message holds 1 MiB at most (server.cpp, ws_data), so a larger file is refused here, on the same line,
// until the next action of the panel.
const PAGE_MESSAGE_MAX = 1 << 20;
let deviceLocal = "";
for (const id of ["measure", "cancel", "clear", "zma-import"])
    $(id).addEventListener("click", () => { if (deviceLocal) { deviceLocal = ""; showState(); } });
$("zma-import").addEventListener("click", () => $("zma-file").click());
$("zma-file").addEventListener("change", async () => {
    const file = $("zma-file").files[0];
    $("zma-file").value = "";
    if (!file) return;
    let text;
    try {
        text = await file.text();
    } catch (e) {
        deviceLocal = `Not imported: ${file.name} could not be read.`;
        showState();
        return;
    }
    const m = {action: "device_import", name: file.name, text};
    const bytes = new TextEncoder().encode(JSON.stringify({type: "impedance", ...m})).length;
    if (bytes > PAGE_MESSAGE_MAX) {
        deviceLocal = `Not imported: ${file.name} is too large to send, ${(bytes / 1048576).toFixed(1)} MiB as a ` +
            "message, 1 MiB at most.";
        showState();
        return;
    }
    send(m);
});
"""),
]


def apply(path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path.name)


apply(WEB / "impedance.html", HTML)
apply(WEB / "impedance.css", CSS)
apply(WEB / "impedance.js", JS)
