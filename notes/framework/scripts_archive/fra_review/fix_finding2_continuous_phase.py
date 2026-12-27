"""Finding 2 of fra_impulse_review.md: the page's group delay wrapped every step of the phase, and was given the wrapped
row although the gateway sends the phase unwrapped on its dense grid, so a phase step over 180 degrees between two
points of the reduced grid lost a turn (a delay of 10 ms read -3.13 ms near 20 kHz). The relative phase was wrapped to
+-180 before its delay, and the loop margins followed the shortest arc between points, which can miss crossings.
groupDelay and loopMargins gain a continuous mode, which takes the phase as given between neighbouring finite points
(a missing point breaks the segment) and, for the margins, finds every critical phase plus a whole number of turns that
the phase passes. The page uses it for rows that are continuous: the gateway's unwrapped row of an impulse result and
what the page derives from it, and the difference of two such rows for the relative delay; legacy stored entries and
stepped results keep the wrapped path. Edits fra_math.js, fra.js and fra_math_check.js.
Usage: python fix_finding2_continuous_phase.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: {n} matches for {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, len(pairs), "edits")


edit("frontend/web/fra_math.js", [
    ("// The group delay tau_g = -(1/360) dphi/df in seconds, phi in degrees and f in hertz, at every point where the point\n"
     "// and a neighbour are finite: the central difference over both neighbours where both are finite, else the one-sided\n"
     "// difference. Each step of the phase is taken as the wrapped difference, so a wrapped or an unwrapped phase gives the\n"
     "// same delay as long as the phase moves by less than 180 degrees between neighbouring points.\n"
     "function groupDelay(freqs, phaseDeg) {\n",
     "// The group delay tau_g = -(1/360) dphi/df in seconds, phi in degrees and f in hertz, at every point where the point\n"
     "// and a neighbour are finite: the central difference over both neighbours where both are finite, else the one-sided\n"
     "// difference. By default each step of the phase is taken as the wrapped difference, so a wrapped or an unwrapped\n"
     "// phase gives the same delay as long as the phase moves by less than 180 degrees between neighbouring points. With\n"
     "// `continuous` the phase is taken as given, a phase unwrapped on a denser grid (the gateway's unwrapped row): a\n"
     "// step of more than half a turn between two points of the reduced grid then keeps its turns, where the wrapped\n"
     "// difference would lose them; a missing point still breaks the segment (fra_impulse_review.md, finding 2).\n"
     "function groupDelay(freqs, phaseDeg, continuous = false) {\n"),
    ("        let dphi = 0;  // the phase from a to b, step by step\n"
     "        for (let k = a; k < b; ++k) dphi += wrap180(phaseDeg[k + 1] - phaseDeg[k]);\n",
     "        let dphi = 0;  // the phase from a to b, step by step\n"
     "        for (let k = a; k < b; ++k) {\n"
     "            const step = phaseDeg[k + 1] - phaseDeg[k];\n"
     "            dphi += continuous ? step : wrap180(step);\n"
     "        }\n"),
    ("// phase step. The smallest of each margin is returned as phase and gain, null where the response has no crossing.\n"
     "function loopMargins(freqs, magDb, phaseDeg, criticalDeg) {\n",
     "// phase step. The smallest of each margin is returned as phase and gain, null where the response has no crossing.\n"
     "// With `continuous` the phase is taken as given between neighbouring points (an unwrapped phase), and every critical\n"
     "// phase plus a whole number of turns that it passes is a phase crossover; by default the phase follows the shortest\n"
     "// arc, which misses a crossing when the phase moves by more than half a turn between points (fra_impulse_review.md,\n"
     "// finding 2).\n"
     "function loopMargins(freqs, magDb, phaseDeg, criticalDeg, continuous = false) {\n"),
    ("        // Follow the shortest arc from da to db. Both endpoints must stay on that same branch\n"
     "        // when testing for a zero crossing. A phase step beyond half a turn can hide a crossing.\n"
     "        const step = wrap180(phaseDeg[i + 1] - phaseDeg[i]);\n"
     "        const da = wrap180(phaseDeg[i] - criticalDeg), db = da + step;\n"
     "        if ((ma > 0 && mb <= 0) || (ma < 0 && mb >= 0)) {\n"
     "            const t = ma / (ma - mb);\n"
     "            gainCross.push({freq: 10 ** (la + t * (lb - la)), margin: wrap180(da + t * step)});\n"
     "        }\n"
     "        if ((da > 0 && db <= 0) || (da < 0 && db >= 0)) {\n"
     "            const t = da / (da - db);\n"
     "            phaseCross.push({freq: 10 ** (la + t * (lb - la)), margin: -(ma + t * (mb - ma))});\n"
     "        }\n",
     "        // the phase step: as given for a continuous phase, else the shortest arc from one point to the next\n"
     "        const step = continuous ? phaseDeg[i + 1] - phaseDeg[i] : wrap180(phaseDeg[i + 1] - phaseDeg[i]);\n"
     "        const da = wrap180(phaseDeg[i] - criticalDeg), db = da + step;\n"
     "        if ((ma > 0 && mb <= 0) || (ma < 0 && mb >= 0)) {\n"
     "            const t = ma / (ma - mb);\n"
     "            gainCross.push({freq: 10 ** (la + t * (lb - la)), margin: wrap180(da + t * step)});\n"
     "        }\n"
     "        // every critical phase plus a whole number of turns between da and db (only k = 0 can lie there for a step\n"
     "        // of the shortest arc)\n"
     "        for (let k = Math.ceil((Math.min(da, db) - 180) / 360); 360 * k - 180 <= Math.max(da, db) + 180; ++k) {\n"
     "            const ca = da - 360 * k, cb = db - 360 * k;\n"
     "            if ((ca > 0 && cb <= 0) || (ca < 0 && cb >= 0)) {\n"
     "                const t = ca / (ca - cb);\n"
     "                phaseCross.push({freq: 10 ** (la + t * (lb - la)), margin: -(ma + t * (mb - ma))});\n"
     "            }\n"
     "        }\n"),
])

edit("frontend/web/fra.js", [
    # the margins: the unwrapped row of a result that has one
    ("    const rows = result.rows, db = marginsShift();\n"
     "    return loopMargins(rows[0], rows[1].map(v => (v === null ? v : v + db)), rows[2], Number(setting));\n",
     "    const rows = result.rows, db = marginsShift();\n"
     "    // a continuous phase where the result has one, so that a crossing between two points is not missed (finding 2)\n"
     "    const cont = continuousPhase(result);\n"
     "    return loopMargins(rows[0], rows[1].map(v => (v === null ? v : v + db)), cont || rows[2], Number(setting), !!cont);\n"),
    # curveOf records whether the reference's phase is continuous
    ("    return {f: order.map(n => f[n]), db: order.map(n => num(r.rows[1][n])), deg: order.map(n => num(deg[n])),\n"
     "            snr: Array.isArray(snr) ? order.map(n => num(snr[n])) : null};\n"
     "}\n",
     "    return {f: order.map(n => f[n]), db: order.map(n => num(r.rows[1][n])), deg: order.map(n => num(deg[n])),\n"
     "            snr: Array.isArray(snr) ? order.map(n => num(snr[n])) : null, continuous: !!continuousPhase(r)};\n"
     "}\n\n"
     "// A result's phase unwrapped on the gateway's dense grid (an impulse result's unwrapped row, or what the page derived\n"
     "// from one), or null: a stepped result's phase is known only at its points, and an entry kept from the old Store may\n"
     "// hold a wrapped phase in that field. The group delay and the margins take a continuous phase as it is\n"
     "// (fra_impulse_review.md, finding 2).\n"
     "function continuousPhase(r) {\n"
     "    return r && !r.stored_only && Array.isArray(r.unwrapped_phase_deg) ? r.unwrapped_phase_deg : null;\n"
     "}\n"),
    # relativeTo also returns the continuous difference
    ("    const dDeg = f.map((fr, n) => {\n"
     "        const s = interpLog(curve.f, curve.deg, fr);\n"
     "        return Number.isFinite(deg[n]) && s !== null ? wrap180(deg[n] - s) : null;\n"
     "    });\n"
     "    return {db, deg: dDeg};\n"
     "}\n",
     "    const dDeg = f.map((fr, n) => {\n"
     "        const s = interpLog(curve.f, curve.deg, fr);\n"
     "        return Number.isFinite(deg[n]) && s !== null ? wrap180(deg[n] - s) : null;\n"
     "    });\n"
     "    // for the group delay of the difference: the difference itself, not wrapped, when both phases are continuous\n"
     "    // (finding 2); null otherwise, and the delay then takes the wrapped difference as before\n"
     "    const degCont = continuousPhase(r) && curve.continuous ? f.map((fr, n) => {\n"
     "        const s = interpLog(curve.f, curve.deg, fr);\n"
     "        return Number.isFinite(deg[n]) && s !== null ? deg[n] - s : null;\n"
     "    }) : null;\n"
     "    return {db, deg: dDeg, degCont};\n"
     "}\n"),
    ("                    else if (delay) {\n"
     "                        v = groupDelay(f, rel.deg);\n",
     "                    else if (delay) {\n"
     "                        v = rel.degCont ? groupDelay(f, rel.degCont, true) : groupDelay(f, rel.deg);\n"),
    ("                    if (delay) {  // seconds, from the phase (fra_math.js); smoothed as the magnitude is\n"
     "                        // This uses the wrapped row even for an impulse. The gateway's dense-grid unwrapping\n"
     "                        // survives in unwrapped_phase_deg below, but groupDelay wraps each difference again.\n"
     "                        v = groupDelay(f, r.rows[row]);\n",
     "                    if (delay) {  // seconds, from the phase (fra_math.js); smoothed as the magnitude is\n"
     "                        // H1 from the phase the gateway unwrapped on its dense grid, taken as it is, so that a step\n"
     "                        // of more than half a turn between displayed points keeps its turns (finding 2)\n"
     "                        const cont = i === 0 ? continuousPhase(r) : null;\n"
     "                        v = cont ? groupDelay(f, cont, true) : groupDelay(f, r.rows[row]);\n"),
])

CHECK = r'''
console.log("4b. Turns between points (fra_impulse_review.md, finding 2): a delay of 10 ms at the last two points of the" +
    " reduced grid from 20 Hz to 20 kHz, bins 13601 and 13653 of a 32768-point FFT at 48 kHz, 76.17 Hz apart");
{
    const df = 48000 / 32768, tau = 0.010;
    const f = [13601 * df, 13653 * df];
    const phase = f.map(x => -360 * x * tau);  // continuous, as the gateway unwraps it
    const cont = groupDelay(f, phase, true);
    check("the continuous phase: the delay at the last point (s), exactly 10 ms", cont[1], tau, 1e-12);
    const wrapped = groupDelay(f, phase);
    check("the wrapped differences lose a turn there (s), -85.78 / (360 x 76.17) = -3.128 ms, as the review computes",
        wrapped[1], -85.78125 / (360 * 76.171875), 1e-9);
    const gap = groupDelay([f[0], (f[0] + f[1]) / 2, f[1]], [phase[0], null, phase[1]], true);
    check("a missing point breaks the segment: no delay at the points beside it (1 = none)",
        gap[0] === null && gap[2] === null ? 1 : 0, 1, 0);
    // margins: from 1 to 3 kHz the gain falls from +5 to -5 dB and the phase from -170 to -620 degrees, passing -180 and
    // -540: two phase crossovers, where the shortest arc (a step of -90 degrees) sees one
    const ff = [1000, 3000], mag = [5, -5], ph = [-170, -620];
    check("margins on the continuous phase: both phase crossovers (-180 and -540 degrees)",
        loopMargins(ff, mag, ph, -180, true).phaseCrossings.length, 2, 0);
    check("margins on the shortest arc: one, as before", loopMargins(ff, mag, ph, -180).phaseCrossings.length, 1, 0);
}
'''

edit("frontend/checks/fra_math_check.js", [
    ('console.log("2. A first-order low-pass at 1 kHz:',
     CHECK.lstrip("\n") + '\nconsole.log("2. A first-order low-pass at 1 kHz:'),
])
