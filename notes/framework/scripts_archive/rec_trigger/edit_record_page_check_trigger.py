"""record_page_check.js: the Record panel's recording on a trigger (recording.md, Section 7; interfaces.md, Section
15.6): the trigger's fields following the gateway's (the scope's until set), the summary and one event's least size,
the trigger sent only with a change of a trigger field, the fields of each type, the time after the trigger refused at
0, Arm once and Arm repeatedly, and an armed recorder's lines (waiting, an event with its bar, Disarm, disarmed).
Argument: the repository root."""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "frontend/checks/record_page_check.js"
s = p.read_text(encoding="utf-8")
anchor = """console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");"""
assert s.count(anchor) == 1
block = r"""// ---- recording on a trigger (recording.md, Section 7; interfaces.md, Section 15.6) ----
console.log("recording on a trigger");
const scopeTrig = {type: "edge", channel: 1, slope: "falling", level: 0.25, hysteresis: 0.01, low: -0.5, high: 0.5,
                   window_when: "exit", pulse_condition: "shorter", pulse_negative: false, width_min: 0.001,
                   width_max: 0.002, gen_tone: 0, gen_phase_deg: 0};
const trigSettings = (over, own) => Object.assign({}, settingsIn, {seconds: null, pre: 2, post: 10, limit_gb: null,
    trigger: Object.assign({}, scopeTrig, over || {}), trigger_own: !!own});
const trigEst = {bytes_per_s: 387200, event_bytes: 387200 * 12, streams: {}, free_bytes: 1e11, free_seconds: 3e5,
                 seconds: null, bytes: null, limit_seconds: null};
for (let k = 0; k < 4; k++) deliver(stateMsg({settings: trigSettings(), estimate: trigEst}));
check("the trigger's fields follow the gateway's, the scope's until set (1 = level 0.25, Ch2, falling, 1 ms)",
      String($("rec-tlevel").value) === "0.25" && String($("rec-tchan").value) === "1" &&
      $("rec-tslope").value === "falling" && String($("rec-tpmin").value) === "1" ? 1 : 0, 1, 0);
check(`the trigger's summary ("${$("rec-trig-sum").textContent}") (1 = the scope's, the two times)`,
      $("rec-trig-sum").textContent === "Trigger: falling edge on Ch2 at 0.25 FS (the scope's); 2 s before, 10 s after the last"
          ? 1 : 0, 1, 0);
check(`one event's least size ("${plain($("rec-trig-est"))}") (1 = 'Each event: at least 4.6 MB')`,
      plain($("rec-trig-est")) === "Each event: at least 4.6 MB" ? 1 : 0, 1, 0);
check("the edge's fields shown, the window's hidden (1 = yes)",
      !$("rec-tslope").hidden && !labelOf("rec-tslope").hidden && $("rec-twlow").hidden && labelOf("rec-twlow").hidden
          ? 1 : 0, 1, 0);
$("rec-pre").value = "3";
$("rec-pre").fire("change");
check("a change of another field sends no trigger (1 = pre 3, no trigger)",
      last().pre === 3 && last().trigger === undefined ? 1 : 0, 1, 0);
$("rec-tlevel").value = "0.3";
$("rec-tlevel").fire("change");
const tm = last().trigger || {};
check("a change of a trigger field sends the whole trigger (1 = level 0.3, Ch2, falling, 0.001 s, tone 0)",
      tm.level === 0.3 && tm.channel === 1 && tm.slope === "falling" && tm.width_min === 0.001 && tm.gen_tone === 0 &&
      tm.pulse_negative === false ? 1 : 0, 1, 0);
$("rec-ttype").value = "window";
$("rec-ttype").fire("change");
check("window: its fields shown, the edge's slope and level hidden, the hysteresis kept (1 = yes)",
      !$("rec-twlow").hidden && !$("rec-twwhen").hidden && $("rec-tslope").hidden && $("rec-tlevel").hidden &&
      !$("rec-thyst").hidden ? 1 : 0, 1, 0);
check("window: the trigger sent with type window (1 = yes)", last().trigger && last().trigger.type === "window" ? 1 : 0,
      1, 0);
$("rec-ttype").value = "generator";
$("rec-ttype").fire("change");
check("generator: the tone and phase shown, the channel hidden (1 = yes)",
      !$("rec-tgtone").hidden && !$("rec-tgphase").hidden && $("rec-tchan").hidden ? 1 : 0, 1, 0);
$("rec-ttype").value = "edge";
$("rec-ttype").fire("change");
$("rec-post").value = "0";
refusedWith("a time after the trigger of 0", "Time after the last trigger (s): a number from 0.001 to 86400");
$("rec-post").value = "10";
$("rec-name").value = "take";
$("rec-arm-once").fire("click");
check("Arm once sends arm, once, the name as the prefix and the times (1 = yes)",
      last().action === "arm" && last().mode === "once" && last().name === "take" && last().post === 10 &&
      last().pre === 3 ? 1 : 0, 1, 0);
$("rec-arm-repeat").fire("click");
check("Arm repeatedly sends arm, repeat (1 = yes)", last().action === "arm" && last().mode === "repeat" ? 1 : 0, 1, 0);
const armedRow = (t, streams) => ({pid: 77, name: "take", alive: true, streams: streams || [],
    trigger: Object.assign({mode: "repeat", state: "armed", armed: true, trigger_on: true, events: 0, event: null,
                            bursts: null, event_seconds: null, progress: null, post_seconds: 10, finished: [],
                            ended: null}, t)});
const runHtml = () => $("rec-running").innerHTML, armText = () => plain($("rec-running"));
const smallLines = () => (runHtml().match(/<div class="small/g) || []).length;
deliver(stateMsg({running: [armedRow({})], settings: trigSettings({}, true), estimate: trigEst}));
check(`armed, waiting ("${armText()}") (1 = Disarm and Stop, the state, an empty bar)`,
      /data-act="disarm" data-pid="77"/.test(runHtml()) && /data-act="stop" data-pid="77"/.test(runHtml()) &&
      armText().includes("Armed repeatedly, waiting for a trigger; 0 events so far") &&
      /<progress max="1" value="0"><\/progress>/.test(runHtml()) ? 1 : 0, 1, 0);
const waitingLines = smallLines();
deliver(stateMsg({running: [armedRow({state: "recording", event: 3, bursts: 2, event_seconds: 4.2, progress: 0.3,
                                      events: 2}, [{file: "take-20261217-101010-3_input", frames_missed: 0}])],
                  settings: trigSettings({}, true), estimate: trigEst}));
check(`an event ("${armText()}") (1 = its number, length, bursts, the bar at 0.3, 3.0 of 10.0 s)`,
      armText().includes("Event 3: 4.2 s, 2 bursts") && /<progress max="1" value="0.3"><\/progress>/.test(runHtml()) &&
      armText().includes("3.0 of 10.0 s") ? 1 : 0, 1, 0);
check(`the armed lines keep their number during an event (${smallLines()} vs ${waitingLines}) (1 = the same)`,
      smallLines() === waitingLines ? 1 : 0, 1, 0);
$("rec-running").fire("click", {target: {dataset: {act: "disarm", pid: "77"}}});
check("Disarm sends disarm with the process (1 = yes)", last().action === "disarm" && last().pid === 77 ? 1 : 0, 1, 0);
deliver(stateMsg({running: [armedRow({state: "recording, disarmed", armed: false, event: 3, bursts: 2,
                                      event_seconds: 6.0, progress: 0.9, events: 2})],
                  settings: trigSettings({}, true), estimate: trigEst}));
check(`disarmed during an event ("${armText()}") (1 = no Disarm, Stop kept, said)`,
      !/data-act="disarm"/.test(runHtml()) && /data-act="stop" data-pid="77"/.test(runHtml()) &&
      armText().includes(", disarmed") ? 1 : 0, 1, 0);
deliver(stateMsg({running: [armedRow({trigger_on: false})], settings: trigSettings({}, true), estimate: trigEst}));
check(`armed with no trigger in the engine ("${armText()}") (1 = said, in the caution colour)`,
      /status-warning">Armed repeatedly, but no trigger is set in the engine/.test(runHtml()) ? 1 : 0, 1, 0);
deliver(stateMsg({running: [], settings: trigSettings({}, true), estimate: trigEst}));
check(`the panel's own trigger: the summary drops "the scope's" ("${$("rec-trig-sum").textContent}") (1 = yes)`,
      !$("rec-trig-sum").textContent.includes("the scope's") ? 1 : 0, 1, 0);

"""
s = s.replace(anchor, block + anchor)
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
