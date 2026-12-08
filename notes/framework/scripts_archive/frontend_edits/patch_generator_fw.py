"""Generator page: fixed-width live counters and the preview's automatic axis (interfaces.md, Section 9)."""
import sys

path = sys.argv[1]
s = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"


def rep(old, new):
    global s
    old = old.replace("\n", nl)
    new = new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"anchor found {s.count(old)} times: {old[:60]!r}")
    s = s.replace(old, new)


rep('''        sumLines[0].textContent = `Clipped samples: ${clipped}`;''',
    '''        sumLines[0].innerHTML = `Clipped samples: ${fnum(clipped, 9, 0, false)}`;''')
rep('''    if (m.missed_frames) ti += `, ${m.missed_frames} frames missed by the gateway`;
    $("pt-info").textContent = ti;
    if (m.bin_hz) $("pf-info").textContent = `bin width ${m.bin_hz.toFixed(3)} Hz, ${m.segments} FFT frames averaged`;''',
    '''    if (m.missed_frames) ti += `, ${fnum(m.missed_frames, 6, 0, false)} frames missed by the gateway`;
    $("pt-info").innerHTML = ti;
    if (m.bin_hz) $("pf-info").innerHTML = `bin width ${m.bin_hz.toFixed(3)} Hz, ${fnum(m.segments, 6, 0, false)} FFT ` +
        "frames averaged";''')
rep('''    $("pv-meas-note").textContent = ch.length ? `Measured over the newest ${m.seconds.toFixed(2)} s of output; the ` +''',
    '''    $("pv-meas-note").innerHTML = ch.length ? `Measured over the newest ${fnum(m.seconds, 2, 2, false)} s of output; the ` +''')

rep('''function previewYBounds(frame) {
    if ($("pv-fullscale").checked) return {ymin: -1, ymax: 1};
    const mode = $("pv-vrange").value;
    if (mode !== "auto") {
        const vr = parseFloat(mode) || 1;
        return {ymin: -vr, ymax: vr};
    }
    if (!frame || !frame.data || frame.data.length === 0) return {ymin: -1, ymax: 1};''',
    '''// The automatic range in nice steps, kept while the trace still fits it (niceRange in plot.js).
let previewAuto = null;

function previewYBounds(frame) {
    if ($("pv-fullscale").checked) { previewAuto = null; return {ymin: -1, ymax: 1}; }
    const mode = $("pv-vrange").value;
    if (mode !== "auto") {
        previewAuto = null;
        const vr = parseFloat(mode) || 1;
        return {ymin: -vr, ymax: vr};
    }
    previewAuto = previewAutoRange(frame);
    return previewAuto;
}

function previewAutoRange(frame) {
    if (!frame || !frame.data || frame.data.length === 0) return previewAuto || {ymin: -1, ymax: 1};''')
rep('''    if (!isFinite(lo) || !isFinite(hi)) return {ymin: -1, ymax: 1};
    const span = hi - lo;
    if (span < 1e-6) {
        if (Math.abs(lo) < 1e-6) return {ymin: -1, ymax: 1};
        const mid = 0.5 * (lo + hi);
        const pad = Math.max(1e-5, Math.abs(mid) * 0.1);
        return {ymin: mid - pad, ymax: mid + pad};
    }
    const pad = 0.1 * span;
    return {ymin: lo - pad, ymax: hi + pad};
}''',
    '''    if (!isFinite(lo) || !isFinite(hi)) return previewAuto || {ymin: -1, ymax: 1};
    if (hi - lo < 1e-6 && Math.abs(lo) < 1e-6) return {ymin: -1, ymax: 1};  // silence: full scale
    return niceRange(lo, hi, 8, previewAuto);  // 8 grid steps, as drawTime draws them
}''')

open(path, "w", encoding="utf-8", newline="").write(s)
print("patched", path)
