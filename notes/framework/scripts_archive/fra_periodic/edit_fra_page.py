import sys
def patch(p, pairs):
    s = open(p, encoding='utf-8', newline='').read()
    crlf = "\r\n" in s
    for old, new in pairs:
        if crlf: old, new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
        n = s.count(old)
        if n != 1: raise SystemExit(f"{p}: expected 1 of {old[:70]!r}, found {n}")
        s = s.replace(old, new)
    open(p, 'w', encoding='utf-8', newline='').write(s)
    print("patched", p)

patch("fra.html", [
("""                        <label for="fra-level" data-fra-generated>Stimulus peak (dBFS)</label>""",
"""                        <label for="fra-level-kind" data-fra-impulse data-fra-generated hidden>Level set as<button type="button" class="info" id="fra-level-kind-help-i" data-info="fra-level-kind-help" aria-label="Information">&#xE946;</button><span id="fra-level-kind-help" class="info-pop" popover="manual">Peak: the largest sample the stimulus plays. RMS: its rms level in dB relative to the rms of a full-scale sine (AES17), so a sine's rms level and its peak level are the same number. A noise stimulus's peak lies above its rms by its crest factor (about 11.5 to 12 dB for the periodic noises), an MLS's peak 3.01 dB below. The run refuses an rms whose peak would pass the level limit, and the result line gives both levels as played.</span></label>
                        <select id="fra-level-kind" data-fra-impulse data-fra-generated hidden disabled>
                            <option value="peak">Peak</option>
                            <option value="rms">RMS</option>
                        </select>
                        <label for="fra-level" data-fra-generated>Stimulus peak (dBFS)</label>"""),
("""                        <label for="fra-repeats" data-fra-impulse data-fra-periodic hidden>Periods played</label>
                        <input id="fra-repeats" type="number" min="1" max="8" value="4" data-fra-impulse data-fra-periodic required disabled hidden>""",
"""                        <label for="fra-repeats" data-fra-impulse data-fra-periodic hidden>Periods averaged<button type="button" class="info" id="fra-repeats-help-i" data-info="fra-repeats-help" aria-label="Information">&#xE946;</button><span id="fra-repeats-help" class="info-pop" popover="manual">The stimulus plays one more period first, which lets the device settle and is not used. The periods that follow are averaged sample by sample, which lowers noise not locked to the stimulus by 3 dB for every doubling, and the impulse response is one period long, computed on the period's own frequency bins. A response longer than the period, less the path's delay, folds onto its start: raise the order for a longer response.</span></label>
                        <input id="fra-repeats" type="number" min="1" max="64" value="4" data-fra-impulse data-fra-periodic required disabled hidden>"""),
("""                        <label for="fra-tail" data-fra-impulse hidden>Decay tail (s)</label>
                        <input id="fra-tail" type="number" min="0.05" max="5" step="any" value="1" data-fra-impulse required disabled hidden>""",
"""                        <label for="fra-tail" data-fra-impulse data-fra-aperiodic hidden>Decay tail (s)</label>
                        <input id="fra-tail" type="number" min="0.05" max="5" step="any" value="1" data-fra-impulse data-fra-aperiodic required disabled hidden>"""),
])

