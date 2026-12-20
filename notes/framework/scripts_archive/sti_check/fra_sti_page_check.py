"""One-off: add the STI panel's and Levels dialog's cases to the clone's frontend/checks/fra_page_check.js
(framework_plan.md, Section 106). Archived as scripts_archive/sti_check/fra_sti_page_check.py."""
import sys
from pathlib import Path

R = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
p = R / "frontend/checks/fra_page_check.js"
s = p.read_text(encoding="utf-8")
anchor = "    // ---- the periodic stimuli: the level as the peak or the rms, the periods averaged, no decay tail -------------------\n"
block = r"""    // ---- the speech transmission index from the impulse response (interfaces.md, Section 13.6) -----------------------
    console.log("the speech transmission index from the impulse response (Section 13.6)");
    {
        const sock = sockets[sockets.length - 1];
        check("before fra_sti arrives for run 22: STI panel hidden (1 = hidden)", $("sti-panel").hidden ? 1 : 0, 1, 0);
        const mods = [0.63, 0.79, 1, 1.26, 1.58, 2, 2.51, 3.16, 3.98, 5.01, 6.31, 7.94, 10, 12.59];
        const labels = ["125", "250", "500", "1k", "2k", "4k", "8k"];
        const inrNote = "INR 15.0 dB under 20 dB: the response's noise lowers the transfer";
        const stiMsg = (run, sti, extra = {}) => ({
            type: "fra_sti", run, sample_rate: 48000, start_ms: 10, end_ms: 1000, low_hz: 20, high_hz: 20000,
            mod_hz: mods, sti_response: 0.7, sti, noise_applied: true, auditory_applied: true, absolute: true,
            speech_source: "curve", noise_source: "measured", levels_note: "", message: "",
            bands: labels.map((label, k) => ({
                label, centre_hz: 125 * 2 ** k, low_hz: 89.1 * 2 ** k, high_hz: 177.8 * 2 ** k, mti: 0.5 + 0.01 * k,
                mti_response: 0.6 + 0.01 * k, speech_db: 54 - k, noise_db: 40 - k, c_noise: 0.96, c_aud: 0.999,
                inr_db: k === 0 ? 15 : 55, note: k === 0 ? inrNote : "", m: Array(14).fill(0.8), m_eff: Array(14).fill(0.7),
            })),
            ...extra,
        });
        deliver(stiMsg(22, 0.612));
        check("fra_sti for run 22: STI panel shown (1 = shown)", $("sti-panel").hidden ? 0 : 1, 1, 0);
        check("  the index on its line (1 = yes)",
              $("sti-value").textContent.startsWith("STI 0.612 · response alone 0.700 · ") ? 1 : 0, 1, 0);
        check("  7 octave rows rendered", $("sti-rows").children.length, 7, 0);
        const r1k = $("sti-rows").children[3];
        checkText("  1 kHz row: label, MTI and response alone",
                  r1k.children[0].textContent + "|" + r1k.children[1].textContent + "|" + r1k.children[2].textContent,
                  "1 kHz|0.530|0.630");
        checkText("  125 Hz row: the INR's note", $("sti-rows").children[0].children[8].textContent, inrNote);
        check("  the transfer plot names the octaves (1 = yes)",
              elements["fra-sti-mtf"].getContext("2d").texts.includes("8k") ? 1 : 0, 1, 0);
        let stiBlob = null;
        sandbox.Blob = class { constructor(parts) { this.text = parts.join(""); } };
        sandbox.URL = {createObjectURL: b => { stiBlob = b; return "blob:sti"; }, revokeObjectURL() {}};
        check("  Save STI shown in the Measurements panel (1 = shown)", $("sti-csv").hidden ? 0 : 1, 1, 0);
        $("sti-csv").click();
        const slines = stiBlob ? csvSplit(stiBlob.text).rest : [];
        check("  STI CSV header: the octave's columns, then the 14 transfers and the 14 with the levels (1 = yes)",
              (slines[1] || "").startsWith("band,centre_hz,low_hz,high_hz,mti,mti_response,speech_db,noise_db,c_noise," +
                                           "c_aud,inr_db,m_0.63_hz,") && (slines[1] || "").split(",").length === 40 ? 1 : 0,
              1, 0);
        check("  STI CSV: the summary line, header and 7 octaves (1 = yes)",
              (slines[0] || "").startsWith("# sti,0.612,sti_response,0.7,") && slines.length >= 9 ? 1 : 0, 1, 0);
        deliver(stiMsg(22, null, {levels_note: "measure the speech, with the test noise playing, first"}));
        checkText("  no levels: the index not given, the response's alone", $("sti-value").textContent,
                  "STI not given · response alone 0.700");
        check("  no levels: the reason on the note line in the warning colour (1 = yes)",
              $("sti-note").textContent.includes("measure the speech") && /status-warning/.test($("sti-note").className)
                  ? 1 : 0, 1, 0);
        const nul7 = [null, null, null, null, null, null, null];
        deliver(Object.assign(stateMsg(), {sti: {
            measure_s: 12,
            speech: {source: "typed", dba: 66, typed_db: [60, 61, 62, 63, 64, 65, 66], measured_dbfs: [-20, -21, -22, -23,
                     -24, -25, -26], measured_at: null, measured_channel: 0},
            noise: {source: "none", typed_db: nul7, measured_dbfs: null, measured_at: null, measured_channel: null, file: "",
                    file_channel: "1", file_dbfs: null},
            status: {measuring: "noise", done_s: 3.25, total_s: 12.25, message: "", input: 0, input_fs_spl: null},
        }}));
        checkText("  the dialog follows the state: speech source", $("sti-speech-src").value, "typed");
        checkText("  speech level", $("sti-dba").value, "66");
        checkText("  measuring time", $("sti-time").value, "12");
        checkText("  speech measured at 1 kHz (dBFS)", $("sti-speech-measured_dbfs-3").textContent, "-23.0");
        checkText("  the progress line", $("sti-progress").textContent, "Measuring noise: 3.3 of 12.3 s");
        check("  while measuring: Measure noise off, Cancel on (2 = both)",
              ($("sti-measure-noise").disabled ? 1 : 0) + ($("sti-cancel").disabled ? 0 : 1), 2, 0);
        const n0 = sock.sent.length;
        $("sti-speech-src").value = "measured";
        $("sti-speech-src").dispatch("change");
        const s1 = sock.sent[n0];
        check("  a new speech source sent (1 = yes)",
              s1 && s1.type === "sti" && s1.action === "settings" && s1.speech.source === "measured" ? 1 : 0, 1, 0);
        $("sti-measure-noise").click();
        const s2 = sock.sent[sock.sent.length - 1];
        check("  Measure noise sends a measurement (1 = yes)",
              s2 && s2.type === "sti" && s2.action === "measure" && s2.what === "noise" ? 1 : 0, 1, 0);
    }

"""
if s.count(anchor) != 1:
    sys.exit("anchor not found once")
s = s.replace(anchor, block + anchor)
p.write_text(s, encoding="utf-8")
print("ok")
