r"""genrows_generator_check.py, before it ran: the refusal of a change of kind is checked in the dialog's state line and under the diagram, from the row's message in the state.
Usage: python genrows_generator_check_revise.py <repository root>"""
import pathlib
import sys
p = pathlib.Path(sys.argv[1]) / "notes/framework/scripts_archive/frontend_edits/genrows_generator_check.py"
t = p.read_text(encoding="utf-8")
old = '''deliver(JSON.stringify({type: "generator_rows_reply", action: "convert", ok: false, from: "tone2", slot: "tone2",
                        message: "refused: no free source slot (sources 1 to 8); remove a row first"}));
check("a refusal: the tone dialog stays, its Kind back on Sine, the reason in its message line (1 = yes)",
      elements["tone-dialog"].open && elements["t-kind"].value === "sine" && /no free source slot/.test(
          elements["t-msg"].textContent) && /status-error/.test(elements["t-msg"].className) ? 1 : 0, 1, 0);
check("and under the diagram (1 = yes)", /No free source slot/.test(elements["diag-state"].textContent) ? 1 : 0, 1, 0);
'''
new = '''const why = "refused: no free source slot (sources 1 to 8); remove a row first";
deliver(JSON.stringify({type: "generator_rows_reply", action: "convert", ok: false, from: "tone2", slot: "tone2",
                        message: why}));
check("a refusal: the tone dialog stays, its Kind back on Sine (1 = yes)",
      elements["tone-dialog"].open && elements["t-kind"].value === "sine" ? 1 : 0, 1, 0);
const rsR = rowsState(["tone0", "tone1", "tone2", "fra"]);
rsR.tones = [2000, 3000, 4000].map((f, k) => ({on: false, freq_hz: f, dbfs: -20, channels: 0, applied_dbfs: null,
                                               phase_deg: 0, message: k === 1 ? why : ""}));
deliver(JSON.stringify(rsR));
check("the gateway's reason, the row's message, in the dialog's state line and under the diagram as an error (1 = yes)",
      elements["t-state"].textContent.includes(why) && (elements["diag-state"].children || []).some(k =>
          k.className === "status-error" && k.textContent.includes("Tone 3: " + why)) ? 1 : 0, 1, 0);
'''
assert t.count(old) == 1
t = t.replace(old, new)
p.write_text(t, encoding="utf-8", newline="\n")
print("ok")
