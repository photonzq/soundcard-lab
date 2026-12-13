"""Start saving / Stop saving on the Lock-in and Meters pages (framework_plan.md, Section 56).

lockin.html, lockin.css, lockin.js: a button next to Save CSV, "Start saving" or "Stop saving" as the state's
history_recording says (its width reserved, so that the label's change moves nothing), the box's summary saying
whether the gateway is saving, and the line saying what Save CSV gives while nothing is recorded. meters.html and
meters.js: the same with meters_log.recording; Save CSV takes the gateway's log only when it holds values, else the
page's own hour.

Run from the repository's root:  python notes/framework/scripts_archive/recording_optin/page_recording.py
"""
from pathlib import Path

WEB = Path(__file__).resolve().parents[4] / "frontend" / "web"

LI_TITLE = ("Starts or stops writing the gateway's history behind Save CSV to the data folder, for as long as History "
            "for Save CSV says; saving is off when the gateway starts. Stop saving keeps what was written for Save CSV, "
            "and Start saving again continues it, with a gap. While nothing is recorded, Save CSV gives the last 10 "
            "minutes the gateway keeps in memory.")
MT_TITLE = ("Starts or stops the gateway's log of the trend's traces behind Save CSV, written to the data folder for as "
            "long as Log for Save CSV says; saving is off when the gateway starts. Stop saving keeps what was written "
            "for Save CSV, and Start saving again continues it, with a gap. While nothing is recorded, Save CSV writes "
            "the last hour this page holds.")


LET_OLD = None  # set below from the page itself: the line that declares histShown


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


LET_OLD = next(l for l in (WEB / "lockin.js").read_text(encoding="utf-8").splitlines() if l.startswith("let histShown"))

edit("lockin.html", [
    ("""<a id="li-strip-csv" class="small\"""",
     f"""<button type="button" id="li-strip-rec" class="small" aria-pressed="false" title="{LI_TITLE}">Start saving</button><a id="li-strip-csv" class="small\""""),
])
edit("lockin.css", [
    ("""#li-hist-info, #li-hist-cap { min-height: 16px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }""",
     """#li-hist-info, #li-hist-cap { min-height: 16px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
/* Start saving / Stop saving keeps one width, so that its label's change moves nothing (plan Section 56). */
#li-strip-rec { min-width: 8em; }"""),
])
edit("lockin.js", [
    ("""    if (h === undefined || h === null) {
        setText($("li-hist-sum"), "History for Save CSV: not offered by this gateway");
        setProp($("li-hist"), "disabled", true);
        return;
    }""",
     """    if (h === undefined || h === null) {
        setText($("li-hist-sum"), "History for Save CSV: not offered by this gateway");
        setProp($("li-hist"), "disabled", true);
        setProp($("li-strip-rec"), "disabled", true);
        return;
    }
    // saving to disk is the page's choice, off when the gateway starts (plan Section 56); a gateway without the
    // history on disk has no history_recording, and the button stays disabled
    const rec = cfg.history_recording;
    setProp($("li-strip-rec"), "disabled", rec === undefined);
    if (recShown !== rec) {
        recShown = rec;
        $("li-strip-rec").textContent = rec ? "Stop saving" : "Start saving";
        $("li-strip-rec").setAttribute("aria-pressed", rec ? "true" : "false");
    }"""),
    ("""    setText($("li-hist-sum"), `History for Save CSV: ${+(h / 3600).toPrecision(4)} h`);""",
     """    setText($("li-hist-sum"), `History for Save CSV: ${+(h / 3600).toPrecision(4)} h` +
        (rec === undefined ? "" : rec ? ", saving" : ", not saving"));"""),
    ("""    const frames = cfg.history_frames, kept = cfg.history_kept;
    const parts = [];
    if (frames) parts.push(`room for ${frames} frames`);
    if (kept !== undefined && kept !== null) parts.push(`${fnum(kept, 10, 0, false)} kept so far`);
    if (cfg.history_bytes) parts.push(`${fnum(cfg.history_bytes / 1e6, 6, 1, false)} MB on disk`);""",
     """    const frames = cfg.history_frames, kept = cfg.history_kept;
    const parts = [];
    if (rec === false && !kept) {
        parts.push("not saving: Save CSV gives the last 10 minutes kept in memory");
    } else {
        if (frames) parts.push(`room for ${frames} frames`);
        if (kept !== undefined && kept !== null) parts.push(`${fnum(kept, 10, 0, false)} kept so far`);
        if (cfg.history_bytes) parts.push(`${fnum(cfg.history_bytes / 1e6, 6, 1, false)} MB on disk`);
    }"""),
    ("""$("li-strip-clear").addEventListener("click", () => {  // Clear CSV, after asking""",
     """$("li-strip-rec").addEventListener("click", () => {  // Start saving / Stop saving (plan Section 56)
    if (!cfg || cfg.history_recording === undefined) return;
    send({type: "lockin", history_record: !cfg.history_recording});
});
$("li-strip-clear").addEventListener("click", () => {  // Clear CSV, after asking"""),
])

