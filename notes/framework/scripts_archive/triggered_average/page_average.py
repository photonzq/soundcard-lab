"""The triggered averages on the main page (framework_plan.md, Section 52), in index.html, app.js and index.css.

- The Scope panel: "Averaging" (Off; Linear, triggers; Linear, until stopped; Exponential, triggers) with its count,
  Restart averaging and Stop/Continue averaging beside the run buttons, a reply line, and the count in a box of fixed
  width in the Scope's heading. The list follows the gateway's state (`scope_average`), so every page shows the same.
- The spectrum's Averaging list: "Vector, FFT frames", "Vector, until stopped" and "Vector, exponential", listed
  only while "Trigger with scope" is ticked; unticking it turns a vector mode into its power counterpart. The averaging
  line states how far noise not locked to the trigger has fallen.
- The Measurements' source line says when they are of the triggered average.
- Both information bubbles.

Each edit replaces text that must occur exactly once, unless its new text is there already: a second run changes
nothing. The files keep their line ends.

Usage: python page_average.py <frontend/web>
"""
import sys
from pathlib import Path


def mi(s): return f"<mi>{s}</mi>"
def mn(s): return f"<mn>{s}</mn>"
def mo(s, plain=False): return f'<mo stretchy="false">{s}</mo>' if plain else f"<mo>{s}</mo>"
def row(*xs): return "<mrow>" + "".join(xs) + "</mrow>"
def sub(a, b): return f"<msub>{a}{b}</msub>"
def sup(a, b): return f"<msup>{a}{b}</msup>"
def subsup(a, b, c): return f"<msubsup>{a}{b}{c}</msubsup>"
def frac(a, b): return f"<mfrac>{row(a)}{row(b)}</mfrac>"
def sqrt(a): return f"<msqrt>{a}</msqrt>"
def space(w="1em"): return f'<mspace width="{w}" />'
def paren(*xs): return mo("(", True) + "".join(xs) + mo(")", True)
def absv(*xs): return mo("|", True) + "".join(xs) + mo("|", True)
def summ(lo, hi): return f"<munderover><mo>&#x2211;</mo>{lo}{hi}</munderover>"
def inline(*xs): return '<math xmlns="http://www.w3.org/1998/Math/MathML" display="inline"><mrow>' + "".join(xs) + "</mrow></math>"
def block(*xs): return '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow>' + "".join(xs) + "</mrow></math>"


xbar = "<mover><mrow><mi>x</mi></mrow><mo stretchy=\"true\">&#x000AF;</mo></mover>"
Xbar = "<mover><mrow><mi>X</mi></mrow><mo stretchy=\"true\">&#x000AF;</mo></mover>"
t = mi("t")
SIG = mi("&#x3C3;")
MINUS = mo("&#x2212;")
PI = mi("&#x3C0;")

SAVG_HELP = (
    "Each triggered trace adds one record to the average, sample by sample: with " + inline(sub(mi("x"), mi("j")), paren(t))
    + " the record of trigger " + inline(mi("j")) + ", " + inline(t) + " the time from that trigger,"
    + block(xbar, paren(t), mo("="), frac(mn("1"), mi("m")), summ(row(mi("j"), mo("="), mn("1")), mi("m")),
            sub(mi("x"), mi("j")), paren(t))
    + "for the linear average of " + inline(mi("m")) + " records; the exponential one takes the mean of its first "
    + inline(mi("N")) + " records and then adds each with the weight " + inline(mn("1"), mo("/"), mi("N")) + ". What is "
    "locked to the trigger stays; noise that is not falls in rms as " + inline(mn("1"), mo("/"), sqrt(mi("m")))
    + ": 64 records lower it by " + inline(mn("20"), sub(mi("log"), mn("10")), sqrt(mn("64")), mo("="), mn("18.1"))
    + " dB. Each record is resampled to its trigger's interpolated time by a windowed sinc of 32 taps, flat within "
    "0.003 dB up to 0.40 of the sample rate, so that aligning the records adds no jitter of its own. The trigger's own "
    "jitter still smooths what changes fast: a jitter of " + inline(sub(SIG, t)) + " seconds rms lowers a component at "
    + inline(mi("f")) + " by the factor " + inline(sup(mi("e"), row(MINUS, sup(paren(mn("2"), PI, mi("f"), sub(SIG, t)), mn("2")),
                                                                    mo("/"), mn("2")))) + ", and an edge trigger on a "
    "noisy signal jitters by about the noise's rms over the signal's slope at the level. The generator trigger "
    "(Trigger type) follows the tone's phase and has no such jitter: use it for a signal buried in noise. In Auto mode "
    "only triggered traces are added; free running adds none. The average starts again when the trigger, the span or "
    "the trigger position change. Single with a number of triggers collects that many and stops. While the average is "
    "shown the measurements below are of it, and the scope's Save CSV saves it; the persistence still draws every trace.")

