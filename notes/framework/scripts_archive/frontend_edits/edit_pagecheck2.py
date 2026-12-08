import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)


rep('''    scope: {span: 0.01, mode: "auto", level: 0, channel: 0, slope: "rising", position: 0.1, holdoff: 0, pixels: 1200,
            run_state: "running"},
    spectrum: {nfft: 8192, window: "flattop", average: "linear", length_by: "unbounded", count: 100, seconds: 1,
               cross: "off", pair: [0, 1], bin_hz: 5.859375, target: 0, hold: false, complete: false},''',
    '''    scope: {span: 0.01, mode: "auto", level: 0, channel: 0, slope: "rising", position: 0.1, holdoff: 0, pixels: 1200,
            type: "edge", hysteresis: 0, low: -0.5, high: 0.5, window_when: "exit", pulse_negative: false,
            pulse_condition: "shorter", width_min: 0.001, width_max: 0.002, gen_tone: 0, gen_phase_deg: 0, delta: 0,
            run_state: "running"},
    spectrum: {nfft: 8192, window: "flattop", overlap: 0.5, average: "linear", length_by: "unbounded", count: 100,
               seconds: 1, cross: "off", pair: [0, 1], bin_hz: 5.859375, target: 0, hold: false, complete: false},
    measure: {f_lo: 20, f_hi: 20000, harmonics: 9}, engine_live: true,
    sources: Array.from({length: 8}, (_, k) => ({kind: "wave", sub: 0, freq: 1000, freq2: 10000, level_db: -20,
        value: 0, duty: 0.5, phase_deg: 0, seed: 1, period: 65536, order: 16, length: 1, fade_ms: 10, repeat: 0,
        ramp_ms: 10, tones: [[1000, -20]], channels: 0, on: k === 2, burst_period: 0, burst_on: 0,
        applied_db: k === 2 ? -20 : null, info: null, message: "", playing: k === 2})),''')
rep('''console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");''',
    '''// The engine's trigger types: their fields, and what the scope message carries.
elements.ttype.value = "window";
fire("ttype");
check("window trigger: its low and high fields shown, the level hidden (1 = yes)",
      !elements.twlow.hidden && !elements.twhigh.hidden && elements.tlevel.hidden ? 1 : 0, 1, 0);
let sm = sent.filter(m => m.type === "scope").pop();
check("window trigger: message carries the type and the window (1 = yes)",
      sm.trigger === "window" && sm.low === -0.5 && sm.high === 0.5 && sm.window_when === "exit" ? 1 : 0, 1, 0);
elements.ttype.value = "pulse";
elements.tpmin.value = "1.5";
fire("ttype");
sm = sent.filter(m => m.type === "scope").pop();
check("pulse trigger: minimum width sent in seconds (1.5 ms)", sm.width_min, 0.0015, 1e-12);
elements.ttype.value = "generator";
elements.tdelta.value = "123";
fire("tdelta");
sm = sent.filter(m => m.type === "scope").pop();
check("generator trigger: offset sent (frames)", sm.delta, 123, 0);
check("generator trigger: the channel field hidden (1 = yes)", elements.tchan.hidden ? 1 : 0, 1, 0);

// Spectrum overlap and the measurement settings.
elements.overlap.value = "0.75";
fire("overlap");
check("spectrum message carries the overlap", sent.filter(m => m.type === "spectrum").pop().overlap, 0.75, 0);
elements["m-fhi"].value = "10000";
fire("m-fhi");
const mm = sent.filter(m => m.type === "measure").pop();
check("measurement band sent (upper edge, Hz)", mm.f_hi, 10000, 0);

// Measurements of a readout appear in the two tables.
deliver(JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: 0, segments: 4, target: 0,
    complete: false, hold: false, data_seconds: 0.4, run_state: "running", source: "engine",
    measurements: {waveform: [{mean: 0.001, rms: 0.0707, ac_rms: 0.0707, max: 0.1, min: -0.1, pp: 0.2, crest: 1.414,
                               rms_dbfs: -20.0, freq_hz: 1000.02}],
                   spectrum: [{f1_hz: 1000.0, level_dbfs: -20.0, harmonics: [{n: 2, freq_hz: 2000, dbc: -61.3}],
                               thd_pct: 0.086, thd_db: -61.3, thdn_pct: 0.1, thdn_db: -60, sinad_db: 60, snr_db: 75,
                               enob: 9.4, noise_dbfs: -95, noise_density_db: -138, band_hz: [20, 10000]}]}}));
check("waveform table shows the frequency (1 = yes)", elements["m-wave"].innerHTML.includes("1000.02") ? 1 : 0, 1, 0);
check("spectrum table shows the THD and H2 (1 = yes)",
      elements["m-spec"].innerHTML.includes("0.0860") && elements["m-spec"].innerHTML.includes("−61.3") ? 1 : 0, 1, 0);
check("measurement source named (1 = engine)", elements["m-source"].textContent.includes("engine") ? 1 : 0, 1, 0);

// Signal sources: their fields and messages.
elements["src-kind"].value = "sweep";
fire("src-kind");
check("sweep: its length and fade fields shown, the duty hidden (1 = yes)",
      !elements["src-length"].hidden && !elements["src-fade"].hidden && elements["src-duty"].hidden ? 1 : 0, 1, 0);
elements["src-freq"].value = "200";
elements["src-freq2"].value = "5000";
fire("src-start");
let srcm = sent.filter(m => m.type === "source").pop();
check("start: source message with kind, frequencies and on (1 = yes)",
      srcm && srcm.kind === "sweep" && srcm.freq === 200 && srcm.freq2 === 5000 && srcm.on === true ? 1 : 0, 1, 0);
elements["src-kind"].value = "multitone";
elements["src-tones"].value = "700, 2100 3500";
fire("src-start");
srcm = sent.filter(m => m.type === "source").pop();
check("multitone: three tones parsed from the field", srcm.tones.length, 3, 0);
fire("src-stop");
srcm = sent.filter(m => m.type === "source").pop();
check("stop: source off message (1 = yes)", srcm.on === false ? 1 : 0, 1, 0);
check("state: the playing source listed (1 = yes)", elements["src-state"].textContent.includes("Source 3") ? 1 : 0, 1, 0);

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");''')
p.write_text(s, encoding="utf-8")
print("page check extended")
