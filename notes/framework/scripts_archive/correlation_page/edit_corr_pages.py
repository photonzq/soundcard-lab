r"""The correlation page's edits to the pages' existing files (framework_plan.md, Section 145; interfaces.md, Section
41), as anchored replacements and cuts between markers, so that they apply to HEAD's version of a file that another
session also edits (the commit rebuilds the shared files from HEAD with this script). This part: the main page without
the correlation (Section 145.9): app.js's correlation plot, zoom, readout line and forms, index.html's two forms, the
cross box's lag plot and the help texts about them, style.css's side plot, and the Files page's trace "correlation"
moved to a group of its own. Idempotent: an edit whose new text is there, or a cut whose start is gone, is taken as
made. The files keep their line endings.

Usage: python edit_corr_pages.py <repository root>"""
import sys
from pathlib import Path

E = []  # ("edit", file, old, new) or ("cut", file, start, end): text from start up to (not including) end removed


def edit(path, old, new):
    E.append(("edit", path, old, new))


def cut(path, start, end):
    E.append(("cut", path, start, end))


W = "frontend/web/"

# ---- app.js ------------------------------------------------------------------------------------------------------------
edit(W + "app.js", """// the cross box's correlation and the spectrogram's slices (Section 51), drawn with their own data
const corrPlot = new Plot($("corr-plot"), 10, () => drawMarked.now("corr"));
const sliceRowPlot""", """// the spectrogram's slices (Section 51), drawn with their own data
const sliceRowPlot""")
edit(W + "app.js", "corrPlot.m.l = sliceRowPlot.m.l = sliceBinPlot.m.l = 48;", "sliceRowPlot.m.l = sliceBinPlot.m.l = 48;")
edit(W + "app.js", """// Zooming (interfaces.md, Section 9.8): the correlation and the two slices zoom each on its own, with the buttons in the
// small heading above each. The bin slice's time streams: its view is kept in absolute time (drawSlices).
const corrZoom = zoomButtons("corr-plot", new Zoom(corrPlot, {onChange: () => requestDraw("corr")}));
""", """// Zooming (interfaces.md, Section 9.8): the two slices zoom each on its own, with the buttons in the small heading above
// each. The bin slice's time streams: its view is kept in absolute time (drawSlices).
""")
edit(W + "app.js", "let corrForm = null, rowLog = null, sliceUnit = null;", "let rowLog = null, sliceUnit = null;")
edit(W + "app.js", "        if (cross ? corrShown() || rta : !specShows(ch)) continue;",
     "        if (cross ? rta : !specShows(ch)) continue;")
edit(W + "app.js", """    L.signed = !!(f && f.crossLin) && !corrShown() && !$("rta-on").checked;""",
     """    L.signed = !!(f && f.crossLin) && !$("rta-on").checked;""")
edit(W + "app.js", """        const corrRow = crossRow >= 0 && corrShown() ? crossRow : -1;  // a correlation: the cross box draws it
""", "")
edit(W + "app.js", """        if (crossRow >= 0 && corrRow < 0 && !$("rta-on").checked) legend.push(["Cross", "--cross"]);""",
     """        if (crossRow >= 0 && !$("rta-on").checked) legend.push(["Cross", "--cross"]);""")
edit(W + "app.js", """                if (ch === corrRow || (ch !== crossRow && !specShows(ch))) continue;  // unticked beside Spectrum""",
     """                if (ch !== crossRow && !specShows(ch)) continue;  // unticked beside Spectrum""")
edit(W + "app.js", """const ALL_PLOTS = ["scope", "spectrum", "spectrogram", "corr"];""",
     """const ALL_PLOTS = ["scope", "spectrum", "spectrogram"];""")
edit(W + "app.js", """    if (d.has("spectrum") || d.has("corr")) drawCorrelation();  // the cross box's correlation, from the spectrum
""", "")
edit(W + "app.js", """    const form = $("cross").value, on = form !== "off", corr = CORR_FORMS.includes(form);
    showFields("crosson", on ? "on" : "");
    showFields("crossform", corr ? "corr" : on ? "spec" : "");  // after crosson: the noise line for a spectrum only""",
     """    const form = $("cross").value, on = form !== "off";
    showFields("crosson", on ? "on" : "");
    showFields("crossform", on ? "spec" : "");  // after crosson: the noise line""")