VECTOR_HELP = (
    " With Trigger with scope on, the vector averages average the frames' complex spectra instead, each rotated to its "
    "trigger:" + block(sub(Xbar, mi("k")), mo("="), frac(mn("1"), mi("m")), summ(row(mi("j"), mo("="), mn("1")), mi("m")),
                       subsup(mi("X"), mi("k"), paren(mi("j"))), sup(mi("e"), row(MINUS, mi("i"), mn("2"), PI, mi("k"),
                                                                                   sub(mi("d"), mi("j")), mo("/"), mi("N"))))
    + "with " + inline(sub(mi("d"), mi("j"))) + " the fraction of a frame from trigger " + inline(mi("j")) + " to its "
    "frame's first sample; the row shows " + inline(sup(absv(sub(Xbar, mi("k"))), mn("2"))) + ". It is the spectrum "
    "of the time-averaged frame: a tone locked to the trigger keeps its level while noise not locked to it falls by "
    + inline(mn("10"), sub(mi("log"), mn("10")), mi("m")) + " dB (18 dB for 64 frames), where a power average only "
    "steadies the noise at its level. The exponential one counts as " + inline(mn("2"), mi("N"), MINUS, mn("1"))
    + " frames once settled.")

HTML = [
    ('<label for="persist">Persistence<button',
     '<label for="savg">Averaging<button type="button" class="info" id="savg-help-i" data-info="savg-help" '
     'aria-label="Information">&#xE946;</button><span id="savg-help" class="info-pop info-math" popover="manual">'
     + SAVG_HELP + '</span></label>\n'
     '                <select id="savg">\n'
     '                    <option value="off:count" selected>Off</option>\n'
     '                    <option value="linear:count" title="The mean of a number of triggered traces, then it stops">Linear, triggers</option>\n'
     '                    <option value="linear:unbounded" title="The mean of every triggered trace until it is stopped">Linear, until stopped</option>\n'
     '                    <option value="exponential:count" title="A running average with a time constant in triggered traces">Exponential, triggers</option>\n'
     '                </select>\n'
     '                <label for="savg-count" data-savg="count">Triggers</label>\n'
     '                <input id="savg-count" data-savg="count" type="number" min="1" max="1000000" step="1" value="64">\n'
     '                <label for="persist">Persistence<button'),
    ('<button id="scope-run">Stop scope</button><button id="scope-single" title="Takes one triggered trace and stops">Single trace</button>',
     '<button id="scope-run">Stop scope</button><button id="scope-single" title="Takes one triggered trace and stops; '
     'with a number of triggers averaged, collects them all and stops">Single trace</button>'
     '<button id="savg-restart" data-savgon="on" title="Drops the average and starts it again">Restart averaging</button>'
     '<button id="savg-hold" data-savgon="on" title="Stop: adds no more traces and keeps the average; Continue: adds them again">Stop averaging</button>'),
    ('            <p id="persist-msg" class="small msg-line"></p>\n',
     '            <p id="persist-msg" class="small msg-line"></p>\n            <p id="savg-msg" class="small msg-line"></p>\n'),
    ('<span id="scope-persist" class="small value" hidden></span>',
     '<span id="scope-persist" class="small value" hidden></span><span id="scope-avg" class="small value" hidden></span>'),
    ('<option value="none:unbounded" selected>None (latest FFT frame)</option>',
     '<option value="none:unbounded" selected>None (latest FFT frame)</option>\n'
     '                        <option value="vlinear:count" title="The mean of the triggered frames\' complex spectra, over a number of frames" hidden>Vector, FFT frames</option>\n'
     '                        <option value="vlinear:unbounded" title="The mean of the triggered frames\' complex spectra, until stopped" hidden>Vector, until stopped</option>\n'
     '                        <option value="vexponential:count" title="A running average of the triggered frames\' complex spectra" hidden>Vector, exponential</option>'),
    ("which overstates it a little.</span>", "which overstates it a little." + VECTOR_HELP + "</span>"),
]

