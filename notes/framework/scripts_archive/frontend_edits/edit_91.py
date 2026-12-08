import pathlib
import sys

web = pathlib.Path(sys.argv[1])
h = (web / "index.html").read_text(encoding="utf-8")
j = (web / "app.js").read_text(encoding="utf-8")


def rep(s, old, new):
    assert s.count(old) == 1, (s.count(old), old[:80])
    return s.replace(old, new)


# ---- index.html ---------------------------------------------------------------------------------------------------------
h = rep(h, '''                <button id="scope-run">Run</button><button id="scope-stop">Stop</button><button id="scope-single">Single</button>''',
        '''                <button id="scope-run">Stop</button><button id="scope-single">Single</button>''')
h = rep(h, '''                <span>Outputs</span>
                <span id="src-outs" class="small">no output stream</span>
                <label for="src-bperiod">Burst period (s)</label>
                <input id="src-bperiod" type="number" min="0" step="any" value="0">
                <label for="src-bon">Burst on time (s)</label>
                <input id="src-bon" type="number" min="0" step="any" value="0">
            </div>
            <div class="buttons">
                <button id="src-start">Start</button><button id="src-stop">Stop</button><button id="src-burst">Set burst</button>
            </div>
            <p id="src-state" class="small"></p>''', '''                <span>Outputs</span>
                <span id="src-outs" class="small">no output stream</span>
            </div>
            <div class="buttons"><button id="src-start">Start</button></div>
            <details id="src-bursts">
                <summary id="src-bursts-sum">Bursts: off</summary>
                <div class="form">
                    <label for="src-bperiod">Burst period (s, 0: off)</label>
                    <input id="src-bperiod" type="number" min="0" step="any" value="0">
                    <label for="src-bon">On time (s)</label>
                    <input id="src-bon" type="number" min="0" step="any" value="0">
                </div>
                <div class="buttons"><button id="src-burst">Set the bursts</button></div>
            </details>
            <p id="src-state" class="small"></p>''')
h = rep(h, '''            <h2>Measurements</h2>
            <div class="form">
                <label for="m-flo">Band from (Hz)</label>
                <input id="m-flo" type="number" min="0" step="any" value="20">
                <label for="m-fhi">Band to (Hz)</label>
                <input id="m-fhi" type="number" min="1" step="any" value="20000">
                <label for="m-harm">Harmonics</label>
                <input id="m-harm" type="number" min="1" max="50" step="1" value="9">
            </div>''', '''            <h2>Measurements</h2>
            <details id="m-settings">
                <summary id="m-sum">Band: 20 to 20000 Hz, 9 harmonics</summary>
                <div class="form">
                    <label for="m-flo">Band from (Hz)</label>
                    <input id="m-flo" type="number" min="0" step="any" value="20">
                    <label for="m-fhi">Band to (Hz)</label>
                    <input id="m-fhi" type="number" min="1" step="any" value="20000">
                    <label for="m-harm">Harmonics</label>
                    <input id="m-harm" type="number" min="1" max="50" step="1" value="9">
                </div>
            </details>''')
(web / "index.html").write_text(h, encoding="utf-8")

# ---- app.js ---------------------------------------------------------------------------------------------------------
j = rep(j, '''// Show only the fields that the chosen trigger type or source kind uses (data-trig, data-kind).
function showFields(attr, value) {
    document.querySelectorAll(`[data-${attr}]`).forEach(el => { el.hidden = !el.dataset[attr].split(" ").includes(value); });
}''', '''// Show only the fields that the chosen trigger type or source kind uses (data-trig, data-kind); interfaces.md,
// Section 9.1, item 2.
function showFields(attr, value) {
    document.querySelectorAll(`[data-${attr}]`).forEach(el => { el.hidden = !el.dataset[attr].split(" ").includes(value); });
}

// The trigger's fields: those of its type, and none at all in free-running mode.
function triggerFields() {
    const free = $("tmode").value === "free";
    showFields("trig", free ? "" : $("ttype").value);
    for (const id of ["ttype", "tpos", "tholdoff"]) {
        $(id).hidden = free;
        const lab = document.querySelector(`label[for="${id}"]`);
        if (lab) lab.hidden = free;
    }
}

// Folded boxes keep their open state for the page's session (Section 9.1, item 4).
function rememberBoxes() {
    if (typeof sessionStorage === "undefined") return;
    document.querySelectorAll("details[id]").forEach(d => {
        const k = "open:" + d.id;
        if (sessionStorage.getItem(k) !== null) d.open = sessionStorage.getItem(k) === "1";
        d.addEventListener("toggle", () => sessionStorage.setItem(k, d.open ? "1" : "0"));
    });
}''')
j = rep(j, '''        showFields("trig", m.scope.type);''', '''        triggerFields();''')
j = rep(j, '''    $("src-state").textContent = ss;''', '''    $("src-state").textContent = ss;
    const cur = m.sources[k];
    $("src-start").textContent = cur.on || cur.playing ? "Stop" : "Start";
    $("src-bursts-sum").textContent = cur.burst_period > 0 ?
        `Bursts: ${cur.burst_on} s on every ${cur.burst_period} s` : "Bursts: off";
    $("m-sum").textContent = `Band: ${m.measure.f_lo} to ${m.measure.f_hi} Hz, ${m.measure.harmonics} harmonics`;
    $("scope-run").textContent = m.scope.run_state === "running" ? "Stop" : "Run";''')
j = rep(j, '''$("ttype").addEventListener("change", () => showFields("trig", $("ttype").value));''',
        '''$("ttype").addEventListener("change", triggerFields);
$("tmode").addEventListener("change", triggerFields);''')
j = rep(j, '''$("scope-run").addEventListener("click", () => sendScope("run"));
$("scope-stop").addEventListener("click", () => sendScope("stop"));''',
        '''// One button for Run and Stop (Section 9.1, item 3): it reads what the scope does now.
$("scope-run").addEventListener("click", () => sendScope($("scope-run").textContent === "Stop" ? "stop" : "run"));''')
j = rep(j, '''$("src-start").addEventListener("click", startSource);
$("src-stop").addEventListener("click", () => send({type: "source", slot: parseInt($("src-slot").value, 10), on: false}));''',
        '''// One button for Start and Stop of the source chosen; while it plays, a changed setting is sent at once.
function sourcePlays() {
    const k = parseInt($("src-slot").value, 10);
    return !!(state && state.sources && (state.sources[k].on || state.sources[k].playing));
}
$("src-start").addEventListener("click", () => {
    if (sourcePlays()) send({type: "source", slot: parseInt($("src-slot").value, 10), on: false});
    else startSource();
});
["src-shape", "src-sweep", "src-dist", "src-colour", "src-phases", "src-freq", "src-freq2", "src-tones", "src-level",
 "src-value", "src-duty", "src-phase", "src-length", "src-fade", "src-repeat", "src-period", "src-order", "src-seed",
 "src-ramp"].forEach(id => $(id).addEventListener("change", () => { if (sourcePlays()) startSource(); }));''')
j = rep(j, '''showFields("trig", $("ttype").value);
showFields("kind", $("src-kind").value);''', '''triggerFields();
showFields("kind", $("src-kind").value);
rememberBoxes();''')
(web / "app.js").write_text(j, encoding="utf-8")
print("Section 9.1 applied to the scope, the sources and the measurements")