edit(W + "app.js", """    $("cross-sum").title = $("cross-sum").textContent;  // one line, cut with an ellipsis (MAIN-5)
    requestDraw("corr");
}""", """    $("cross-sum").title = $("cross-sum").textContent;  // one line, cut with an ellipsis (MAIN-5)
}""")
edit(W + "app.js", """    if (sp.cross !== "off" && !CORR_FORMS.includes(sp.cross) && nSeg > 0) {""",
     """    if (sp.cross !== "off" && nSeg > 0) {""")
edit(W + "app.js", """    showCorrelation(m);
    showMeasurements(m);""", """    showMeasurements(m);""")
edit(W + "app.js", """            if (ch === crossRow && corrShown()) continue;  // a correlation, not levels
""", "")
edit(W + "app.js", """// ---- correlation, band power and spectrogram slices (framework_plan.md, Section 51) ---------------------------------
//
// The cross box's correlation forms: the engine puts the pair's correlation against lag in the cross row, from lag
// -N/4 to N/4 frames (the row's points, N/2 + 1), which the spectrum leaves out and the box draws; the readout's
// "correlation" gives the peak's lag, refined to a fraction of a frame by the gateway (interfaces.md, Section 9.1).
const CORR_FORMS = ["correlation", "correlation_phat"];
const CROSS_TEXT = {real: "real part", magnitude: "magnitude", correlation: "correlation",
                    correlation_phat: "correlation, phase transform"};
const corrShown = () => CORR_FORMS.includes(state && state.spectrum ? state.spectrum.cross : $("cross").value);

// The smallest of 1, 2 and 5 times a power of ten at or above v.
function niceAbove(v) {
    const p = Math.pow(10, Math.floor(Math.log10(v))), f = v / p;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * p;
}
""", """// ---- band power and spectrogram slices (framework_plan.md, Section 51) ----------------------------------------------
//
// The cross box's forms as its summary line names them; the correlation forms moved to the correlation page
// (framework_plan.md, Section 145.9).
const CROSS_TEXT = {real: "real part", magnitude: "magnitude", real_signed: "real part with its sign"};
""")
cut(W + "app.js", """// The correlation from a record of N frames holds the lags -N/4 to +N/4; the plot, as the gateway's peak search, stops
// at this fraction of them""", """// Band power: the power of the bins whose centres lie in the band""")
edit(W + "app.js", """$("corr-span").addEventListener("change", () => { corrZoom.reset("x"); requestDraw("corr"); });  // its scale control
""", "")

# ---- index.html ---------------------------------------------------------------------------------------------------------
cut(W + "index.html", """<span class="info-head">Correlation (delay) and Correlation, phase transform</span>""",
    """</span></summary>""")  # up to the popover's own end: the last item's end goes with it
cut(W + "index.html", """                        <option value="correlation" title=""",
    """                    </select>""")
edit(W + "index.html", """ so Real part (preferred) leaves a gap where the common signal lies, and the correlation's peak is negative. With the tick, Real part (preferred) draws the common signal and the correlation's peak is positive at the same lag; Magnitude is the same either way. Without the tick, a negative peak, marked inverted in the line under the correlation plot, says that the second input inverts. Changing it starts the average again.""",
     """ so Real part (preferred) leaves a gap where the common signal lies. With the tick, Real part (preferred) draws the common signal; Magnitude is the same either way. Changing it starts the average again.""")
edit(W + "index.html", """                <div data-crossform="corr" hidden>
                    <div class="form">
                        <label for="corr-span">Lag range</label>
                        <select id="corr-span" data-persist>
                            <option value="0" selected>Whole range</option>
                            <option value="0.01">&#xB1;10 ms</option>
                            <option value="0.001">&#xB1;1 ms</option>
                            <option value="0.0001">&#xB1;0.1 ms</option>
                        </select>
                    </div>
                    <div class="plot-head"></div>
                    <canvas id="corr-plot" class="side-plot"></canvas>
                    <p id="corr-info" class="small value msg-line-2"></p>
                </div>
""", "")

