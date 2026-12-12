r"""The Meters page's histogram panel: meters.html (the panel under the trend plot, its layout rules, the script),
meters.js (binary messages to histogram.js, the views with `histogram` while the panel is open, the state, the units
and the channels passed on), histogram.js's channel names as the page's ("Channel 1").

    python histogram_page.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if new in s:
            continue
        assert s.count(old) == 1, (rel, old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("frontend/web/histogram.js", [
("""        for (let c = 0; c < n; c++) s.add(new Option(`Input ${c + 1}`, String(c)));""",
 """        for (let c = 0; c < n; c++) s.add(new Option(`Channel ${c + 1}`, String(c)));"""),
("""        html += `<thead><tr><th></th>${chans.map(c => `<th>Input ${c + 1}</th>`).join("")}</tr></thead><tbody>`;""",
 """        html += `<thead><tr><th></th>${chans.map(c => `<th>Channel ${c + 1}</th>`).join("")}</tr></thead><tbody>`;"""),
("""                      `statistic,${chans.map(c => `input_${c + 1}`).join(",")},unit`];""",
 """                      `statistic,${chans.map(c => `channel_${c + 1}`).join(",")},unit`];"""),
("""            if (physical) head.push(`centre_${ax.unit}_input_${c + 1}`);
            head.push(`count_input_${c + 1}`, `density_input_${c + 1}_per_${physical ? ax.unit : "FS"}`,
                      `cumulative_input_${c + 1}`);""",
 """            if (physical) head.push(`centre_${ax.unit}_channel_${c + 1}`);
            head.push(`count_channel_${c + 1}`, `density_channel_${c + 1}_per_${physical ? ax.unit : "FS"}`,
                      `cumulative_channel_${c + 1}`);"""),
])

edit("frontend/web/meters.js", [
("""function connect() {
    ws = new WebSocket(`ws://${location.host}/ws`);
    (globalThis.scmSockets ||= []).push(ws);  // the header listens for the state on this connection (header.js)
    ws.onopen = () => {""", """// The views this page asks for: the meters and the readout, and the histogram while its panel is open (histogram.js;
// interfaces.md, Section 29).
function sendViews() {
    send({type: "views", scope: false, spectrum: false, spectrogram: false, meters: true, readout: true,
          histogram: !!globalThis.ScmHistogram?.wanted()});
}

function connect() {
    ws = new WebSocket(`ws://${location.host}/ws`);
    (globalThis.scmSockets ||= []).push(ws);  // the header listens for the state on this connection (header.js)
    ws.binaryType = "arraybuffer";  // the histogram's messages (kind 8)
    ws.onopen = () => {"""),
("""        send({type: "views", scope: false, spectrum: false, spectrogram: false, meters: true, readout: true});
        send({type: "meters", interval_s: parseFloat($("mt-interval").value)});""",
 """        sendViews();
        send({type: "meters", interval_s: parseFloat($("mt-interval").value)});"""),
("""        send({type: "meters", harmonics: harmSetting()});  // the setting kept in this browser (Section 26.6)
    };""", """        send({type: "meters", harmonics: harmSetting()});  // the setting kept in this browser (Section 26.6)
        globalThis.ScmHistogram?.connected();  // the histogram's settings, last (histogram.js)
    };"""),
("""    ws.onmessage = ev => {
        if (typeof ev.data !== "string") return;
        const m = JSON.parse(ev.data);""", """    ws.onmessage = ev => {
        if (typeof ev.data !== "string") { globalThis.ScmHistogram?.frame(ev.data); return; }
        const m = JSON.parse(ev.data);"""),
("""    showHarmonics();
    // the calibration in force: units.js offers what it allows and calls unitsChanged when the units shown change
    CalUnits.update(m);
}""", """    showHarmonics();
    globalThis.ScmHistogram?.state(m.histogram);
    // the calibration in force: units.js offers what it allows and calls unitsChanged when the units shown change
    CalUnits.update(m);
}"""),
("""    scheduleTrend();
    showHarmonics();
}

function showMeters(m) {""", """    scheduleTrend();
    showHarmonics();
    globalThis.ScmHistogram?.redraw();
}

function showMeters(m) {"""),
("""    if (tkeep && parseInt(tkeep, 10) < channels) tc.value = tkeep;
    panels.forEach(fillSettings);
}""", """    if (tkeep && parseInt(tkeep, 10) < channels) tc.value = tkeep;
    panels.forEach(fillSettings);
    globalThis.ScmHistogram?.channels(channels);
}"""),
])

edit("frontend/web/meters.html", [
(""".trend-body canvas { flex: 1; min-height: 0; }""", """.trend-body canvas { flex: 1; min-height: 0; }
/* The histogram's panel (interfaces.md, Section 29): its tools as the trend's, the plot beside its statistics table,
   which keeps fixed widths in characters (Section 9.4) and scrolls sideways with many channels; the status cells keep
   their room, so that a message never moves another. */
