"""Finding 1 of fra_impulse_review.md, options B and D, the FRA page's part (the engine's and the gateway's are
fix_finding1_engine_bd.py and fix_finding1_gateway_bd.py).

B: two fields in the impulse methods' generated settings, Excite below Start and Excite above Stop, in octaves (0 to 4,
default 0), with an information tip on what they do, the risk to the device and the cost in signal-to-noise ratio;
sent with the start as excite_below_oct and excite_above_oct and kept with the FRA settings.

D: the magnitude and phase plots shade in grey, for the measurement picked last, the frequencies where the gate's own
error (gate_error_db, gate_error_deg of fra_gate) passes 0.1 dB or 1 degree (the user's choice); fra_math.js's
gateErrorSpans gives the spans, each reaching halfway on a log scale to the neighbouring points within the limits. The
magnitude's and the phase's information texts say what the grey means.

Checks: fra_math_check (the spans of known rows); fra_page_check (the fields' range, the margins in the start message,
the spans of a gated result and the grey drawn on the magnitude plot).
Usage: python fix_finding1_page_bd.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
staged = {}  # every file's new text, written only once every edit of every file has matched


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: {n} matches for {old[:70]!r}; nothing written")
        s = s.replace(old, new)
    staged[p] = (s.replace("\n", "\r\n") if crlf else s).encode("utf-8")
    print(rel, len(pairs), "edits staged")


EXCITE_HELP = (
    "The stimulus also plays this many octaves below Start and above Stop, while the response is shown from Start to "
    "Stop. Played only from Start to Stop, the gated curve reads 3 to 5 dB low at its first and last points. With one "
    "octave below and half an octave above, the top end reads true and the bottom end within about 0.5 dB; the grey "
    "on the plots shows what remains. The device then receives energy outside the band you set: a tweeter measured "
    "from 2 kHz with one octave below receives energy down to 1 kHz. A sweep of the same length spends less time in "
    "the band, so the signal-to-noise ratio falls: 0.9 dB for 50 Hz to 14 kHz instead of 100 Hz to 10 kHz. The top "
    "stops at 0.45 times the sample rate. The MLS plays every frequency anyway; for it only the band the response is "
    "divided over widens. 0 to 4 octaves each; 0 plays Start to Stop.")
GREY_MAG = (
    "<span class=\"info-text\">Grey marks, on the measurement picked last from an impulse method, the frequencies "
    "where the gate alone moves the gain of a path that only delays the signal by more than 0.1 dB, or its phase by "
    "more than 1°: there the curve shows the gate as well as the device. Exciting beyond Start and Stop narrows it at "
    "both ends; a gate that starts earlier before the peak narrows it at the low end.</span>")
GREY_PHASE = (
    " Grey marks where the gate alone moves the phase of a path that only delays the signal by more than 1°, or its "
    "gain by more than 0.1 dB (see Magnitude).")

# --- fra.html ---------------------------------------------------------------------------------------------------------
edit("frontend/web/fra.html", [
    ("                        <input id=\"fra-tail\" type=\"number\" min=\"0\" step=\"any\" value=\"1\" data-fra-impulse data-fra-aperiodic required disabled hidden>\n",
     "                        <input id=\"fra-tail\" type=\"number\" min=\"0\" step=\"any\" value=\"1\" data-fra-impulse data-fra-aperiodic required disabled hidden>\n"
     "                        <label for=\"fra-excite-below\" data-fra-impulse data-fra-generated hidden>Excite below Start (oct)<button type=\"button\" class=\"info\" id=\"fra-excite-help-i\" data-info=\"fra-excite-help\" aria-label=\"Information\">&#xE946;</button><span id=\"fra-excite-help\" class=\"info-pop\" popover=\"manual\">" + EXCITE_HELP + "</span></label>\n"
     "                        <input id=\"fra-excite-below\" type=\"number\" min=\"0\" max=\"4\" step=\"any\" value=\"0\" data-fra-impulse data-fra-generated required disabled hidden>\n"
     "                        <label for=\"fra-excite-above\" data-fra-impulse data-fra-generated hidden>Excite above Stop (oct)</label>\n"
     "                        <input id=\"fra-excite-above\" type=\"number\" min=\"0\" max=\"4\" step=\"any\" value=\"0\" data-fra-impulse data-fra-generated required disabled hidden>\n"),
    ("It applies to the magnitude and the group delay, not to the phase.</span></div><span id=\"fra-magnitude-cursor\"",
     "It applies to the magnitude and the group delay, not to the phase.</span>" + GREY_MAG +
     "</div><span id=\"fra-magnitude-cursor\""),
    ("Ticked, every point lies within ±180°.</div><span id=\"fra-phase-cursor\"",
     "Ticked, every point lies within ±180°." + GREY_PHASE + "</div><span id=\"fra-phase-cursor\""),
])

# --- fra_math.js ------------------------------------------------------------------------------------------------------
edit("frontend/web/fra_math.js", [
    ("if (typeof module !== \"undefined\") module.exports = {wrap180, groupDelay, loopMargins, smoothFractionalOctaveLinear,\n"
     "                                                     fraGainScale, levelAxisOffsets, responseAt, normalizeRows,\n"
     "                                                     denormalizeRows};\n",
     "// The frequencies a gate distorts (fra_impulse_review.md, finding 1, option D): the spans [lo, hi] in Hz over the\n"
     "// points where the gate's own error passes dbLimit in gain or degLimit in phase, or is missing. Each span reaches\n"
     "// halfway, on a log scale, to the neighbouring point within the limits, and to the curve's end at its ends. freqs\n"
     "// rising; errDb and errDeg one value per frequency.\n"
     "function gateErrorSpans(freqs, errDb, errDeg, dbLimit = 0.1, degLimit = 1) {\n"
     "    const n = Math.min(freqs.length, errDb.length, errDeg.length);\n"
     "    const within = i => Number.isFinite(errDb[i]) && Math.abs(errDb[i]) <= dbLimit &&\n"
     "        Number.isFinite(errDeg[i]) && Math.abs(errDeg[i]) <= degLimit;\n"
     "    const spans = [];\n"
     "    for (let i = 0; i < n;) {\n"
     "        if (within(i)) { ++i; continue; }\n"
     "        let j = i;\n"
     "        while (j + 1 < n && !within(j + 1)) ++j;\n"
     "        spans.push([i === 0 ? freqs[0] : Math.sqrt(freqs[i - 1] * freqs[i]),\n"
     "                    j === n - 1 ? freqs[n - 1] : Math.sqrt(freqs[j] * freqs[j + 1])]);\n"
     "        i = j + 1;\n"
     "    }\n"
     "    return spans;\n"
     "}\n"
     "\n"
     "if (typeof module !== \"undefined\") module.exports = {wrap180, groupDelay, loopMargins, smoothFractionalOctaveLinear,\n"
     "                                                     fraGainScale, levelAxisOffsets, responseAt, normalizeRows,\n"
     "                                                     denormalizeRows, gateErrorSpans};\n"),
])

# --- fra.js -----------------------------------------------------------------------------------------------------------
edit("frontend/web/fra.js", [
    # the start message
    ("        excitation: get(\"excitation\"), order: get(\"order\"), repeats: get(\"repeats\"), trigger_level: get(\"trigger\"),\n",
     "        excitation: get(\"excitation\"), order: get(\"order\"), repeats: get(\"repeats\"), trigger_level: get(\"trigger\"),\n"
     "        // the excitation beyond Start and Stop, in octaves (fra_impulse_review.md, finding 1, option B)\n"
     "        excite_below_oct: get(\"excite-below\"), excite_above_oct: get(\"excite-above\"),\n"),
    # the settings kept by the gateway
    ("    timeout_s: \"timeout\", trigger_level: \"trigger\", tail_s: \"tail\", align_s: \"align\", filtered: \"filtered\"};\n"
     "const NUMERIC_SETTINGS = new Set([\"excitation\", \"response\", \"reference\", \"low_hz\", \"high_hz\", \"points\", \"settle_ms\",\n"
     "    \"dwell_ms\", \"sweep_s\", \"order\", \"repeats\", \"timeout_s\", \"trigger_level\", \"tail_s\", \"align_s\"]);\n",
     "    timeout_s: \"timeout\", trigger_level: \"trigger\", tail_s: \"tail\", align_s: \"align\", filtered: \"filtered\",\n"
     "    excite_below_oct: \"excite-below\", excite_above_oct: \"excite-above\"};\n"
     "const NUMERIC_SETTINGS = new Set([\"excitation\", \"response\", \"reference\", \"low_hz\", \"high_hz\", \"points\", \"settle_ms\",\n"
     "    \"dwell_ms\", \"sweep_s\", \"order\", \"repeats\", \"timeout_s\", \"trigger_level\", \"tail_s\", \"align_s\",\n"
     "    \"excite_below_oct\", \"excite_above_oct\"]);\n"),
    # the spans of the measurement picked last
    ("function drawResponse(due) {\n",
     "// The frequencies the gate distorts on an impulse method's gated curve (fra_impulse_review.md, finding 1, option D):\n"
     "// where the gate alone moves a path that only delays the signal by more than 0.1 dB or 1 degree (the user's choice),\n"
     "// as spans [lo, hi] in Hz (gateErrorSpans, fra_math.js); none for a result without the gate's error.\n"
     "const GATE_ERROR_DB = 0.1, GATE_ERROR_DEG = 1;\n"
     "function gateErrorSpansOf(r) {\n"
     "    if (!r || r.method !== \"impulse\" || !Array.isArray(r.gate_error_db) || !Array.isArray(r.gate_error_deg)) return [];\n"
     "    return gateErrorSpans(r.rows[0], r.gate_error_db, r.gate_error_deg, GATE_ERROR_DB, GATE_ERROR_DEG);\n"
     "}\n"
     "\n"
     "function drawResponse(due) {\n"),
    # the grey on the magnitude and the phase
    ("        if (limited) drawLimits(p, xpos, ypos, fMin, fMax, shownMag);\n",
     "        // the frequencies the gate distorts on the measurement picked last (gateErrorSpansOf), behind the curves in grey\n"
     "        if ((item.id === \"magnitude\" || phase) && last) {\n"
     "            const spans = gateErrorSpansOf(shownResult(last)).filter(([lo, hi]) => hi > fMin && lo < fMax);\n"
     "            if (spans.length) {\n"
     "                c.save();\n"
     "                c.fillStyle = cssVar(\"--text\");\n"
     "                c.globalAlpha = 0.1;\n"
     "                for (const [lo, hi] of spans) {\n"
     "                    const x0 = p.m.l + xpos(Math.max(lo, fMin)), x1 = p.m.l + xpos(Math.min(hi, fMax));\n"
     "                    c.fillRect(x0, p.m.t, x1 - x0, p.ph);\n"
     "                }\n"
     "                c.restore();\n"
     "            }\n"
     "        }\n"
     "        if (limited) drawLimits(p, xpos, ypos, fMin, fMax, shownMag);\n"),
])

# --- fra_math_check.js ------------------------------------------------------------------------------------------------
edit("frontend/checks/fra_math_check.js", [
    ("const {wrap180, groupDelay, loopMargins, smoothFractionalOctaveLinear, fraGainScale, levelAxisOffsets} =\n"
     "    require(path.join(__dirname, \"..\", \"web\", \"fra_math.js\"));\n",
     "const {wrap180, groupDelay, loopMargins, smoothFractionalOctaveLinear, fraGainScale, levelAxisOffsets,\n"
     "       gateErrorSpans} = require(path.join(__dirname, \"..\", \"web\", \"fra_math.js\"));\n"),
    ("console.log(failed.length ? `${failed.length} checks failed: ${failed.join(\"; \")}` : \"all checks passed\");\n",
     "{\n"
     "    // The frequencies a gate distorts (fra_impulse_review.md, finding 1, option D): points 1, 2, 4, 8, 16 and 32 Hz with\n"
     "    // the gate's error passing 0.1 dB at 1 Hz, 1 degree at 16 Hz and missing at 32 Hz: two spans, from 1 Hz to\n"
     "    // sqrt(1 x 2) Hz and from sqrt(8 x 16) Hz to 32 Hz, the last two points joined; none where all lie within.\n"
     "    const f = [1, 2, 4, 8, 16, 32];\n"
     "    const spans = gateErrorSpans(f, [0.2, 0.05, 0, -0.1, 0, 0], [0, 0, -1, 0.5, 1.5, null], 0.1, 1);\n"
     "    check(\"gate error spans: two\", spans.length, 2, 0);\n"
     "    check(\"gate error spans: the first from 1 Hz (Hz)\", spans.length === 2 ? spans[0][0] : -1, 1, 0);\n"
     "    check(\"gate error spans: the first to sqrt(2) Hz (Hz)\", spans.length === 2 ? spans[0][1] : -1, Math.SQRT2, 1e-12);\n"
     "    check(\"gate error spans: the second from sqrt(128) Hz (Hz)\", spans.length === 2 ? spans[1][0] : -1, Math.sqrt(128),\n"
     "          1e-12);\n"
     "    check(\"gate error spans: the second to 32 Hz (Hz)\", spans.length === 2 ? spans[1][1] : -1, 32, 0);\n"
     "    check(\"gate error spans: none where every point lies within\", gateErrorSpans(f, f.map(() => 0.1), f.map(() => -1)).length,\n"
     "          0, 0);\n"
     "}\n"
     "\n"
     "console.log(failed.length ? `${failed.length} checks failed: ${failed.join(\"; \")}` : \"all checks passed\");\n"),
])

# --- fra_page_check.js ------------------------------------------------------------------------------------------------
edit("frontend/checks/fra_page_check.js", [
    ("        check(\"start, level as the peak: sent level \\\"peak\\\" (1 = yes)\", lastStart()?.level === \"peak\" ? 1 : 0, 1, 0);\n"
     "        deliver({type: \"fra_reply\", action: \"start\", ok: true, run: 42, total: 17, message: \"Waiting for excitation.\",\n"
     "                 warning: \"\"});\n"
     "        deliver({type: \"fra_status\", run: 42, phase: \"complete\", done: 17, total: 17, message: \"\"});\n",
     "        check(\"start, level as the peak: sent level \\\"peak\\\" (1 = yes)\", lastStart()?.level === \"peak\" ? 1 : 0, 1, 0);\n"
     "        deliver({type: \"fra_reply\", action: \"start\", ok: true, run: 42, total: 17, message: \"Waiting for excitation.\",\n"
     "                 warning: \"\"});\n"
     "        deliver({type: \"fra_status\", run: 42, phase: \"complete\", done: 17, total: 17, message: \"\"});\n"
     "        // the excitation beyond Start and Stop (fra_impulse_review.md, finding 1, option B): 0 to 4 octaves each, sent\n"
     "        // with the start\n"
     "        check(\"Excite below Start and above Stop: 0 to 4 octaves (sum of the four limits)\",\n"
     "              [\"excite-below\", \"excite-above\"].reduce((s, id) => s + Number($(id).getAttribute(\"min\")) +\n"
     "                                                       Number($(id).getAttribute(\"max\")), 0), 8, 0);\n"
     "        $(\"excite-below\").value = \"1\";\n"
     "        $(\"excite-above\").value = \"0.5\";\n"
     "        $(\"start\").click();\n"
     "        check(\"start: the margins sent, 1 and 0.5 octaves (1 = yes)\",\n"
     "              lastStart()?.excite_below_oct === 1 && lastStart()?.excite_above_oct === 0.5 ? 1 : 0, 1, 0);\n"
     "        deliver({type: \"fra_reply\", action: \"start\", ok: true, run: 43, total: 17, message: \"Waiting for excitation.\",\n"
     "                 warning: \"\"});\n"
     "        deliver({type: \"fra_status\", run: 43, phase: \"complete\", done: 17, total: 17, message: \"\"});\n"
     "        $(\"excite-below\").value = \"0\";\n"
     "        $(\"excite-above\").value = \"0\";\n"),
    ("    deliver({...gated(7, lastGate().revision), snr_db: [31.5, 44.75]});\n"
     "    check(\"SNR: a gated result with snr_db shows the SNR panel (1 = shown)\", $(\"snr-panel\").hidden ? 0 : 1, 1, 0);\n",
     "    deliver({...gated(7, lastGate().revision), snr_db: [31.5, 44.75]});\n"
     "    check(\"SNR: a gated result with snr_db shows the SNR panel (1 = shown)\", $(\"snr-panel\").hidden ? 0 : 1, 1, 0);\n"
     "    {\n"
     "        // the gate's own error (fra_impulse_review.md, finding 1, option D): 0.5 dB at 100 Hz and none at 1 kHz give\n"
     "        // one span, from 100 Hz to sqrt(100 x 1000) = 316.23 Hz, drawn in grey on the magnitude\n"
     "        deliver({...gated(7, lastGate().revision), snr_db: [31.5, 44.75], gate_error_db: [-0.5, 0],\n"
     "                 gate_error_deg: [0, 0]});\n"
     "        const spans = JSON.parse(vm.runInContext(\"JSON.stringify(gateErrorSpansOf(shownResult(FraHistory.last())))\",\n"
     "                                                 sandbox));\n"
     "        check(\"gate error: one span (count)\", spans.length, 1, 0);\n"
     "        check(\"gate error: from 100 Hz (Hz)\", spans.length ? spans[0][0] : -1, 100, 1e-9);\n"
     "        check(\"gate error: to sqrt(100 x 1000) Hz (Hz)\", spans.length ? spans[0][1] : -1, Math.sqrt(1e5), 1e-9);\n"
     "        const ctx = elements[\"fra-magnitude\"].getContext();\n"
     "        const rects = [];\n"
     "        ctx.fillRect = () => rects.push({style: ctx.fillStyle, alpha: ctx.globalAlpha});\n"
     "        elements[\"fra-magnitude\"].dispatch(\"pointerleave\");\n"
     "        delete ctx.fillRect;\n"
     "        check(\"gate error: the span drawn in grey on the magnitude (count of grey rectangles)\",\n"
     "              rects.filter(r => r.alpha === 0.1 && String(r.style).includes(\"--text\")).length, 1, 0);\n"
     "        deliver({...gated(7, lastGate().revision), snr_db: [31.5, 44.75]});\n"
     "    }\n"),
])

for path, data in staged.items():
    path.write_bytes(data)
print(len(staged), "files written")
