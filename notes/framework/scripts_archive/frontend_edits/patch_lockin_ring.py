"""Lock-in page: the plots' history in a ring buffer of typed arrays, with a binary search for the span's start."""
import sys

path = sys.argv[1]
s = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"


def rep(old, new):
    global s
    old = old.replace("\n", nl)
    new = new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"anchor found {s.count(old)} times: {old[:70]!r}")
    s = s.replace(old, new)


rep('''const chart = {rate: 0, t: [], v: []};  // t: lock-in time (s), v: Float32Array(16) per frame''',
    '''// The plots' history: a ring buffer of typed arrays, so that a new frame allocates nothing and dropping the oldest moves
// nothing. t holds the lock-in time (s) of each slot, v the frame's ch values (X and Y of each demodulator) at
// slot * ch; n frames are held, the newest just before head. The capacity starts small and doubles as the kept length
// needs it, up to LI_MAX_FRAMES.
const chart = {rate: 0, ch: 0, cap: 0, head: 0, n: 0, t: new Float64Array(0), v: new Float32Array(0)};
const slotOf = i => (chart.head - chart.n + i + chart.cap) % chart.cap;  // i: 0 the oldest frame held, n - 1 the newest
const histT = i => chart.t[slotOf(i)];
const histV = (i, c) => chart.v[slotOf(i) * chart.ch + c];

function histClear() { chart.n = 0; chart.head = 0; }

// Room for `need` frames: a larger buffer with the held frames copied over in order, the oldest at slot 0.
function histGrow(need) {
    const cap = Math.min(LI_MAX_FRAMES, Math.max(need, 2 * chart.cap, 1024));
    if (cap <= chart.cap) return;
    const t = new Float64Array(cap), v = new Float32Array(cap * chart.ch);
    for (let i = 0; i < chart.n; i++) {
        const s0 = slotOf(i);
        t[i] = chart.t[s0];
        v.set(chart.v.subarray(s0 * chart.ch, (s0 + 1) * chart.ch), i * chart.ch);
    }
    Object.assign(chart, {t, v, cap, head: chart.n % cap});
}

// The first frame at or after time t0 (n if none): the times rise from the oldest frame to the newest.
function histFirstAt(t0) {
    let lo = 0, hi = chart.n;
    while (lo < hi) {
        const mid = (lo + hi) >> 1;
        if (histT(mid) < t0) lo = mid + 1; else hi = mid;
    }
    return lo;
}''')

rep('''    const data = new Float32Array(buf, 32, ch * n);  // channel-major
    if (1 / dx !== chart.rate) { chart.rate = 1 / dx; chart.t = []; chart.v = []; }
    if (chart.t.length && x0 < chart.t[chart.t.length - 1]) { chart.t = []; chart.v = []; }  // a new stream
    for (let k = 0; k < n; k++) {
        const v = new Float32Array(ch);
        for (let c = 0; c < ch; c++) v[c] = data[c * n + k];
        chart.t.push(x0 + k * dx);
        chart.v.push(v);
    }
    // the history the plots need: the strip chart's span or the X-Y persistence, whichever is longer (0: everything)
    const persist = num("li-persist", 10);
    const seconds = persist > 0 ? Math.max(num("li-span", 30), persist) : Infinity;
    const keep = Math.min(LI_MAX_FRAMES, Number.isFinite(seconds) ? Math.ceil(seconds * chart.rate) + 1 : LI_MAX_FRAMES);
    if (chart.t.length > keep) {
        chart.t.splice(0, chart.t.length - keep);
        chart.v.splice(0, chart.v.length - keep);
    }
    requestDraw();''',
    '''    const data = new Float32Array(buf, 32, ch * n);  // channel-major
    if (1 / dx !== chart.rate || ch !== chart.ch) {  // another rate or layout: a fresh buffer
        Object.assign(chart, {rate: 1 / dx, ch, cap: 0, t: new Float64Array(0), v: new Float32Array(0)});
        histClear();
    }
    if (chart.n && x0 < histT(chart.n - 1)) histClear();  // a new stream
    // the history the plots need: the strip chart's span or the X-Y persistence, whichever is longer (0: everything)
    const persist = num("li-persist", 10);
    const seconds = persist > 0 ? Math.max(num("li-span", 30), persist) : Infinity;
    const keep = Math.min(LI_MAX_FRAMES, Number.isFinite(seconds) ? Math.ceil(seconds * chart.rate) + 1 : LI_MAX_FRAMES);
    if (chart.cap < Math.min(keep, chart.n + n)) histGrow(Math.min(keep, chart.n + n));
    for (let k = 0; k < n; k++) {
        const s0 = chart.head;
        chart.t[s0] = x0 + k * dx;
        for (let c = 0; c < ch; c++) chart.v[s0 * ch + c] = data[c * n + k];
        chart.head = (s0 + 1) % chart.cap;
        if (chart.n < chart.cap) chart.n++;  // a full buffer: the newest frame took the oldest one's slot
    }
    if (chart.n > keep) chart.n = keep;  // the oldest frames beyond what the plots need are dropped
    requestDraw(["strip", "polar"]);''')

# the strip chart
rep('''    const P = strip, show = $("li-quantity").value, t = chart.t, v = chart.v, on = enabled();
    P.begin();
    if (t.length < 2 || !on.length) { P.message("no lock-in output yet"); P.frame("s", ""); return; }''',
    '''    const P = strip, show = $("li-quantity").value, nh = chart.n, on = enabled();
    P.begin();
    if (nh < 2 || !on.length) { P.message("no lock-in output yet"); P.frame("s", ""); return; }''')