# ---- style.css, files.js -----------------------------------------------------------------------------------------------
edit(W + "style.css", """/* The cross box's correlation against lag and the spectrogram's slices (framework_plan.md, Section 51): plots of a
   fixed height, outside the panels' flexible canvas. */
canvas.side-plot { flex: none; height: 150px; }
""", "")
edit(W + "files.js", """        ["correlation", "Correlation", "The correlation of the input pair against lag, while the cross box shows a correlation"],
""", "")
edit(W + "files.js", """        ["meters_log", "Trend log", "The gateway's log of the Meters trend's traces, in full-scale units: a row per value"]]],
];""", """        ["meters_log", "Trend log", "The gateway's log of the Meters trend's traces, in full-scale units: a row per value"]]],
    ["Correlation", [["correlation", "Correlations",
                      "The correlation page's rows against lag while entries run, with each row's automatic peak"]]],
];""")


# ---- settings.js: the active channels in the Settings dialog, the browser's copy written back (Sections 145.10-145.13) ----
edit(W + "settings.js", """            '<select id="in-buffer" aria-label="Input buffer"></select></span>' +""",
     """            '<select id="in-buffer" aria-label="Input buffer"></select></span>' +
            '<span class="small">Active' + info("set-active-about",
                nHead("Active channels") +
                nText("The channels every page offers: the scope's and the spectrum's ticks, the pages' channel " +
                      "lists and the correlation page's entries choose among them.") +
                nItem("A channel in use that is made inactive goes on as set, marked (not active) where it is " +
                      "chosen.") +
                nItem("Each device keeps its own list; a device seen for the first time has every channel " +
                      "active. One input stays active.") +
                nItem("The outputs' list decides only the correlation page's output pairs."), "info-wide") +
            '</span><span id="in-active" class="plot-chs settings-active"></span>' +""")
edit(W + "settings.js", """            '<select id="out-buffer" aria-label="Output buffer"></select></span>' +""",
     """            '<select id="out-buffer" aria-label="Output buffer"></select></span>' +
            '<span class="small">Active</span><span id="out-active" class="plot-chs settings-active"></span>' +""")
edit(W + "settings.js", """        const note = refreshNote && Date.now() - refreshNote.at < 6000 ? refreshNote.text : "";""",
     """        showActive("in", m.input, m.active && m.active.inputs, m.active && m.active.input_device);
        showActive("out", m.output, m.active && m.active.outputs, m.active && m.active.output_device);
        const note = refreshNote && Date.now() - refreshNote.at < 6000 ? refreshNote.text : "";""")
