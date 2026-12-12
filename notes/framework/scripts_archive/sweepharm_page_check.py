r"""frontend/checks/fra_page_check.js: the mock canvas keeps what fillText writes, and the section "the harmonics from a
synchronised sweep" (interfaces.md, Section 13.3): the Distortion plot shown for the impulse of the harmonics' run,
its readout on the harmonics' own frequencies, the message line, the marks of the harmonics' places in the impulse
plot, the Distortion plot's own CSV, a band without harmonics, another run's impulse, and the stepped method without
the sweep's controls. Inserted before the periodic stimuli's section. Each replacement must occur exactly once.
Argument: the repository root.

    python sweepharm_page_check.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "frontend" / "checks" / "fra_page_check.js"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")

REP = [
    ("""function mockContext() {
    return new Proxy({}, {
        get(t, k) {
            if (k in t) return t[k];
            if (k === "measureText") return text => ({width: 7 * String(text).length});
            return () => {};
        },""",
     """function mockContext() {
    const texts = [];  // what fillText wrote (the marks of the sweep's harmonics in the impulse plot)
    return new Proxy({texts}, {
        get(t, k) {
            if (k in t) return t[k];
            if (k === "measureText") return text => ({width: 7 * String(text).length});
            if (k === "fillText") return text => { texts.push(String(text)); };
            return () => {};
        },"""),
    ("""    // ---- the periodic stimuli: the level as the peak or the rms, the periods averaged, no decay tail -------------------""",
     """    // ---- the harmonics from a synchronised sweep (interfaces.md, Section 13.3) -----------------------------------------
    console.log("the harmonics from a synchronised sweep (Section 13.3)");
    {
        // an impulse kept from 0.5 s ahead of the origin, its peak at frame 48
        sandbox.fetch = async () => ({ok: true, arrayBuffer: async () => {
            const a = new Float32Array(28800);
            a[24048] = 0.5;
            return a.buffer;
        }});
        const sweepImpulse = run => ({type: "fra_impulse", run, first_frame: -24000, end_frame: 4800, peak_frame: 48,
                                      sample_rate: 48000, response: 0, reference: -1, output: 0, excitation: 0});
        const harmonicsMsg = (run, harmonics, message) => ({type: "fra_harmonics", run, low_hz: 100, high_hz: 1000,
            sample_rate: 48000, rate_constant_s: 0.43, highest: 5, window_ms: 76.8, pre_ms: 15.4, resolution_hz: 10.9,
            freq_hz: [100, 200, 400, 800], thd_dbc: harmonics.length ? [-40, -45, null, null] : [null, null, null, null],
            harmonics, cut: harmonics.length ? [5] : [], filter_corrected: false, message});
        const four = [
            {k: 2, low_hz: 154, high_hz: 477, offset_ms: -298, dbc: [-41, -46, null, null]},
            {k: 3, low_hz: 154, high_hz: 318, offset_ms: -472, dbc: [-46, -50, null, null]},
            {k: 4, low_hz: 154, high_hz: 239, offset_ms: -596, dbc: [null, null, null, null]},
            {k: 5, low_hz: 154, high_hz: 191, offset_ms: -692, dbc: [null, null, null, null]},
        ];
        const cutMessage = "Harmonic 5 cut: the response kept is too short. Shorten the tail or the sweep.";
        deliver(sweepImpulse(20));
        deliver(harmonicsMsg(20, four, cutMessage));
        await tick();
        await tick();
        deliver(gated(20, lastGate().revision));
        check("the Distortion plot shown for the sweep's harmonics (1 = shown)", $("distortion-panel").hidden ? 0 : 1, 1, 0);
        check("  its Save CSV shown (1 = shown)", $("dist-csv").hidden ? 0 : 1, 1, 0);
        checkText("  the message on its line", $("dist-note").textContent, cutMessage);
        elements["fra-distortion"].dispatch("pointermove", {offsetX: 0});
        const readout = $("distortion-cursor").textContent.replace(/\\s+/g, " ");
        check(`  the readout at 100 Hz on the harmonics' frequencies (1 = THD -40.00, 2nd -41.00, 3rd -46.00; "${readout}")`,
              /^100\\.0 Hz, THD -40\\.00, 2nd -41\\.00, 3rd -46\\.00/.test(readout) ? 1 : 0, 1, 0);
        elements["fra-distortion"].dispatch("pointerleave", {});
        // the whole record shows the places of the 2nd and the 3rd harmonic (-298 and -472 ms); the 4th and the 5th lie
        // ahead of the record kept
        const ctx = elements["fra-impulse"].getContext("2d");
        if (!vm.runInContext("fullImpulse", sandbox)) $("zoom").click();
        ctx.texts.length = 0;
        vm.runInContext("drawImpulse()", sandbox);
        const marks = ctx.texts.filter(t => ["2", "3", "4", "5"].includes(t));
        checkText("the impulse plot marks the harmonics' places in the record (the labels drawn)", marks.join(" "), "2 3");
        // the Distortion plot's own CSV
        let blob = null;
        sandbox.Blob = class { constructor(parts) { this.text = parts.join(""); } };
        sandbox.URL = {createObjectURL: b => { blob = b; return "blob:harmonics"; }, revokeObjectURL() {}};
        $("dist-csv").click();
        const lines = blob ? blob.text.split("\\r\\n") : [];
        checkText("the CSV's header", lines[0] || "", "frequency_hz,thd_dbc,hd2_dbc,hd3_dbc,hd4_dbc,hd5_dbc");
        checkText("  its first row, empty where not read", lines[1] || "", "100,-40,-41,-46,,");
        check("  a row for each frequency and the closing line break (lines)", lines.length, 6, 0);
        // a band without harmonics: the plot says why
        deliver(sweepImpulse(21));
        deliver(harmonicsMsg(21, [], "No harmonics: the band is less than an octave."));
        await tick();
        await tick();
        deliver(gated(21, lastGate().revision));
        check("no harmonics in the band: the Distortion plot still shown (1 = shown)",
              $("distortion-panel").hidden ? 0 : 1, 1, 0);
        checkText("  the message on its line", $("dist-note").textContent, "No harmonics: the band is less than an octave.");
        // another run's impulse without its harmonics yet: none shown
        deliver(sweepImpulse(22));
        await tick();
        await tick();
        check("another run's impulse, its harmonics not here yet: the Distortion plot hidden (1 = hidden)",
              $("distortion-panel").hidden ? 1 : 0, 1, 0);
        // the stepped method keeps its own Distortion plot, without the sweep's controls
        $("method").value = "stepped";
        $("method").dispatch("change");
        check("the stepped method: the sweep's Save CSV and line hidden (1 = hidden)",
              $("dist-csv").hidden && $("dist-note").hidden ? 1 : 0, 1, 0);
        $("method").value = "impulse";
        $("method").dispatch("change");
    }

    // ---- the periodic stimuli: the level as the peak or the rms, the periods averaged, no decay tail -------------------"""),
]
for a, b in REP:
    if s.count(a) != 1:
        raise SystemExit(f"not found once: {a[:70]!r}")
    s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", p)
