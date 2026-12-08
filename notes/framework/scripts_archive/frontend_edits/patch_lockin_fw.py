"""Lock-in page: fixed-width live values and automatic axes with hysteresis (interfaces.md, Section 9)."""
import sys

path = sys.argv[1]
s = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"


def rep(old, new, count=1):
    global s
    old = old.replace("\n", nl)
    new = new.replace("\n", nl)
    if s.count(old) != count:
        raise SystemExit(f"anchor found {s.count(old)} times: {old[:70]!r}")
    s = s.replace(old, new)


# fsci's box: sign, digit, point, `dec` decimals and "e-04" make dec + 7 characters
rep('''function fsci(v, dec = 4) {
    return fw(sciText(v, dec), dec + 8);
}
''', '''function fsci(v, dec = 4) {
    return fw(sciText(v, dec), dec + 7);
}

// Automatic axis ranges in nice steps, with hysteresis, as in plot.js: niceCeil rounds up to 1, 2 or 5 times a power
// of ten; niceRange gives `div` grid steps of one such size, centred on the data, holding lo to hi with some room, and
// keeps the previous range `prev` while it still holds the data and the data fill at least a third of it.
function niceCeil(x) {
    const p = Math.pow(10, Math.floor(Math.log10(x)));
    const m = x / p;
    return (m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10) * p;
}

function niceRange(lo, hi, div, prev) {
    if (!(hi - lo > 1e-9 * Math.max(1, Math.abs(lo)))) {
        const pad = lo !== 0 ? Math.abs(lo) * 0.01 : 1e-5;  // a flat trace: 1 % of its value either side
        lo -= pad; hi += pad;
    }
    if (prev && prev.ymin <= lo && prev.ymax >= hi && hi - lo >= (prev.ymax - prev.ymin) / 3) return prev;
    let step = niceCeil((hi - lo) * 1.1 / div);
    for (let k = 0; k < 8; k++) {
        const ymin = step * Math.round((lo + hi) / 2 / step - div / 2), ymax = ymin + div * step;
        if (ymin <= lo && ymax >= hi) return {ymin, ymax};
        step = niceCeil(step * 1.01);  // the next of 1, 2, 5, 10
    }
    return {ymin: lo, ymax: hi};
}

// HTML (numbers in fixed-width boxes) as a node to append to a line built from text and status tags.
function htmlSpan(html) {
    const sp = document.createElement("span");
    sp.innerHTML = html;
    return sp;
}
''')

rep('''const dbfs = v => v > 0 ? (20 * Math.log10(v)).toFixed(2) : "-inf";''',
    '''const dbfs = v => v > 0 ? (20 * Math.log10(v)).toFixed(2) : "-inf";
const dbOf = v => v > 0 ? 20 * Math.log10(v) : -Infinity;  // for fnum: fixedText shows -Infinity as "-inf"
const deg = rad => rad * 180 / Math.PI;''')

# the demodulator table: every live number in a fixed format, so that a column holds still
rep('''        const cells = [[`${j + 1}`, ""], [g(d.r), "num"], [dbfs(d.r), "num"], [(d.phase * 180 / Math.PI).toFixed(2), "num"],
                       [g(d.x), "num"], [g(d.y), "num"], [`${g(d.mean_x, 4)} ± ${g(d.std_x, 2)}`, "num"],
                       [`${g(d.mean_y, 4)} ± ${g(d.std_y, 2)}`, "num"], [g(d.ref_hz, 8), "num"], [g(d.enbw, 3), "num"],''',
    '''        // R, X, Y, means and deviations in scientific notation of one width; dB and degrees with 2 decimals, the
        // reference and ENBW in hertz with 4 (interfaces.md, Section 9)
        const cells = [[`${j + 1}`, ""], [sciText(d.r), "num"], [fixedText(dbOf(d.r), 2), "num"],
                       [fixedText(deg(d.phase), 2), "num"], [sciText(d.x), "num"], [sciText(d.y), "num"],
                       [`${sciText(d.mean_x)} +/- ${sciText(d.std_x, 1)}`, "num"],
                       [`${sciText(d.mean_y)} +/- ${sciText(d.std_y, 1)}`, "num"], [fixedText(d.ref_hz, 4), "num"],
                       [fixedText(d.enbw, 4), "num"],''')

rep('''        line.append(`PLL ${p + 1} on input ${q.channel + 1}: `, tag,
                    `, ${g(q.freq_hz, 10)} Hz, phase error ${g(q.phase_err, 2)} rad rms, amplitude ${dbfs(q.amplitude)} dBFS` +
                    (q.locked ? `, locked for ${q.locked_s.toFixed(1)} s` : ""));''',
    '''        line.append(`PLL ${p + 1} on input ${q.channel + 1}: `, tag, htmlSpan(
                    `, ${fnum(q.freq_hz, 5, 4, false)} Hz, phase error ${fnum(q.phase_err, 1, 4, false)} rad rms, ` +
                    `amplitude ${fnum(dbOf(q.amplitude), 3, 2, true)} dBFS` +
                    (q.locked ? `, locked for ${fnum(q.locked_s, 6, 1, false)} s` : "")));''')