edit(W + "settings.js", """    // No connection: the lists keep what they showed, but nothing can be chosen until the gateway answers again.
    function lost() {
        if (!dlg) return;""", """    // The active channels (framework_plan.md, Section 145.12): a box per channel of the stream open, ticked when the
    // gateway's list for its device holds it; built again when the count, the device or the list changes, never while
    // one of its boxes has the focus. One input stays active.
    const activeBuilt = {in: "", out: ""};
    function showActive(dir, stream, list, device) {
        const box = $(dir + "-active");
        if (!box) return;
        const n = stream && stream.channels > 0 ? stream.channels : 0;
        const act = Array.isArray(list) ? list : [];
        const key = `${n}|${device || ""}|${act.join(",")}`;
        if (key === activeBuilt[dir] || (typeof box.contains === "function" && box.contains(document.activeElement)) ||
            typeof document.createElement !== "function")
            return;
        activeBuilt[dir] = key;
        const items = [];
        for (let c = 1; c <= n; c++) {
            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.id = `${dir}-active-${c}`;
            cb.checked = act.includes(c);
            cb.addEventListener("change", () => {
                const chosen = [];
                for (let k = 1; k <= n; k++) if ($(`${dir}-active-${k}`)?.checked) chosen.push(k);
                if (dir === "in" && chosen.length === 0) {  // one input stays active
                    cb.checked = true;
                    return;
                }
                send({type: "active_channels", direction: dir === "in" ? "input" : "output", device: device || "",
                      channels: chosen});
            });
            const lab = document.createElement("label");
            lab.title = `${dir === "in" ? "Input" : "Output"} ${c} active`;
            const key = document.createElement("span");
            key.className = "trace-key-" + ((c - 1) % 4 + 1);  // the colour of its trace
            key.textContent = String(c);
            lab.append(cb, key);
            items.push(lab, " ");
        }
        if (!n) items.push("none open");
        if (typeof box.replaceChildren === "function") box.replaceChildren(...items);
    }
    // The table of active channels by the rule of the kept forms (framework_plan.md, Section 86.14): the browser keeps
    // the gateway's table and sends the one it kept while the gateway holds none (after it started), once a connection.
    const ACTIVE_KEY = "scm-active-channels";
    let activeSent = false;
    function keepActive(m) {
        if (!m || !("active_channels" in m)) return;
        try {
            if (m.active_channels && typeof m.active_channels === "object") {
                localStorage.setItem(ACTIVE_KEY, JSON.stringify(m.active_channels));
            } else if (m.active_channels === null && !activeSent) {
                const kept = localStorage.getItem(ACTIVE_KEY);
                if (kept) {
                    activeSent = true;
                    send({type: "active_channels", table: JSON.parse(kept)});
                }
            }
        } catch (_) { /* no storage, or a copy that does not parse: nothing kept */ }
    }

    // No connection: the lists keep what they showed, but nothing can be chosen until the gateway answers again.
    function lost() {
        activeSent = false;
        for (const dir of ["in", "out"]) {
            activeBuilt[dir] = "";
            for (const cb of $(dir + "-active")?.querySelectorAll?.("input") || []) cb.disabled = true;
        }
        if (!dlg) return;""")
edit(W + "settings.js", """        state(m) {
            state = m;
            if (!shutDown) showState(m);""", """        state(m) {
            state = m;
            keepActive(m);
            if (!shutDown) showState(m);""")
edit(W + "style.css", """.settings-form .settings-pair select { flex: 1 1 0; min-width: 0; }""",
     """.settings-form .settings-pair select { flex: 1 1 0; min-width: 0; }
.settings-active { white-space: normal; }  /* the active channels' boxes wrap within the column (Section 145.12) */""")

# ---- plot.js, app.js: the scope's and the spectrum's ticks among the active channels (Section 145.11) ------------------
edit(W + "plot.js", """// plot in the tooltips, `noun` the channel ("channel", "output"); `changed` runs after a tick. One channel: no box.""",
     """// plot in the tooltips, `noun` the channel ("channel", "output"); `changed` runs after a tick. One channel: no box.
// build(n, active): with active, the channels from 1 the gateway's list leaves active (framework_plan.md, Section
// 145.11), the boxes and the plot are those channels' only, the default's first DEFAULT_CHANNELS counted among them, and
// an inactive channel's tick stays kept, so that it comes back as it was.""")
edit(W + "plot.js", """    let built = -1;
    let chosen = false;  // a box ticked or unticked, on this page or before the reload (an empty list kept counts)
    // with one channel there is no tickbox, so a channel hidden while there were more is shown again
    const shows = ch => built <= 1 || !hidden.has(ch);
    function build(n) {
        if (n === built) return;""", """    let built = -1, builtKey = "";
    let act = [], limited = false;  // the channels offered, from 0; limited: by an active list
    let chosen = false;  // a box ticked or unticked, on this page or before the reload (an empty list kept counts)
    // with one channel offered there is no tickbox, so a channel hidden while there were more is shown again
    // without an active list as before (every channel until built, every one with a single channel); with one, the
    // active channels only
    const shows = ch => (limited ? act.includes(ch) && (act.length <= 1 || !hidden.has(ch))
                                 : built <= 1 || !hidden.has(ch));
    function build(n, active) {
        const offered = [];
        for (let ch = 0; ch < n; ch++) if (!Array.isArray(active) || active.includes(ch + 1)) offered.push(ch);
        const key = `${n}|${offered.join(",")}`;
        if (key === builtKey) return;
        builtKey = key;
        act = offered;
        limited = Array.isArray(active);""")