edit("lockin.js", [(LET_OLD, LET_OLD + "\nlet recShown = null;  // the saving state the button shows (plan Section 56)")])

edit("meters.html", [
    ("""#mt-log-info, #mt-log-err {""",
     """#mt-log-rec { min-width: 8em; }  /* one width for Start saving and Stop saving (plan Section 56) */
#mt-log-info, #mt-log-err {"""),
    ("""                    <button type="button" id="mt-tr-csv\"""",
     f"""                    <button type="button" id="mt-log-rec" aria-pressed="false" title="{MT_TITLE}">Start saving</button>
                    <button type="button" id="mt-tr-csv\""""),
])
edit("meters.js", [
    ("""        setText($("mt-log-sum"), "Log for Save CSV: this page's last hour (the gateway keeps none)");
        if (!input.disabled) input.disabled = true;""",
     """        setText($("mt-log-sum"), "Log for Save CSV: this page's last hour (the gateway keeps none)");
        if (!input.disabled) input.disabled = true;
        if (!$("mt-log-rec").disabled) $("mt-log-rec").disabled = true;"""),
    ("""    if (input.disabled) input.disabled = false;""",
     """    if (input.disabled) input.disabled = false;
    // saving to disk is the page's choice, off when the gateway starts (plan Section 56)
    const rec = !!lg.recording, btn = $("mt-log-rec");
    if (btn.disabled) btn.disabled = false;
    if (logRecShown !== rec) {
        logRecShown = rec;
        btn.textContent = rec ? "Stop saving" : "Start saving";
        btn.setAttribute("aria-pressed", rec ? "true" : "false");
    }"""),
    ("""    setText($("mt-log-sum"), `Log for Save CSV: ${+(h / 3600).toPrecision(4)} h`);
    const parts = [`${fnum(lg.kept || 0, 10, 0, false)} values kept`,
                   `${lg.traces || 0} trace${lg.traces === 1 ? "" : "s"} logged now`];
    if (lg.bytes) parts.push(`${fnum(lg.bytes / 1e6, 6, 1, false)} MB on disk`);""",
     """    setText($("mt-log-sum"), `Log for Save CSV: ${+(h / 3600).toPrecision(4)} h, ${rec ? "saving" : "not saving"}`);
    const parts = !rec && !lg.kept ? ["not saving: Save CSV writes the last hour this page holds"] :
        [`${fnum(lg.kept || 0, 10, 0, false)} values kept`, `${lg.traces || 0} trace${lg.traces === 1 ? "" : "s"} logged now`];
    if (lg.bytes && (rec || lg.kept)) parts.push(`${fnum(lg.bytes / 1e6, 6, 1, false)} MB on disk`);"""),
    ("""let logShown = null;""",
     """let logShown = null, logRecShown = null;"""),
    ("""    if (lg && !lg.error) {  // the gateway's log from disk, converted as this page shows the values
        if (!lg.kept) return trendSay("Nothing to save yet.");
        const physical""",
     """    if (lg && !lg.error && lg.kept) {  // the gateway's log from disk, converted as this page shows the values
        const physical"""),
    ("""$("mt-log-clear").addEventListener("click", () => {""",
     """$("mt-log-rec").addEventListener("click", () => {  // Start saving / Stop saving (plan Section 56)
    const lg = lastState && lastState.meters_log;
    if (!lg) return;
    send({type: "meters", log_record: !lg.recording});
});
$("mt-log-clear").addEventListener("click", () => {"""),
])