rep('''        line.append(`Fast ${j + 1}: R ${g(f.r)} (${dbfs(f.r)} dBFS), θ ${(f.phase * 180 / Math.PI).toFixed(2)}°, ` +
                    `X ${g(f.x)}, Y ${g(f.y)}, ENBW ${g(f.enbw, 3)} Hz; `, tag);''',
    '''        line.append(htmlSpan(`Fast ${j + 1}: R ${fsci(f.r)} (${fnum(dbOf(f.r), 3, 2, true)} dBFS), ` +
                    `θ ${fnum(deg(f.phase), 3, 2, true)}°, X ${fsci(f.x)}, Y ${fsci(f.y)}, ` +
                    `ENBW ${fnum(f.enbw, 3, 4, false)} Hz; `), tag);''')

rep('''    cr.append(tag, `; measured ${g(c.measured)} ${unit}, error ${g(c.error)} ${unit}, ` +
              `${c.actuator} ${g(c.output)} ${ACT_UNITS[c.actuator]}`);''',
    '''    cr.append(tag, htmlSpan(`; measured ${fsci(c.measured)} ${unit}, error ${fsci(c.error)} ${unit}, ` +
              `${c.actuator} ${fsci(c.output)} ${ACT_UNITS[c.actuator]}`));''')

# strip chart: a nice range in 5 steps, kept while the data fit; theta keeps its fixed -180 to 180 by 45
rep('''        if (!(hi > lo)) { const c = Number.isFinite(lo) ? lo : 0, d = Math.abs(c) * 1e-3 || 1e-6; lo = c - d; hi = c + d; }
        const pad = (hi - lo) * 0.05; lo -= pad; hi += pad;
    }''',
    '''        if (!Number.isFinite(lo)) { lo = 0; hi = 0; }
        const key = show + lines.map(([j, w]) => `${j}${w}`).join(",");
        if (!stripAuto || stripAuto.key !== key) stripAuto = null;  // other quantities: a fresh range
        const r = niceRange(lo, hi, 5, stripAuto);
        stripAuto = {ymin: r.ymin, ymax: r.ymax, key};
        lo = r.ymin; hi = r.ymax;
    }''')
rep('''    const sy = show === "theta" ? 45 : niceStep(hi - lo, 5);
    for (let y = Math.ceil(lo / sy) * sy; y <= hi; y += sy) P.gridY(Y(y), fmt(y, sy));''',
    '''    const sy = show === "theta" ? 45 : (hi - lo) / 5;
    for (let y = Math.ceil(lo / sy - 1e-9) * sy; y <= hi + sy * 1e-9; y += sy) P.gridY(Y(y), fmt(y, sy));''')

# X-Y plot: a symmetric nice range, kept while the trail fits
rep('''    r = (r || 1e-6) * 1.1;
    const X = x => sq.ox + (x + r) / (2 * r) * sq.side, Y = y => sq.oy + (r - y) / (2 * r) * sq.side;
    const s = niceStep(2 * r, sq.side < 260 ? 3 : 4);  // fewer labels on a narrow plot, so that they do not touch
    c.lineWidth = 1;
    for (let q = Math.ceil(-r / s) * s; q <= r; q += s) {''',
    '''    const div = sq.side < 260 ? 2 : 4;  // fewer labels on a narrow plot, so that they do not touch
    polarAuto = niceRange(-(r || 1e-6), r || 1e-6, div, polarAuto);
    r = polarAuto.ymax;
    const X = x => sq.ox + (x + r) / (2 * r) * sq.side, Y = y => sq.oy + (r - y) / (2 * r) * sq.side;
    const s = 2 * r / div;
    c.lineWidth = 1;
    for (let q = Math.ceil(-r / s - 1e-9) * s; q <= r + s * 1e-9; q += s) {''')

# phasor diagram: the outer circle stays while the longest arrow is between a third of it and all of it
rep('''    const step = niceStep((rmax || 1e-6) * 1.05, 4), rs = Math.ceil((rmax || 1e-6) * 1.05 / step) * step;''',
    '''    if (!phasorAuto || rmax > phasorAuto.rs || rmax < phasorAuto.rs / 3) {
        const st = niceStep((rmax || 1e-6) * 1.05, 4);
        phasorAuto = {step: st, rs: Math.ceil((rmax || 1e-6) * 1.05 / st) * st};
    }
    const {step, rs} = phasorAuto;''')

rep('''const FADE_STEPS = 12;''', '''const FADE_STEPS = 12;
let stripAuto = null, polarAuto = null, phasorAuto = null;  // automatic ranges last drawn, kept while they fit''')

open(path, "w", encoding="utf-8", newline="").write(s)
print("patched", path)