edit(W + "plot.js", """        if (!chosen) {  // the default, again for each channel count until a choice is made
            hidden.clear();
            for (let ch = DEFAULT_CHANNELS; ch < n; ch++) hidden.add(ch);
        }
        built = n;
        const items = [];
        for (let ch = 0; n > 1 && ch < n; ch++) {  // one channel: nothing to choose""",
     """        if (!chosen) {  // the default, again for each channel count until a choice is made
            hidden.clear();
            for (let i = DEFAULT_CHANNELS; i < act.length; i++) hidden.add(act[i]);
        }
        built = n;
        const items = [];
        for (const ch of act.length > 1 ? act : []) {  // one channel: nothing to choose""")
edit(W + "app.js", """    scopeChannelBoxes(inputChannels());
    specTicks.build(inputChannels());""", """    // the ticks among the active inputs, the gateway's list for the device open (framework_plan.md, Section 145.11)
    const activeIns = m.active && Array.isArray(m.active.inputs) ? m.active.inputs : undefined;
    scopeChannelBoxes(inputChannels(), activeIns);
    specTicks.build(inputChannels(), activeIns);""")


# ---- the pages' list of links: the correlation page as its eleventh entry (Section 145.8) -------------------------------
for page in ["calibration", "files", "filters", "fra", "generator", "impedance", "index", "lockin", "meters", "sweeps",
             "waterfall", "xy", "zoomspectrum"]:
    edit(W + page + ".html", """        <a href="/calibration" target="scm-calibration">Calibration</a>
    </nav>""", """        <a href="/calibration" target="scm-calibration">Calibration</a>
        <a href="/correlation" target="scm-correlation">Correlation</a>
    </nav>""")

# ---- the checks that count the links and list the pages ----------------------------------------------------------------
C = "frontend/checks/"
edit(C + "header_check.js", """                   ["/calibration", "scm-calibration", "Calibration"]];""",
     """                   ["/calibration", "scm-calibration", "Calibration"],
                   ["/correlation", "scm-correlation", "Correlation"]];""")
edit(C + "header_check.js", """        check(`${page}: the ten links in order, Sweeps after FRA (1 = yes)`,""",
     """        check(`${page}: the eleven links in order, Sweeps after FRA, Correlation last (1 = yes)`,""")
edit(C + "header_check.js", """          10 + Object.keys(POPUPS).length, 0);""", """          11 + Object.keys(POPUPS).length, 0);""")
edit(C + "pages_header_check.py", """         ("/filters", "Filters"), ("/calibration", "Calibration")]""",
     """         ("/filters", "Filters"), ("/calibration", "Calibration"), ("/correlation", "Correlation")]""")
edit(C + "pages_header_check.py", """            prc.check(f"{path}: ten links, '{name}' marked, Stop at the right, indicators present",
                      len(h["links"]) == 10 and""", """            prc.check(f"{path}: eleven links, '{name}' marked, Stop at the right, indicators present",
                      len(h["links"]) == 11 and""")
edit(C + "all_pages_render_check.py",
     """LINKS = ["/", "/generator", "/lockin", "/fra", "/sweeps", "/impedance", "/meters", "/files", "/filters", "/calibration"]""",
     """LINKS = ["/", "/generator", "/lockin", "/fra", "/sweeps", "/impedance", "/meters", "/files", "/filters", "/calibration",
         "/correlation"]""")
edit(C + "all_pages_render_check.py", """            check_text(f"{path}: header links point at the ten pages in order", hd["paths"] == LINKS,""",
     """            check_text(f"{path}: header links point at the eleven pages in order", hd["paths"] == LINKS,""")
