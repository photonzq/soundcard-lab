"""Lock-in page: the engine's statistics (X, Y mean and standard deviation) in the strip-chart panel, over the chart's
time span; the span and Clear in the chart's header, Clear also starting the engine's statistics again; the table's
statistics columns and the demodulator's statistics window removed. Argument: the web folder."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("lockin.html", [
    ('''                        <th class="num">X mean ± std</th><th class="num">Y mean ± std</th><th class="num">Ref. (Hz)</th>''',
     '''                        <th class="num">Ref. (Hz)</th>'''),
    ('''                <div class="plot-head"><h2>Strip chart</h2><span id="li-chart-info" class="small value"></span><a class="small" href="/api/trace/lockin_stream.csv" download title="The gateway's recent history of X and Y of the demodulators that are on, with the settings">Save CSV</a></div>
                <canvas id="li-strip"></canvas>''',
     '''                <div class="plot-head"><h2>Strip chart</h2><span id="li-chart-info" class="small value"></span><a class="small" href="/api/trace/lockin_stream.csv" download title="The gateway's recent history of X and Y of the demodulators that are on, with the settings">Save CSV</a>
                    <span class="small"><label for="li-span" title="The strip chart's time span, and the window of the engine's statistics below it">Time span (s)</label>
                        <input id="li-span" type="number" min="1" step="any" value="30" style="width: 6em"></span>
                    <button id="li-clear" title="Empties the history of the strip chart and the X-Y plot and starts the engine's statistics again; the gateway's history for Save CSV is kept">Clear</button></div>
                <canvas id="li-strip"></canvas>
                <div style="flex: none; overflow-x: auto">
                    <table class="counters">
                        <thead><tr><th>#</th><th class="num">X mean</th><th class="num">X std</th><th class="num">Y mean</th>
                            <th class="num">Y std</th><th id="li-stats-head" class="small"></th></tr></thead>
                        <tbody id="li-stats"></tbody>
                    </table>
                </div>'''),
    ('''                <label for="li-window">Statistics window (s)</label>
                <input id="li-window" type="number" min="0" step="any" value="1">
''', ''),
    ('''                <label for="li-span">Time span (s)</label>
                <input id="li-span" type="number" min="1" step="any" value="30">
''', ''),
    ('''                <span class="buttons"><button id="li-hold">Hold</button><button id="li-clear"
                    title="Empties the history of the strip chart and the X-Y plot; the gateway's history for Save CSV is kept">Clear</button></span>''',
     '''                <span class="buttons"><button id="li-hold">Hold</button></span>'''),
])

patch("lockin.js", [
    ('''            periods: Math.max(1, Math.round(num("li-periods", 1))), ratio_to: parseInt($("li-ratio").value, 10),
            window: num("li-window", 1)};''',
     '''            periods: Math.max(1, Math.round(num("li-periods", 1))), ratio_to: parseInt($("li-ratio").value, 10)};'''),
    ('''    $("li-window").value = d.window;
''', ''),
    ('''                       [fixedText(deg(d.phase), 2), "num"], [sciText(d.x), "num"], [sciText(d.y), "num"],
                       [`${sciText(d.mean_x)} +/- ${sciText(d.std_x, 1)}`, "num"],
                       [`${sciText(d.mean_y)} +/- ${sciText(d.std_y, 1)}`, "num"], [fixedText(d.ref_hz, 4), "num"],''',
     '''                       [fixedText(deg(d.phase), 2), "num"], [sciText(d.x), "num"], [sciText(d.y), "num"],
                       [fixedText(d.ref_hz, 4), "num"],'''),
    ('''        td.colSpan = 13; td.className = "small";''', '''        td.colSpan = 11; td.className = "small";'''),
    ('''    // (1) the gateway's settings against the engine: demodulators the engine runs that the gateway does not know, and''',
     '''    showStats(m);
    // (1) the gateway's settings against the engine: demodulators the engine runs that the gateway does not know, and'''),
    ('''function showState(m) {''',
     '''// The engine's statistics of each demodulator that is on: mean and standard deviation of X and Y over its statistics
// window, which follows the strip chart's time span (the gateway's stats_window); Clear starts them again.
function showStats(m) {
    const tb = $("li-stats");
    tb.textContent = "";
    for (let j = 0; j < LI_DEMODS; j++) {
        const d = m.demods[j];
        if (!d.enabled) continue;
        const tr = document.createElement("tr");
        for (const [text, cls] of [[`${j + 1}`, ""], [sciText(d.mean_x), "num"], [sciText(d.std_x), "num"],
                                   [sciText(d.mean_y), "num"], [sciText(d.std_y), "num"], ["", ""]]) {
            const td = document.createElement("td");
            td.textContent = text;
            if (cls) td.className = cls;
            tr.appendChild(td);
        }
        tb.appendChild(tr);
    }
    const w = cfg && cfg.stats_window ? cfg.stats_window : num("li-span", 30);
    $("li-stats-head").textContent = `engine statistics over ${g(w, 4)} s, or since Clear or Set if that is shorter; ` +
        (isRatio(firstOn()) ? "ratio" : "FS rms");
}
const firstOn = () => { const on = enabled(); return on.length ? on[0] : 0; };

// The time span is also the engine's statistics window: a change goes to the gateway, and the gateway's value (set
// from any page) is shown here unless the field is being edited.
function sendStatsWindow() {
    send({type: "lockin", action: "stats", window: Math.max(1, num("li-span", 30))});
}

function showState(m) {'''),
    ('''    if (!$("li-rate").dataset.touched) $("li-rate").value = cfg.rate;''',
     '''    if (!$("li-rate").dataset.touched) $("li-rate").value = cfg.rate;
    if (cfg.stats_window && document.activeElement !== $("li-span") && num("li-span", 30) !== cfg.stats_window) {
        $("li-span").value = cfg.stats_window;
        requestDraw();
    }'''),
    ('''$("li-clear").addEventListener("click", () => {
    histClear();
    stripAuto = polarAuto = null;  // the axes start afresh with the new history
    requestDraw();
});
["li-quantity", "li-span", "li-persist", "li-fade"].forEach(id => $(id).addEventListener("change", requestDraw));''',
     '''$("li-clear").addEventListener("click", () => {
    histClear();
    stripAuto = polarAuto = null;  // the axes start afresh with the new history
    send({type: "lockin", action: "stats", reset: true});  // and the engine's statistics
    requestDraw();
});
["li-quantity", "li-span", "li-persist", "li-fade"].forEach(id => $(id).addEventListener("change", requestDraw));
$("li-span").addEventListener("change", sendStatsWindow);'''),
])
