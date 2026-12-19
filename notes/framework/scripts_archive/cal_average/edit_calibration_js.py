"""One-off edit of frontend/web/calibration.js for plan Section 95: the averages kept and sent with Read, the DMM's
value in V rms or V pp, and the averaged reading's title. Argument: the path of calibration.js.
"""
import sys

path = sys.argv[1]
t = open(path, encoding="utf-8", newline="").read()
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")


def sub(old, new, count=1):
    global t
    n = t.count(old)
    if n != count:
        sys.exit(f"expected {count} of {old[:70]!r}, found {n}")
    t = t.replace(old, new)


# 1. The averages kept by the browser, beside the plot's choice.
sub('''} catch (e) { /* no storage: the default */ }
''', '''} catch (e) { /* no storage: the default */ }
// The averages of a reading (plan Section 95), kept in the browser: they describe how a reading is taken, and the
// calibration file does not hold them.
const AVG_KEY = "scm-ui:calibration:averages";
const AVG_MAX = 10;  // calibration.cpp, kReadAveragesMax: the newest 10 s are always in the engine's ring
try {
    const kept = Number(localStorage.getItem(AVG_KEY));
    if (Number.isInteger(kept) && kept >= 1 && kept <= AVG_MAX) $("avg").value = String(kept);
} catch (e) { /* no storage: the default */ }
''')

# 2. The DMM's two fields.
sub('''// The rows are built once per channel count, so that typed values survive the state messages.''',
'''// The DMM's value in V rms or in V pp, as a signal generator or an oscilloscope gives it (plan Section 95.6): typing
// in either writes the other at once, V pp = 2\u221a2 V rms for a sine (Eq. 359), rounded to 6 significant digits, and
// Set K takes the field typed last, converted exactly, so that the rounding of the field written does not reach K.
// kind is "out" or "in"; the request still sends V rms.
const PP_PER_RMS = 2 * Math.SQRT2;
function dmmFields(kind, c) {
    const v = input("number", {min: 0, step: "any", id: `cal-${kind}-v-${c}`});
    const pp = input("number", {min: 0, step: "any", id: `cal-${kind}-vpp-${c}`});
    const fill = (from, to, factor, typed) => from.addEventListener("input", () => {
        const x = String(from.value).trim() === "" ? NaN : Number(from.value);
        to.value = Number.isFinite(x) ? String(+(x * factor).toPrecision(6)) : "";
        v.dataset.typed = typed;
    });
    fill(v, pp, PP_PER_RMS, "rms");
    fill(pp, v, 1 / PP_PER_RMS, "pp");
    return {v, pp};
}

// The DMM's value in V rms from the field typed last, or null after refusing.
function dmmChecked(panel, f, says) {
    if (f.v.dataset.typed === "pp") {
        const pp = checked(panel, f.pp, above0, says);
        return pp === null ? null : pp / PP_PER_RMS;
    }
    return checked(panel, f.v, above0, says);
}

// The rows are built once per channel count, so that typed values survive the state messages.''')

# 3. The tables' column counts.
sub('if (!n) noStream(body, "No output stream.", 7);', 'if (!n) noStream(body, "No output stream.", 8);')
sub('if (!n) noStream(body, "No input stream.", 7);', 'if (!n) noStream(body, "No input stream.", 8);')

# 4. The outputs' row.
sub('''        const v = input("number", {min: 0, step: "any", id: `cal-out-v-${c}`});
        cell(tr, v);
        // No level is sent''', '''        const dmm = dmmFields("out", c);
        cell(tr, dmm.v);
        cell(tr, dmm.pp);
        // No level is sent''')
sub('''            const vdmm = checked("outputs", v, above0, `enter output ${c + 1}'s DMM reading, above 0 V rms`);''',
    '''            const vdmm = dmmChecked("outputs", dmm, `enter output ${c + 1}'s DMM reading, above 0 V rms or V pp`);''')

# 5. The inputs' row: Read with the averages, the two DMM fields.
sub('''        cell(tr, button("Read", () => {
            const freq = fcalChecked("inputs");
            if (freq !== null) send({action: "read", input: c, freq_hz: freq, seconds: 1});
        }, "Measures the tone at the calibration frequency on this input"));''',
'''        cell(tr, button("Read", () => {
            const freq = fcalChecked("inputs");
            if (freq === null) return;
            const averages = checked("inputs", $("avg"), v => Number.isInteger(v) && v >= 1 && v <= AVG_MAX,
                `enter the Averages (s) under Input reading, a whole number from 1 to ${AVG_MAX}`);
            if (averages !== null) send({action: "read", input: c, freq_hz: freq, seconds: 1, averages});
        }, "Measures the tone at the calibration frequency on this input, over the newest Averages (s) seconds"));''')
sub('''        const v = input("number", {min: 0, step: "any", id: `cal-in-v-${c}`});
        cell(tr, v);
        cell(tr, button("Set K", () => {
            const vdmm = checked("inputs", v, above0, `enter input ${c + 1}'s DMM reading, above 0 V rms`);''',
'''        const dmm = dmmFields("in", c);
        cell(tr, dmm.v);
        cell(tr, dmm.pp);
        cell(tr, button("Set K", () => {
            const vdmm = dmmChecked("inputs", dmm, `enter input ${c + 1}'s DMM reading, above 0 V rms or V pp`);''')

# 6. The reading's title names the averages.
sub('''                (Number.isFinite(r.freq_hz) ? ` at ${r.freq_hz.toFixed(2)} Hz` : "") + (r.clipped ? ", clipped" : "") : "-");''',
'''                (Number.isFinite(r.freq_hz) ? ` at ${r.freq_hz.toFixed(2)} Hz` : "") + (r.clipped ? ", clipped" : "") +
                (r.averages > 1 ? `, the mean of ${r.averages} readings of 1 s` : "") : "-");''')

# 7. The averages kept when changed.
sub('''$("show").addEventListener("change", () => {''', '''$("avg").addEventListener("change", () => {
    try { localStorage.setItem(AVG_KEY, $("avg").value); } catch (e) { /* not kept */ }
});

$("show").addEventListener("change", () => {''')

if crlf:
    t = t.replace("\n", "\r\n")
open(path, "w", encoding="utf-8", newline="").write(t)
print("calibration.js edited")