rep('''    const value = (fr, j, w) => {
        const x = fr[2 * j], y = fr[2 * j + 1];
        if (show === "xy") return w ? y : x;
        return show === "theta" ? Math.atan2(y, x) * 180 / Math.PI : Math.hypot(x, y);
    };
    const t1 = t[t.length - 1], t0 = t1 - num("li-span", 30);
    let lo = Infinity, hi = -Infinity;
    if (show === "theta") { lo = -180; hi = 180; } else {
        for (let i = 0; i < t.length; i++) {
            if (t[i] < t0) continue;
            for (const [j, w] of lines) { const y = value(v[i], j, w); if (y < lo) lo = y; if (y > hi) hi = y; }
        }''',
    '''    const value = (i, j, w) => {
        const x = histV(i, 2 * j), y = histV(i, 2 * j + 1);
        if (show === "xy") return w ? y : x;
        return show === "theta" ? Math.atan2(y, x) * 180 / Math.PI : Math.hypot(x, y);
    };
    const t1 = histT(nh - 1), t0 = t1 - num("li-span", 30), i0 = histFirstAt(t0);
    let lo = Infinity, hi = -Infinity;
    if (show === "theta") { lo = -180; hi = 180; } else {
        for (let i = i0; i < nh; i++)
            for (const [j, w] of lines) { const y = value(i, j, w); if (y < lo) lo = y; if (y > hi) hi = y; }''')
rep('''        let started = false;
        const gap = 1.5 / chart.rate;  // frames further apart than this lie on either side of missed frames
        for (let i = 0; i < t.length; i++) {
            if (t[i] < t0) continue;
            const px = P.m.l + X(t[i]), py = P.m.t + Y(value(v[i], j, w));
            if (started && t[i] - t[i - 1] <= gap) c.lineTo(px, py); else { c.moveTo(px, py); started = true; }
        }''',
    '''        let started = false, tp = 0;
        const gap = 1.5 / chart.rate;  // frames further apart than this lie on either side of missed frames
        for (let i = i0; i < nh; i++) {
            const ti = histT(i), px = P.m.l + X(ti), py = P.m.t + Y(value(i, j, w));
            if (started && ti - tp <= gap) c.lineTo(px, py); else { c.moveTo(px, py); started = true; }
            tp = ti;
        }''')
rep('''    $("li-chart-info").innerHTML = holding ? "held" : `${fnum(t.length, 7, 0, false)} points`;''',
    '''    $("li-chart-info").innerHTML = holding ? "held" : `${fnum(nh, 7, 0, false)} points`;''')

# the X-Y plot
rep('''    const P = polar, t = chart.t, v = chart.v, on = enabled();
    const sq = square(P), c = P.ctx;
    if (t.length < 2 || !on.length) { squareMessage(P, sq, "no output yet"); squareFrame(P, sq); return; }
    const persist = num("li-persist", 10), fade = $("li-fade").value, tNow = t[t.length - 1];
    const t0 = persist > 0 ? tNow - persist : -Infinity;
    let r = 0;
    for (let i = 0; i < t.length; i++) {
        if (t[i] < t0) continue;
        for (const j of on) r = Math.max(r, Math.abs(v[i][2 * j]), Math.abs(v[i][2 * j + 1]));
    }''',
    '''    const P = polar, nh = chart.n, on = enabled();
    const sq = square(P), c = P.ctx;
    if (nh < 2 || !on.length) { squareMessage(P, sq, "no output yet"); squareFrame(P, sq); return; }
    const persist = num("li-persist", 10), fade = $("li-fade").value, tNow = histT(nh - 1);
    const i0 = persist > 0 ? histFirstAt(tNow - persist) : 0;
    let r = 0;
    for (let i = i0; i < nh; i++)
        for (const j of on) r = Math.max(r, Math.abs(histV(i, 2 * j)), Math.abs(histV(i, 2 * j + 1)));''')
rep('''        let band = -1, px0 = 0, py0 = 0, have = false;
        for (let i = 0; i < t.length; i++) {
            if (t[i] < t0) continue;
            const px = X(v[i][2 * j]), py = Y(v[i][2 * j + 1]);
            const b = Math.min(FADE_STEPS - 1, Math.floor(trailAlpha(tNow - t[i], persist, fade) * FADE_STEPS));
            const joined = have && t[i] - t[i - 1] <= gap;''',
    '''        let band = -1, px0 = 0, py0 = 0, have = false, tp = 0;
        for (let i = i0; i < nh; i++) {
            const ti = histT(i), px = X(histV(i, 2 * j)), py = Y(histV(i, 2 * j + 1));
            const b = Math.min(FADE_STEPS - 1, Math.floor(trailAlpha(tNow - ti, persist, fade) * FADE_STEPS));
            const joined = have && ti - tp <= gap;
            tp = ti;''')
rep('''        const last = v[v.length - 1];
        c.fillStyle = c.strokeStyle;
        c.beginPath(); c.arc(X(last[2 * j]), Y(last[2 * j + 1]), 3, 0, 2 * Math.PI); c.fill();''',
    '''        c.fillStyle = c.strokeStyle;
        c.beginPath(); c.arc(X(histV(nh - 1, 2 * j)), Y(histV(nh - 1, 2 * j + 1)), 3, 0, 2 * Math.PI); c.fill();''')

rep('''    chart.t = [];
    chart.v = [];
    stripAuto = polarAuto = null;  // the axes start afresh with the new history''',
    '''    histClear();
    stripAuto = polarAuto = null;  // the axes start afresh with the new history''')

open(path, "w", encoding="utf-8", newline="").write(s)
print("patched", path)