.hist-body { display: flex; flex-direction: column; gap: 8px; height: 36vh; min-height: 240px; margin-top: 8px; }
.hist-main { flex: 1; min-height: 0; display: flex; gap: 12px; }
.hist-main canvas { flex: 1; min-width: 0; min-height: 0; }
.hist-stats-box { flex: none; max-width: 48%; overflow-x: auto; overflow-y: auto; }
#mt-hist-stats { table-layout: fixed; width: max-content; border-collapse: collapse; }
#mt-hist-stats th { text-align: left; font-weight: normal; white-space: normal; }
#mt-hist-stats thead th { text-align: right; }
#mt-hist-stats td { text-align: right; white-space: nowrap; }
#mt-hist-stats .unit-slot { display: inline-block; text-align: left; }
#mt-hist-info, #mt-hist-msg { display: inline-block; width: 34ch; white-space: nowrap; overflow: hidden;
    text-overflow: ellipsis; vertical-align: middle; }"""),
("""    </section>
</main>
<script src="/static/plot.js"></script>""", """    </section>
    <section class="panel histogram">
        <details id="mt-hist-box">
            <summary id="mt-hist-sum">Histogram of the samples</summary>
            <div class="hist-body">
                <div class="trend-tools">
                    <span class="meter-group"><label for="mt-hist-ch">Show</label>
                        <select id="mt-hist-ch" aria-label="Channels shown" data-persist><option value="all" selected>All channels</option></select></span>
                    <span class="meter-group"><label for="mt-hist-span">Range</label>
                        <select id="mt-hist-span" data-persist></select>
                        <button type="button" id="mt-hist-fit" title="The smallest range that holds the mean and six deviations of every channel shown">Fit</button></span>
                    <span class="meter-group"><label for="mt-hist-bins">Bins</label>
                        <select id="mt-hist-bins" data-persist>
                            <option value="64">64</option>
                            <option value="128">128</option>
                            <option value="256" selected>256</option>
                            <option value="512">512</option>
                            <option value="1024">1024</option>
                            <option value="2048">2048</option>
                            <option value="4096">4096</option>
                        </select></span>
                    <span class="meter-group"><label for="mt-hist-window">Count</label>
                        <select id="mt-hist-window" data-persist>
                            <option value="0" selected>until cleared</option>
                            <option value="1">the last second</option>
                            <option value="10">the last 10 s</option>
                        </select></span>
                    <span class="meter-group"><label for="mt-hist-show">Plot</label>
                        <select id="mt-hist-show" data-persist>
                            <option value="counts" selected>Counts</option>
                            <option value="density">Probability density</option>
                            <option value="cdf">Cumulative distribution</option>
                        </select>
                        <select id="mt-hist-scale" aria-label="Vertical scale" data-persist>
                            <option value="lin" selected>Linear</option>
                            <option value="log">Logarithmic</option>
                        </select></span>
                    <label><input type="checkbox" id="mt-hist-normal" checked data-persist> Normal curve</label>
                    <label><input type="checkbox" id="mt-hist-hold"> Hold</label>
                    <button type="button" id="mt-hist-clear">Clear</button>
                    <button type="button" id="mt-hist-csv">Save CSV</button>
                    <button type="button" class="info" id="mt-hist-help-i" data-info="mt-hist-help" aria-label="Information">&#xE946;</button><span id="mt-hist-help" class="info-pop" popover="manual">Every sample of each input channel (the filtered input when an input filter is on) is sorted into one of the bins over the range, counted while this panel is open: until cleared, or over the last second or ten seconds. The last bin also takes the range's high end; samples below and above the range, and those at or beyond full scale, are counted apart. Probability density: a bin's count over all samples counted and the bin's width, per FS or per volt or pascal under physical units, so that its area over the range is the share of samples inside it. Cumulative distribution: the share of samples up to each bin's upper edge, those below the range included. Mean, deviation, RMS, skewness and excess kurtosis are those of the samples themselves, not of the bins: a sine reads a deviation of its amplitude over the square root of 2 and an excess kurtosis of -1.5, Gaussian noise 0. The normal curve has the channel's mean, deviation and number of samples. Fit picks the smallest range that holds the mean and six deviations of every channel shown; a new range, number of bins or time starts the count again.</span>
                    <span id="mt-hist-info" class="small value" role="status"></span>
                    <span id="mt-hist-msg" class="small status-error" role="status"></span>
                </div>
                <div class="hist-main">
                    <canvas id="mt-hist-plot"></canvas>
                    <div class="hist-stats-box"><table id="mt-hist-stats" class="counters small"></table></div>
                </div>
            </div>
        </details>
    </section>
</main>
<script src="/static/plot.js"></script>"""),
("""<script src="/static/meters.js"></script>""", """<script src="/static/meters.js"></script>
<script src="/static/histogram.js"></script>"""),
])