patch("fra.js", [
("""// rounded outwards to the 0.01 dB shown, and what is sent is held inside the dBFS limits. The stimulus of the impulse
// method stays in dBFS for the noise and MLS stimuli, whose peak is not that of a sine. The external trigger's
// level stays in FS: it is a threshold on the trigger input's samples.""",
"""// rounded outwards to the 0.01 dB shown, and what is sent is held inside the dBFS limits. The stimulus of the impulse
// method stays in dBFS for the noise and MLS stimuli set by their peak, which is not that of a sine; set by their rms
// (re a full-scale sine's, AES17) they convert as a sine does, since a sine's rms level is its peak level. The
// external trigger's level stays in FS: it is a threshold on the trigger input's samples."""),
("""    const sine = !impulseMode() || ["0", "1"].includes(el("excitation").value);
    const converted = levelAxisOffsets(CalUnits.system(), output, null, CalUnits.offset).output;
    for (const f of levelFields) {
        const o = f.name !== "level" || sine ? converted : {db: 0, unit: "dBFS"};
        if (o.db === f.offset && o.unit === f.unit) continue;""",
"""    const sine = !impulseMode() || ["0", "1"].includes(el("excitation").value);
    const rms = levelAsRms();
    const converted = levelAxisOffsets(CalUnits.system(), output, null, CalUnits.offset).output;
    for (const f of levelFields) {
        const o = f.name !== "level" || sine || rms ? converted : {db: 0, unit: "dBFS"};
        const fsText = rms ? "Stimulus RMS" : f.fsText;
        if (o.db === f.offset && o.unit === f.unit && f.label.textContent.startsWith(fsText + " (") === (o.unit === "dBFS"))
            continue;"""),
("""        f.label.textContent = (fs ? f.fsText : f.text) + " (" + o.unit + ")";  // the Units bubble says what it is""",
"""        f.label.textContent = (fs ? fsText : f.text) + " (" + o.unit + ")";  // the Units bubble says what it is"""),
("""const externalMode = () => impulseMode() && el("excitation").value === "6";""",
"""const externalMode = () => impulseMode() && el("excitation").value === "6";
// The impulse method's stimulus level set as its rms (interfaces.md, Section 13): for a sine the same number as its peak
const levelAsRms = () => impulseMode() && !externalMode() && el("level-kind").value === "rms";
const periodicMode = () => impulseMode() && !externalMode() && Number(el("excitation").value) >= 2;"""),
("""            (item.hasAttribute("data-fra-periodic") && !periodic) ||""",
"""            (item.hasAttribute("data-fra-periodic") && !periodic) ||
            (item.hasAttribute("data-fra-aperiodic") && periodic) ||"""),
("""        const sine = !swept || data.excitation === 0 || data.excitation === 1;  // a level of a sine converts (Eq. 76)
        const levelStr = Number.isFinite(data.level_dbfs) ? data.level_dbfs.toFixed(2) : data.level_dbfs;
        el("result-info").textContent = "Run " + data.run + " · " + (external && data.reference < 0 ?
            "Input " + (data.response + 1) : input) + (external ? " · " : " · Output " + (data.output + 1) +
            " at " + levelStr + " dBFS" + (sine ? outputLevelText(data.level_dbfs, data.output) : "") + " · ") +
            duration + gainNote(gainScale(data));""",
"""        const sine = !swept || data.excitation === 0 || data.excitation === 1;  // a level of a sine converts (Eq. 76)
        const levelStr = Number.isFinite(data.level_dbfs) ? data.level_dbfs.toFixed(2) : data.level_dbfs;
        // a periodic stimulus: its rms (re a full-scale sine's, which converts as a sine's level does) and its peak,
        // as played, and the periods averaged
        const periodic = swept && data.excitation >= 2 && data.excitation <= 5;
        const level = periodic && Number.isFinite(data.rms_dbfs)
            ? data.rms_dbfs.toFixed(2) + " dBFS rms" + outputLevelText(data.rms_dbfs, data.output) + ", peak " +
              levelStr + " dBFS"
            : levelStr + " dBFS" + (sine ? outputLevelText(data.level_dbfs, data.output) : "");
        const averaged = periodic && data.periods > 0 ? " · " + data.periods + (data.periods === 1 ? " period" :
            " periods") + " averaged" : "";
        el("result-info").textContent = "Run " + data.run + " · " + (external && data.reference < 0 ?
            "Input " + (data.response + 1) : input) + (external ? " · " : " · Output " + (data.output + 1) +
            " at " + level + " · ") + duration + averaged + gainNote(gainScale(data));"""),
("""    if (next.phase === "measuring" && !impulseMode())
        message.innerHTML = "Measured " + fnum(next.done, 4, 0, false) + " of " + fnum(next.total, 4, 0, false) + " steps.";""",
"""    if (next.phase === "measuring" && !impulseMode())
        message.innerHTML = "Measured " + fnum(next.done, 4, 0, false) + " of " + fnum(next.total, 4, 0, false) + " steps.";
    else if (next.phase === "measuring" && periodicMode() && next.total > 1)  // the periods averaged, then the analysis
        message.innerHTML = "Averaged " + fnum(next.done, 2, 0, false) + " of " + fnum(next.total - 1, 2, 0, false) +
            " periods.";"""),
("""        excitation: get("excitation"), order: get("order"), repeats: get("repeats"), trigger_level: get("trigger"),""",
"""        excitation: get("excitation"), order: get("order"), repeats: get("repeats"), trigger_level: get("trigger"),
        level: levelAsRms() ? "rms" : "peak","""),
("""el("excitation").addEventListener("change", showState);""",
"""el("excitation").addEventListener("change", showState);
el("level-kind").addEventListener("change", showState);  // the level field's label and unit follow (syncLevelFields)"""),
])