edit(C + "all_pages_render_check.py", """     " return {ok: o >= 1 && i >= 1, value: o + ' output rows, ' + i + ' input rows'}; })()"),
]""", """     " return {ok: o >= 1 && i >= 1, value: o + ' output rows, ' + i + ' input rows'}; })()"),
    ("11_correlation", "/correlation", "Correlation", "#co-entries: an entry's box for each active input and pair",
     "(() => { const n = document.querySelectorAll('#co-entries label input').length;"
     " return {ok: n >= 1, value: n + ' entries offered'}; })()"),
]""")
edit(C + "header_row_render_check.py",
     """PAGES = ["/", "/generator", "/lockin", "/fra", "/sweeps", "/impedance", "/meters", "/files", "/filters", "/calibration",
         "/static/xy.html", "/static/waterfall.html"]""",
     """PAGES = ["/", "/generator", "/lockin", "/fra", "/sweeps", "/impedance", "/meters", "/files", "/filters", "/calibration",
         "/correlation", "/static/xy.html", "/static/waterfall.html"]""")
edit(C + "pages_header_check.py", "checks on each page that the ten links are", "checks on each page that the eleven links are")

# ---- frontend/checks/page_logic_check.js: the main page without the correlation (Section 145.9) -------------------------
edit(C + "page_logic_check.js", """// the cross box's correlation and the spectrogram's slices (Section 51)
for (const id of ["corr-plot", "sg-slice-row", "sg-slice-bin"])""", """// the spectrogram's slices (Section 51)
for (const id of ["sg-slice-row", "sg-slice-bin"])""")
edit(C + "page_logic_check.js", """// ---- correlation, band power, clipped frames, spectrogram slices and pulse rows (framework_plan.md, Section 51) -----
console.log("correlation, band power, clipped frames, slices and pulse rows");""",
     """// ---- the cross row, band power, clipped frames, spectrogram slices and pulse rows (framework_plan.md, Section 51) ---
console.log("the cross row, band power, clipped frames, slices and pulse rows");""")
edit(C + "page_logic_check.js", """    const sctx = elements.spectrum.getContext("2d"), cctx = elements["corr-plot"].getContext("2d");""",
     """    const sctx = elements.spectrum.getContext("2d");""")
cut(C + "page_logic_check.js", """    // a correlation form: the spectrum leaves the cross row out, the box draws it, the cursor leaves it out""",
    """    // clipped frames left out: the box sends reject_overload, the line gives the count""")
edit(C + "page_logic_check.js", """    // clipped frames left out: the box sends reject_overload, the line gives the count""",
     """    // the correlation forms moved to the correlation page (framework_plan.md, Section 145.9): the list offers none
    check("the cross list offers no correlation form (count)",
          [...(elements.cross.options || [])].filter(o => /correlation/.test(o.value)).length, 0, 0);

    // clipped frames left out: the box sends reject_overload, the line gives the count""")

# ---- replies_check.js, sweeps_page_check.js: eleven pages with links, the correlation page's connection -------------------
edit(C + "replies_check.js", """check("pages in web/ (ten and the three windows)", pages.length, 13, 0);""",
     """check("pages in web/ (eleven and the three windows)", pages.length, 14, 0);""")
edit(C + "replies_check.js", """               // the zoom spectrum window has a connection of its own (interfaces.md, Section 40.5)
               "zoomspectrum.js": "ScmReplies.hello(m)"};""", """               // the zoom spectrum window has a connection of its own (interfaces.md, Section 40.5)
               "zoomspectrum.js": "ScmReplies.hello(m)",
               "correlation.js": "ScmReplies.hello(m)"};""")
edit(C + "sweeps_page_check.js", """yes("the shared header: ten links with /sweeps after /fra, Stop output, header.js last",
    links.length === 10 &&""", """yes("the shared header: eleven links with /sweeps after /fra, Stop output, header.js last",
    links.length === 11 &&""")

# ---- zoom_render_check.py: the main page's slices without the correlation (Section 145.9) -------------------------------
Z = C + "zoom_render_check.py"
edit(Z, """Main page: the correlation and the two slices of the spectrogram, each with its own heading; the bin slice's time
streams,""", """Main page: the two slices of the spectrogram, each with its own heading (the correlation moved to its own page,
framework_plan.md, Section 145.9); the bin slice's time streams,""")
edit(Z, """# ---- the main page: the correlation and the spectrogram's slices ----------------------------------------------------""",
     """# ---- the main page: the spectrogram's slices --------------------------------------------------------------------------""")
