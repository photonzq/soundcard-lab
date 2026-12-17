"""Page checks of the J-test reading (interfaces.md, Section 18.1) in frontend/checks/page_logic_check.js, after the
measurement band's checks: the list sends the setting and shows Floor margin and Set for the J-test; the message asks
for the pattern until a source plays it, then names the source and warns of a shared output; the readout's J-test
gives the rows (the summary, "<" and the bound when no line counts, the 16 lines); Set for the J-test sends the
spectrum's settings; Off hides the message and the rows. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
path = root / "frontend" / "checks" / "page_logic_check.js"
raw = path.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
anchor = "// Signal sources: their fields and messages.\n"
if s.count(anchor) != 1 or "J-test" in s:
    sys.exit("anchor not found once, or the J-test checks are there already")
block = r'''// The J-test reading (interfaces.md, Section 18.1): opt-in, the pattern asked for but not enforced.
console.log("J-test reading");
elements["m-jtest"].value = "24";
fire("m-jtest");
const jm = sent.filter(m => m.type === "measure").pop();
check("J-test on: the measure message carries jtest 24 and the margin 10 dB (1 = yes)",
      jm.jtest === 24 && jm.jtest_margin_db === 10 ? 1 : 0, 1, 0);
check("J-test on: Floor margin and Set for the J-test shown (1 = yes)",
      !elements["m-jmargin"].hidden && !elements["m-jset"].hidden ? 1 : 0, 1, 0);
const jtState = (sources, output) => Object.assign(JSON.parse(JSON.stringify(state0)),
    {measure: {f_lo: 20, f_hi: 20000, harmonics: 9, jtest: 24, jtest_margin_db: 10}},
    sources ? {sources} : {}, output ? {output} : {});
deliver(JSON.stringify(jtState()));
const jmsg = elements["m-jtest-msg"];
check(`no J-test source: the message asks for the pattern, as a warning ("${jmsg.textContent}"; 1 = yes)`,
      !jmsg.hidden && jmsg.textContent.startsWith("Load the J-test pattern") && /preset J-test, 24 bit/.test(jmsg.textContent) &&
      /status-warning/.test(jmsg.className) ? 1 : 0, 1, 0);
check(`the settings' summary names the J-test ("${elements["m-sum"].textContent}"; 1 = yes)`,
      elements["m-sum"].textContent.endsWith(", J-test 24 bit") ? 1 : 0, 1, 0);
const jtSources = state0.sources.map((x, k) => k === 0 ? Object.assign({}, x, {kind: "table", table_source: "preset",
    table_name: "jtest24", on: true, playing: true}) : Object.assign({}, x, {on: false, playing: false}));
deliver(JSON.stringify(jtState(jtSources)));
check(`source 1 plays it on a shared output: named, the mixer warned of ("${jmsg.textContent}"; 1 = yes)`,
      jmsg.textContent === "Source 1 plays the 24-bit J-test pattern; the output is shared, so the mixer changes the words." &&
      /status-warning/.test(jmsg.className) ? 1 : 0, 1, 0);
deliver(JSON.stringify(jtState(jtSources, Object.assign(stream("output"), {share_mode: "exclusive", format: "int24"}))));
check(`source 1 plays it on an exclusive 24-bit output: named, no warning ("${jmsg.textContent}"; 1 = yes)`,
      jmsg.textContent === "Source 1 plays the 24-bit J-test pattern." && !/status-warning/.test(jmsg.className) ? 1 : 0,
      1, 0);
const jLines = [1, 3, 35, 37, 39, 41, 43, 45, 47, 49, 51, 53, 55, 57, 59, 61].map(k => ({k, freq_hz: k * 250,
    dbc: k < 35 ? -139.5 : -150.2, expected_dbc: -171.9, floor_dbc: -150.4, above: k < 35, jitter_lo_s: k < 35 ? 0 : null,
    jitter_hi_s: 2.0e-12}));
const jtReadout = jt => JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: 0, segments: 4,
    target: 0, complete: false, hold: false, data_seconds: 0.4, run_state: "running", source: "engine",
    measurements: {waveform: [], spectrum: [{f1_hz: 12000, level_dbfs: -3.01, harmonics: [], thd_pct: 0, thd_db: null,
        thdn_pct: 0.001, thdn_db: -100, sinad_db: 100, snr_db: 110, enob: 16, noise_dbfs: -120, noise_density_db: -163,
        band_hz: [20, 20000], jtest: jt}]}});
deliver(jtReadout({bits: 24, margin_db: 10, tone_hz: 12000, tone_dbfs: -3.01, rate_hz: 48000, lines: jLines,
                   jitter_s: 0, bound_s: 2.0e-12}));
const spec = () => elements["m-spec"].innerHTML;
const lineRows = () => [...spec().matchAll(/<td class="mt-label">J-test line k = (\d+) \(dBc\)<\/td>/g)].map(x => +x[1]);
check(`the J-test rows: the tone, the jitter 0.00 ps, 2 lines above the floor, the 16 lines (lines ${lineRows().join(", ")}; 1 = yes)`,
      /<td class="mt-label">J-test tone \(Hz\)<\/td><td class="num"[^>]*><span class="mt-n">12000.00<\/span>/.test(spec()) &&
      /<td class="mt-label">J-test jitter, at least \(ps\)<\/td><td class="num"[^>]*><span class="mt-n">0.00<\/span>/.test(spec()) &&
      /<td class="mt-label">J-test lines above the floor<\/td><td class="num"[^>]*><span class="mt-n">2<\/span>/.test(spec()) &&
      lineRows().length === 16 && /within the floor/.test(spec()) ? 1 : 0, 1, 0);
deliver(jtReadout({bits: 24, margin_db: 10, tone_hz: 12000, tone_dbfs: -3.01, rate_hz: 48000,
                   lines: jLines.map(l => Object.assign({}, l, {above: false, jitter_lo_s: null})), jitter_s: null,
                   bound_s: 2.5e-12}));
check("no line counts: the jitter row reads < and the bound, 2.5 ps, escaped in the HTML (1 = yes)",
      /<td class="mt-label">J-test jitter, at least \(ps\)<\/td><td class="num"[^>]*><span class="mt-n">&lt; 2.5<\/span>/
          .test(spec()) ? 1 : 0, 1, 0);
fire("m-jset");
const js = sent.filter(m => m.type === "spectrum").pop();
check(`Set for the J-test: 65536 points, the 7-term Blackman-Harris window, a linear average until stopped (${js.nfft}, ${js.window}, ${js.average}:${js.length_by}; 1 = yes)`,
      js.nfft === 65536 && js.window === "blackmanharris7" && js.average === "linear" && js.length_by === "unbounded" ? 1 : 0,
      1, 0);
elements["m-jtest"].value = "0";
fire("m-jtest");
check("J-test off: the measure message carries jtest 0, Floor margin hidden (1 = yes)",
      sent.filter(m => m.type === "measure").pop().jtest === 0 && elements["m-jmargin"].hidden ? 1 : 0, 1, 0);
deliver(JSON.stringify(state0));
deliver(jtReadout(null));
check("J-test off in the state: the message hidden, no J-test rows (1 = yes)",
      jmsg.hidden && !spec().includes("J-test") ? 1 : 0, 1, 0);

'''
s = s.replace(anchor, block + anchor)
if crlf:
    s = s.replace("\n", "\r\n")
path.write_bytes(s.encode("utf-8"))
print("J-test page checks added")