JS_BLOCK = r'''
// ---- the scope's triggered average (framework_plan.md, Section 52) ----------------------------------------------------
//
// The Scope panel's Averaging list follows the gateway's state (scope_average), not the page's own memory, so that every
// page shows the average that runs; its count sits in a box of fixed width in the Scope's heading.
let savgHeld = false;
function savgFields() {
    const [mode, by] = $("savg").value.split(":");
    showFields("savg", mode === "off" ? "" : by);
    showFields("savgon", mode === "off" ? "" : "on");
}
function sendScopeAverage(extra) {
    const [mode, by] = $("savg").value.split(":");
    send(Object.assign({type: "scope_average", mode, length_by: by,
                        count: Math.max(1, parseInt($("savg-count").value, 10) || 1)}, extra || {}));
}
function followScopeAverage(m) {
    const sa = m.scope_average;
    if (!sa) return;
    const v = sa.mode === "off" ? "off:count" : sa.mode + ":" + (sa.mode === "exponential" ? "count" : sa.length_by);
    if (document.activeElement !== $("savg") && $("savg").value !== v) $("savg").value = v;
    if (document.activeElement !== $("savg-count") && $("savg-count").value !== String(sa.count))
        $("savg-count").value = String(sa.count);
    savgHeld = !!sa.hold;
    putText($("savg-hold"), savgHeld ? "Continue averaging" : "Stop averaging");
    savgFields();
    showReply("savg-msg", sa.mode !== "off" ? own(m, "scope_average.message", sa.message) : "");
}
// The count in the Scope's heading, from the readout; numbers in boxes of fixed width (interfaces.md, Section 9).
function showScopeAverage(m) {
    const el = $("scope-avg");
    const on = !!(state && state.scope_average && state.scope_average.mode !== "off");
    if (el.hidden !== !on) el.hidden = !on;
    if (!on) return;
    const sa = m.scope_average;
    let text, plain;
    if ($("tmode").value === "free") text = plain = "averaging: no trigger in free running";
    else if (!sa || !sa.records) text = plain = "averaging: waiting for a trigger";
    else {
        const w = Math.max(3, String(sa.target || sa.records).length);
        const n = fnum(sa.records, w, 0, false), N = fnum(sa.target, w, 0, false);
        if (sa.mode === "exponential") {
            text = `averaged ${n} traces, time constant ${N}`;
            plain = `averaged ${sa.records} traces, time constant ${sa.target}`;
        } else if (sa.target > 0) {
            text = `averaged ${n} of ${N} traces`;
            plain = `averaged ${sa.records} of ${sa.target} traces`;
        } else {
            text = `averaged ${n} traces`;
            plain = `averaged ${sa.records} traces`;
        }
        const tail = sa.complete ? ", complete" : sa.held ? ", stopped" : "";
        text += tail;
        plain += tail;
    }
    showIn(el, text);
    el.title = plain + (sa && sa.skipped ? `; ${sa.skipped} triggered traces not added (a gap in the data)` : "");
}

// The spectrum's vector averages, listed only while the frames are triggered (Section 52); unticking Trigger with
// scope turns a vector mode into its power counterpart, which the gateway is then sent.
function vectorOptions() {
    const trig = $("spec-triggered").checked;
    for (const o of $("avg").options || []) if (o.value && o.value[0] === "v") o.hidden = !trig;
    if (!trig && $("avg").value[0] === "v") {
        $("avg").value = $("avg").value.slice(1);
        averagingInputs();
        return true;
    }
    return false;
}

'''