edit(Z, """# A spectrum frame with the cross row holding a correlation against lag (a peak 1 ms late), the cross box open on the
# correlation, and 200 spectrogram rows of 513 bins (a tone wandering about 1 kHz), the slices on at a held point.""",
     """# 200 spectrogram rows of 513 bins (a tone wandering about 1 kHz), the slices on at a held point.""")
cut(Z, """  const n = 4097, half = (n - 1) / 2, rate = 48000;""", """  window.addRows = (count, first) => {""")
edit(Z, """  $("sg-slices").checked = true; sliceFields();
  requestDraw();
  return n;""", """  $("sg-slices").checked = true; sliceFields();
  requestDraw();
  return 200;""")
edit(Z, """    print("Main page: the correlation and the spectrogram's slices")
    await open_page(cdp, base, "/", "typeof corrZoom === 'object' && typeof sgAddRows === 'function'")""",
     """    print("Main page: the spectrogram's slices")
    await open_page(cdp, base, "/", "typeof sgAddRows === 'function'")""")
edit(Z, """    vis = json.loads(await cdp.js("JSON.stringify({corr: corrPlot.visible, row: sliceRowPlot.visible,"
                                  " bin: sliceBinPlot.visible, sg: sgramPlot.visible})"))
    check("the correlation and both slices are shown", all(vis.values()), json.dumps(vis))
    ids = await cdp.js("['corr-plot', 'sg-slice-row', 'sg-slice-bin'].filter(k => { const b = document.getElementById(k + '-zoom');"
                       " return b && b.closest('.plot-head') === document.getElementById(k).previousElementSibling; }).join(',')")
    check("Zoom, Undo and Home in the heading right above each of the three plots", ids == "corr-plot,sg-slice-row,sg-slice-bin",
          ids)""", """    vis = json.loads(await cdp.js("JSON.stringify({row: sliceRowPlot.visible, bin: sliceBinPlot.visible,"
                                  " sg: sgramPlot.visible})"))
    check("both slices are shown", all(vis.values()), json.dumps(vis))
    ids = await cdp.js("['sg-slice-row', 'sg-slice-bin'].filter(k => { const b = document.getElementById(k + '-zoom');"
                       " return b && b.closest('.plot-head') === document.getElementById(k).previousElementSibling; }).join(',')")
    check("Zoom, Undo and Home in the heading right above each of the two plots", ids == "sg-slice-row,sg-slice-bin", ids)""")
cut(Z, """    # the correlation: x and y""", """    # the row slice: frequency (its axis's kind) and level""")

def apply(root):
    root = Path(root)
    cache = {}
    done = already = 0
    for kind, path, a, b in E:
        if path not in cache:
            raw = (root / path).read_bytes().decode("utf-8")
            cache[path] = [raw.replace("\r\n", "\n"), "\r\n" in raw]
        text = cache[path][0]
        if kind == "edit":
            old, new = a, b
            if old in new:  # an insertion keeps its anchor: made already when the new text is there
                state = "made" if text.count(new) == 1 else "make" if text.count(old) == 1 else "bad"
            else:  # a replacement or a removal: to make while the old text is there
                state = "make" if text.count(old) == 1 else "made" if (not new or text.count(new) >= 1) else "bad"
            if state == "made":
                already += 1
            elif state == "make":
                cache[path][0] = text.replace(old, new)
                done += 1
            else:
                raise SystemExit(f"{path}: the anchor is there {text.count(old)} times: {old[:70]!r}")
        else:
            start, end = a, b
            n = text.count(start)
            if n == 0:
                already += 1
                continue
            if n != 1:
                raise SystemExit(f"{path}: the cut's start is there {n} times: {start[:70]!r}")
            i = text.index(start)
            j = text.find(end, i + len(start))
            if j < 0:
                raise SystemExit(f"{path}: the cut's end is not after its start: {end[:70]!r}")
            cache[path][0] = text[:i] + text[j:]
            done += 1
    for path, (text, crlf) in cache.items():
        (root / path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print(f"{done} edits made, {already} found made already, in {len(cache)} files")


if __name__ == "__main__":
    apply(sys.argv[1])
