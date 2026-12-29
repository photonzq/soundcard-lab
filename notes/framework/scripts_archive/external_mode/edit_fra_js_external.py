"""The FRA page's script for the external mode (framework_plan.md, Sections 176.8 to 176.10; built as Section 176.11).

One-off edit of frontend/web/fra.js, run from the repository's root: every output box may be unticked; noOutput() and
freeMode(); the fields shown and hidden by them; the reasons Run is disabled; the field problems of the Delay, the Hits
averaged and the Window time constant; the start's delay_s, hits and tau_w_s; the stored fields; the status lines of
an external run; its result drawn as lines without markers and its result bar. Each replacement must match exactly
once; the file keeps its own line endings.
"""
from pathlib import Path

p = Path("frontend/web/fra.js")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
t = raw.replace("\r\n", "\n")

edits = [
    # the modes
    ('const externalMode = () => impulseMode() && el("excitation").value === "6";\n',
     'const externalMode = () => impulseMode() && el("excitation").value === "6";\n'
     '// No output ticked (framework_plan.md, Sections 176.8 to 176.10): the shared outputs (state.fra_out.outputs) are\n'
     '// none, and nothing of the program\'s own plays. The Stepped sine then runs free, averaging the two inputs per FFT bin\n'
     '// (freeMode); the External trigger plays nothing anyway; the other stimuli would have nothing to play on.\n'
     'const noOutput = () => (deviceState?.fra_out?.outputs ?? 1) === 0;\n'
     'const freeMode = () => !impulseMode() && noOutput();\n'),
    # every box may be unticked
    ('            cb.addEventListener("change", () => {\n'
     '                const mask = outputMask();\n'
     '                if (mask === 0) { cb.checked = true; return; }  // at least one output\n',
     '            cb.addEventListener("change", () => {\n'
     '                // every box may be unticked: no output, the external mode (framework_plan.md, Section 176.8)\n'
     '                const mask = outputMask();\n'),
    # no shared-output note while nothing plays
    ('    const none = externalMode() || entries.length === 0;\n',
     '    const none = externalMode() || noOutput() || entries.length === 0;\n'),
    # showState: the free mode
    ('    const external = externalMode();\n'
     '    const available = Boolean(deviceState?.fra_available && ins?.state === "running" && (external || outs?.state === "running"));\n',
     '    const external = externalMode();\n'
     '    const free = freeMode();  // no output ticked: the Stepped sine runs free (Section 176.9)\n'
     '    // a run that plays nothing needs no output stream\n'
     '    const available = Boolean(deviceState?.fra_available && ins?.state === "running" &&\n'
     '                              (external || free || outs?.state === "running"));\n'),
    ('    const rows = `${paired}|${swept}|${periodic}|${external}`;\n',
     '    const rows = `${paired}|${swept}|${periodic}|${external}|${free}`;\n'),
    ('        for (const item of document.querySelectorAll(\n'
     '            "[data-fra-step], [data-fra-impulse], [data-fra-generated]")) {\n',
     '        for (const item of document.querySelectorAll(\n'
     '            "[data-fra-step], [data-fra-impulse], [data-fra-generated], [data-fra-free], [data-fra-played]")) {\n'),
    ('                (item.hasAttribute("data-fra-single") && paired);\n',
     '                (item.hasAttribute("data-fra-single") && paired) ||\n'
     '                // with no output ticked, the fields that act on a stimulus of the program\'s own go, the free\n'
     '                // run\'s Delay and line come (Section 176.8)\n'
     '                (item.hasAttribute("data-fra-played") && free) ||\n'
     '                (item.hasAttribute("data-fra-free") && !free);\n'),
    ('    const incompatible = available && !external && ins.rate !== outs.rate;\n'
     '    const insufficient = paired && (ins?.channels ?? 0) < 2;\n',
     '    const incompatible = available && !external && !free && ins.rate !== outs.rate;\n'
     '    const insufficient = paired && (ins?.channels ?? 0) < 2;\n'
     '    // with no output ticked: the free run needs a reference input, and only the External trigger among the impulse\n'
     '    // response\'s stimuli plays nothing (the engine\'s and the gateway\'s refusals in their words)\n'
     '    const unpaired = free && !paired;\n'
     '    const silent = noOutput() && swept && !external;\n'),
    ('    put(start, "disabled", !available || active || pending || incompatible || insufficient);\n',
     '    put(start, "disabled", !available || active || pending || incompatible || insufficient || unpaired || silent);\n'),
    ('    put(alignRun, "disabled", !available || active || pending || incompatible || external);\n'
     '    put(alignForget, "disabled", !alignment?.have || active || pending);\n'
     '    put(progress, "max", status.total || 1);\n'
     '    put(progress, "value", status.done);\n',
     '    put(alignRun, "disabled", !available || active || pending || incompatible || external || free);\n'
     '    put(alignForget, "disabled", !alignment?.have || active || pending);\n'
     '    // a free run has no end: its bar runs without a value while it averages (an indeterminate progress bar)\n'
     '    if (status.kind === "external" && !status.total && active) progress.removeAttribute("value");\n'
     '    else {\n'
     '        put(progress, "max", status.total || 1);\n'
     '        put(progress, "value", status.done);\n'
     '    }\n'),
    ('        devicesText = (external ? "" : outs.device + " → ") + ins.device + " (" + inputMode + ")" +\n',
     '        devicesText = (external || free ? "" : outs.device + " → ") + ins.device + " (" + inputMode + ")" +\n'),
    ('        const inRun = ins?.state === "running", outRun = external || outs?.state === "running";\n',
     '        const inRun = ins?.state === "running", outRun = external || free || outs?.state === "running";\n'),
    ('    const reasons = [insufficient ? "Two capture channels are required." : "",\n'
     '                     incompatible ? `Rates differ: output ${outs.rate} Hz, input ${ins.rate} Hz.` : ""];\n',
     '    const reasons = [insufficient ? "Two capture channels are required." : "",\n'
     '                     incompatible ? `Rates differ: output ${outs.rate} Hz, input ${ins.rate} Hz.` : "",\n'
     '                     unpaired ? "No output ticked: choose a reference input." : "",\n'
     '                     silent ? "No output is ticked: use the Stepped sine or External trigger." : ""];\n'),
    ('    put(warn, "className", "small " + (insufficient ? "status-error" : "status-warning"));\n',
     '    put(warn, "className", "small " + (insufficient || unpaired || silent ? "status-error" : "status-warning"));\n'),
    ('        paired ? "Route the stimulus to the Reference input and the device\'s output to the Response input: gain and " +\n',
     '        free ? "The Reference input is the signal that excites the device, such as a shaker\'s drive or a force; gain " +\n'
     '            "and phase are the Response input\'s relative to it, averaged per FFT bin over segments of the Minimum " +\n'
     '            "dwell." :\n'
     '        paired ? "Route the stimulus to the Reference input and the device\'s output to the Response input: gain and " +\n'),
    # the field problems
    ('    if (method.value === "stepped" && !(get("dwell") > 0)) return {key: "dwell", text: "Minimum dwell: above 0 ms."};\n',
     '    if (method.value === "stepped" && !(get("dwell") > 0)) return {key: "dwell", text: "Minimum dwell: above 0 ms."};\n'
     '    // the free run\'s delay and the External trigger\'s hits and window (framework_plan.md, Section 176.9), in the\n'
     '    // engine\'s words (fra_start_free, start_hits)\n'
     '    if (freeMode() && !(get("delay") >= 0)) return {key: "delay", text: "Delay: from 0 to below a segment\'s length."};\n'
     '    if (externalMode()) {\n'
     '        const hits = get("hits");\n'
     '        if (!(Number.isInteger(hits) && hits >= 1 && hits <= 65535))\n'
     '            return {key: "hits", text: "Hits averaged: a whole number from 1 to 65535."};\n'
     '        if (hits >= 2 && mode.value !== "pair")\n'
     '            return {key: "hits-reference", text: "Averaging hits needs a reference input."};\n'
     '        if (hits >= 2 && !(get("tau-w") >= 0)) return {key: "tau-w", text: "Window time constant: 0 s or more."};\n'
     '    }\n'),
    # the start's new fields
    ('        refine: refineUi.value(),  // a stepped run\'s automatic refinement (interfaces.md, Section 13.7)\n',
     '        // the external mode (interfaces.md, Section 13.14): the free run\'s delay of the response behind the reference\n'
     '        // (s), the External trigger\'s hits to average and the time constant of the window on the response (s)\n'
     '        delay_s: get("delay") / 1000, hits: get("hits"), tau_w_s: get("tau-w"),\n'
     '        refine: refineUi.value(),  // a stepped run\'s automatic refinement (interfaces.md, Section 13.7)\n'),
    # the stored fields
    ('    excite_below_oct: "excite-below", excite_above_oct: "excite-above"};\n',
     '    excite_below_oct: "excite-below", excite_above_oct: "excite-above", delay_ms: "delay", hits: "hits",\n'
     '    tau_w_s: "tau-w"};\n'),
    ('    "excite_below_oct", "excite_above_oct"]);\n',
     '    "excite_below_oct", "excite_above_oct", "delay_ms", "hits", "tau_w_s"]);\n'),
    # the status lines of an external run
    ('    let tip = "";  // the line\'s title where it says more than the line (else the line\'s own text)\n'
     '    if (next.phase === "measuring" && !impulseMode()) {\n',
     '    let tip = "";  // the line\'s title where it says more than the line (else the line\'s own text)\n'
     '    // an external run (interfaces.md, Section 13.14): running free, the segments averaged so far, Cancel ending it\n'
     '    // with the average; per hit, the hits averaged of those asked for, and the hit waited for\n'
     '    if (next.kind === "external" && (next.phase === "measuring" || next.phase === "aligning") &&\n'
     '        (next.total > 0 || next.phase === "measuring")) {\n'
     '        putHtml(message, next.total > 0\n'
     '            ? (next.phase === "aligning" ? "Waiting for hit " + fnum(next.done + 1, 5, 0, false) + " of " +\n'
     '               fnum(next.total, 5, 0, false) + "." : "Recording hit " + fnum(next.done + 1, 5, 0, false) + " of " +\n'
     '               fnum(next.total, 5, 0, false) + ".")\n'
     '            : "Averaged " + fnum(next.done, 7, 0, false) + " segments; Cancel ends the run with the average.");\n'
     '    } else if (next.phase === "measuring" && !impulseMode()) {\n'),
    ('        const kept = result?.partial && result.run === next.run && (next.phase === "cancelled" || next.phase === "failed")\n',
     '        // an external run says itself what it keeps\n'
     '        const kept = result?.partial && !result.external && result.run === next.run &&\n'
     '            (next.phase === "cancelled" || next.phase === "failed")\n'),
    # the external result drawn as lines, without a marker at each of its bins
    ('                const f = r.rows[0], rSwept = fitted || r.method === "impulse";\n',
     '                // an external result has a value at every FFT bin, often thousands: drawn as lines, no markers\n'
     '                const f = r.rows[0], rSwept = fitted || r.method === "impulse" || !!r.external;\n'),
    # the result bar
    ('    if (data.stored_only)\n'
     '        return "Measurement " + picked.no + " · kept by Store before the history: gain and phase of H1 only";\n',
     '    if (data.stored_only)\n'
     '        return "Measurement " + picked.no + " · kept by Store before the history: gain and phase of H1 only";\n'
     '    if (data.external) return externalText(data, picked.no, full);\n'),
    ('// ---- room acoustics (interfaces.md, Section 13.4) -------------------------------------------------------------------\n',
     '// The result bar\'s text for a run of the external mode (framework_plan.md, Sections 176.9 and 176.10; interfaces.md,\n'
     '// Section 13.14): the inputs; running free, the segments averaged and their worth in independent ones (Eq. 578),\n'
     '// their length and the delay taken out; per hit, the hits averaged of those asked and the window\'s time constant;\n'
     '// the bins\' spacing, the segments or records left out, the breaks in the input, and with `full` the band and rate.\n'
     'function externalText(data, no, full) {\n'
     '    const x = data.external, free = x.mode === 1;\n'
     '    const ended = data.partial && !(status.run === data.run && measuring());\n'
     '    const partialNote = !data.partial ? "" :\n'
     '        ended ? " · incomplete: what was averaged before the run ended" : " · measuring: the result so far";\n'
     '    const inputs = "Input " + (data.response + 1) + " / Input " + (data.reference + 1);\n'
     '    const ms = 1000 * x.nfft / data.sample_rate;\n'
     '    const count = free\n'
     '        ? x.segments + (x.segments === 1 ? " segment" : " segments") + " of " + ms.toFixed(1) + " ms, worth " +\n'
     '          x.equivalent.toFixed(1)\n'
     '        : x.segments + " of " + x.hits + " hits, records of " + ms.toFixed(1) + " ms";\n'
     '    const parts = [free ? "no output, running free" : "external trigger, hits averaged", inputs, count,\n'
     '                   "bins " + x.bin_hz.toPrecision(4) + " Hz apart",\n'
     '                   free && x.delay_s > 0 ? "delay " + (1000 * x.delay_s).toFixed(3) + " ms" : "",\n'
     '                   !free && x.tau_w_s > 0 ? "response window " + x.tau_w_s + " s" : "",\n'
     '                   x.rejected > 0 ? x.rejected + " left out" : "",\n'
     '                   x.breaks > 0 ? x.breaks + (x.breaks === 1 ? " break" : " breaks") : ""];\n'
     '    if (full) parts.push(shortHz(x.low_hz) + " to " + shortHz(x.high_hz), rateText(data.sample_rate));\n'
     '    return ["Measurement " + no, ...parts.filter(Boolean)].join(" · ") + partialNote + gainNote(gainScale(data));\n'
     '}\n\n'
     '// ---- room acoustics (interfaces.md, Section 13.4) -------------------------------------------------------------------\n'),
    # a script's head with no output
    ('                  `${inputs}, output ${res.output + 1}` +\n',
     '                  `${inputs}, ` + (res.output >= 0 ? `output ${res.output + 1}` : "no output (external excitation)") +\n'),
]
for old, new in edits:
    n = t.count(old)
    assert n == 1, (n, old[:100])
    t = t.replace(old, new)
if crlf:
    t = t.replace("\n", "\r\n")
p.write_bytes(t.encode("utf-8"))
print("fra.js edited:", len(edits), "replacements")