JS = [
    ("const AVG_TEXT = {\"linear:unbounded\": \"linear, until stopped\", \"linear:count\": \"linear, a number of FFT frames\",\n",
     "const AVG_TEXT = {\"linear:unbounded\": \"linear, until stopped\", \"linear:count\": \"linear, a number of FFT frames\",\n"
     "                  \"vlinear:count\": \"vector, a number of FFT frames\", \"vlinear:unbounded\": \"vector, until stopped\",\n"
     "                  \"vexponential:count\": \"vector, exponential\",\n"),
    ("    const [average, lengthBy] = $(\"avg\").value.split(\":\");\n    send(Object.assign({type: \"spectrum\",",
     "    const [kind, lengthBy] = $(\"avg\").value.split(\":\");\n"
     "    const vector = kind[0] === \"v\", average = vector ? kind.slice(1) : kind;  // the vector averages (Section 52)\n"
     "    send(Object.assign({type: \"spectrum\","),
    ("triggered: $(\"spec-triggered\").checked, reject_overload: $(\"avg-reject\").checked},",
     "triggered: $(\"spec-triggered\").checked, reject_overload: $(\"avg-reject\").checked, vector},"),
    ("        $(\"avg\").value = avg + \":\" + (avg === \"exponential\" && by === \"unbounded\" ? \"count\" : by);\n",
     "        $(\"avg\").value = (m.spectrum.vector && m.spectrum.triggered && avg !== \"peak\" && avg !== \"none\" ? \"v\" : \"\") +\n"
     "            avg + \":\" + (avg === \"exponential\" && by === \"unbounded\" ? \"count\" : by);\n"),
    ("        $(\"spec-triggered\").checked = !!m.spectrum.triggered;\n        averagingInputs();\n",
     "        $(\"spec-triggered\").checked = !!m.spectrum.triggered;\n        vectorOptions();\n        averagingInputs();\n"),
    ("        if (sp.average === \"none\") t = \"Latest FFT frame only\";\n",
     "        if (sp.vector && sp.triggered && sp.average !== \"none\") {  // the vector average (Section 52)\n"
     "            const mEq = m.equivalent_segments > 0 ? m.equivalent_segments : m.segments;\n"
     "            const down = mEq > 0 ? box(10 * Math.log10(mEq), 2, 1) : box(null, 2, 1);\n"
     "            t = sp.average === \"exponential\" ? `Vector, exponential, time constant ${N} FFT frames; ${n} so far` :\n"
     "                m.target > 0 ? `Vector: ${n} of ${N} FFT frames` : `Vector: ${n} FFT frames, until stopped`;\n"
     "            t += `; noise not locked to the trigger about ${down} dB down`;\n"
     "        } else if (sp.average === \"none\") t = \"Latest FFT frame only\";\n"),
    ("    showIn($(\"scope-info\"), si);\n    $(\"scope-info\").title = si;\n    persistCount();\n",
     "    showIn($(\"scope-info\"), si);\n    $(\"scope-info\").title = si;\n    persistCount();\n    showScopeAverage(m);\n"),
    ("    showReply(\"persist-msg\", m.persist && m.persist.on ? own(m, \"persist.message\", m.persist.message) : \"\");\n",
     "    showReply(\"persist-msg\", m.persist && m.persist.on ? own(m, \"persist.message\", m.persist.message) : \"\");\n"
     "    followScopeAverage(m);\n"),
    ("    const who = m.source === \"engine\" ? \"By the engine\" : \"By the gateway\";\n",
     "    const who = (m.source === \"engine\" ? \"By the engine\" : \"By the gateway\") +\n"
     "        (m.scope_average && m.scope_average.showing ? \", the waveform's of the triggered average\" : \"\");\n"),
    ("$(\"spec-triggered\").addEventListener(\"change\", () => { updateSpecInfo(); sendSpectrum(); });\n",
     "$(\"spec-triggered\").addEventListener(\"change\", () => { vectorOptions(); updateSpecInfo(); sendSpectrum(); });\n"
     "$(\"savg\").addEventListener(\"change\", () => { savgFields(); sendScopeAverage(); });\n"
     "$(\"savg-count\").addEventListener(\"change\", () => sendScopeAverage());\n"
     "$(\"savg-restart\").addEventListener(\"click\", () => sendScopeAverage({action: \"restart\"}));\n"
     "$(\"savg-hold\").addEventListener(\"click\", () => sendScopeAverage({action: savgHeld ? \"continue\" : \"stop\"}));\n"),
    ("averagingInputs();\ncrossFields();\nrtaFields();\n", "averagingInputs();\nvectorOptions();\nsavgFields();\ncrossFields();\nrtaFields();\n"),
    ("// ---- correlation, band power and spectrogram slices (framework_plan.md, Section 51)",
     JS_BLOCK.lstrip("\n") + "// ---- correlation, band power and spectrogram slices (framework_plan.md, Section 51)"),
]

CSS = [
    (".plot-head > #scope-persist { flex: 0 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; }\n",
     ".plot-head > #scope-persist { flex: 0 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; }\n"
     "/* The triggered average's count (plan Section 52): a slot of 22 em whatever it says, so that \"waiting for a trigger\"\n"
     "   and \"averaged 37 of 64 traces, complete\" do not move what follows; cut with an ellipsis where out of room. */\n"
     ".plot-head > #scope-avg { flex: 0 1 22em; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }\n"),
]


def edit(path, edits):
    raw = path.read_text(encoding="utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    done = 0
    for old, new in edits:
        if new in s:
            continue
        if s.count(old) != 1:
            sys.exit(f"{path.name}: {s.count(old)} places for {old[:70]!r}; stopped")
        s = s.replace(old, new)
        done += 1
    if done:
        path.write_text(s.replace("\n", "\r\n") if crlf else s, encoding="utf-8", newline="")
    print(f"{path.name}: {done} edits")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    web = Path(sys.argv[1])
    edit(web / "index.html", HTML)
    edit(web / "app.js", JS)
    edit(web / "index.css", CSS)


if __name__ == "__main__":
    main()
