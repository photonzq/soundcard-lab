"""fra.js, drawResponse, for the measurement history (interfaces.md, Section 30.6): the magnitude, phase and group-delay
plots draw every measurement shown in its own colour (H2 dashed beside H1 with a reference input), or each relative to
the reference (Difference, Ratio); the other plots keep the measurement picked last with their own colours; the x span
is the union of the measurements shown; the overlay of the old stored response goes; the readout names each
measurement by its run when several are shown. Three stretches are replaced, each found by its first and last line.
Usage: python fra_history_draw.py <repository root>
"""
import sys
from pathlib import Path

JS = Path(sys.argv[1]) / "frontend/web/fra.js"

SERIES_FROM = "        const rowIndices = distortion ? item.rows.filter(r => r < rows.length) : item.rows.slice(0, dual ? 2 : 1);\n"
SERIES_TO = "        const [homeMin, homeMax] = freqSpan(result, swept);\n"
SERIES_NEW = r"""        // The series to draw, each {f, v, colour, dash, hollow, label, swept}. The magnitude, the phase and the group
        // delay draw every measurement shown in the history (Section 30.6), in its colour, H2 dashed beside H1, the one
        // picked last on top; with a reference and Relative to Ref on Difference or Ratio, each measurement's H1
        // relative to the reference instead (the group delay of the phase difference). The other plots draw the
        // measurement picked last, in their own colours.
        const multi = item.id === "magnitude" || phase || delay;
        const mode = compareMode();
        const relative = multi && mode !== "off";
        const curve = relative ? refCurve() : null;
        const last = FraHistory.last();
        const entries = multi ? FraHistory.shown().filter(e => e !== last).concat(last ? [last] : []) : [];
        const several = entries.length > 1;
        let series;
        if (multi) {
            series = entries.flatMap(entry => {
                const r = entry.result, f = r.rows[0], rSwept = r.method === "impulse";
                const colour = cssVar(historyColourVar(entry.id)), tag = several ? "#" + r.run + " " : "";
                if (relative) {
                    const rel = relativeTo(r, curve);
                    let v;
                    if (phase) v = rel.deg;
                    else if (delay) {
                        v = groupDelay(f, rel.deg);
                        if (smooth > 0) v = smoothFractionalOctaveLinear(f, v, smooth);
                    } else {
                        v = smooth > 0 ? smoothFractionalOctave(f, rel.db, smooth) : rel.db;
                        if (mode === "ratio") v = v.map(x => (Number.isFinite(x) ? 10 ** (x / 20) : null));
                    }
                    return [{f, v, colour, dash: false, hollow: false, label: tag, swept: rSwept}];
                }
                const rDual = r.reference >= 0 && !rSwept, sc = gainScale(r);
                const anchorR = r.normalized ? f.indexOf(1000) : -1;
                return item.rows.slice(0, rDual ? 2 : 1).map((row, i) => {
                    let v;
                    if (delay) {  // seconds, from the phase (fra_math.js); smoothed as the magnitude is
                        v = groupDelay(f, r.rows[row]);
                        if (smooth > 0) v = smoothFractionalOctaveLinear(f, v, smooth);
                    } else if (phase && !wrapped) {
                        v = i === 0 && r.unwrapped_phase_deg ? r.unwrapped_phase_deg : unwrapPhase(r.rows[row], anchorR);
                    } else if (phase) {
                        v = r.rows[row];
                    } else {
                        // a constant in dB commutes with the smoothing, a weighted mean of powers, so it may come first;
                        // the linear scale converts after the smoothing, which works in dB
                        const values = sc.db !== 0 ? r.rows[row].map(x => (Number.isFinite(x) ? x + sc.db : x)) : r.rows[row];
                        v = smooth > 0 ? smoothFractionalOctave(f, values, smooth) : values;
                        if (linear) v = v.map(shownMag);
                    }
                    return {f, v, colour, dash: i === 1, hollow: i === 1,
                            label: tag + (rDual ? "H" + (i + 1) + " " : ""), swept: rSwept};
                });
            });
        } else {
            const rowIndices = distortion ? item.rows.filter(r => r < rows.length) : item.rows.slice(0, dual ? 2 : 1);
            series = rowIndices.map((row, i) => ({
                f: frequencies, v: item.id === "snr" ? snrValues(result) ?? [] : rows[row],
                colour: cssVar(TRACES[i]), dash: !distortion && i === 1, hollow: i === 1, swept,
                label: item.labels ? item.labels[i] : (dual && rowIndices.length > 1 ? "H" + (i + 1) + " " : ""),
            }));
        }
        if (phase) item.unit = relative ? "° re Ref" : "°";
        else if (item.id === "magnitude" && relative) item.unit = mode === "ratio" ? "× Ref" : "dB re Ref";
        const linearMag = linear && item.id === "magnitude" && !relative;
        const limited = item.id === "magnitude" && !relative && !!limits;  // limit lines on the magnitude
        let yScale = 1;  // the y axis's unit in its base unit: the group delay's ms or µs in seconds
        if (delay) {
            const largest = series.reduce((a, s) => s.v.reduce((b, v) => (Number.isFinite(v) ? Math.max(b, Math.abs(v)) : b), a), 0);
            const timeAxis = Engineering.time(largest || 1e-6);
            item.unit = timeAxis.unit;
            yScale = timeAxis.scale;
            for (const s of series) s.v = s.v.map(v => (Number.isFinite(v) ? v / timeAxis.scale : null));
        }
        // a sweep's 2nd harmonic's noise floor (Eq. 172), drawn dashed with the harmonics and inside the plot's range
        const noise = distortion && swept ? src.rows[11] : null;
        // the frequencies of every measurement shown, so that the stacked plots share them (Section 9.8)
        const spans = FraHistory.shown().map(e => e.result).concat([result]).map(r => freqSpan(r, r.method === "impulse"));
        const spanLo = Math.min(...spans.map(s => s[0])), spanHi = Math.max(...spans.map(s => s[1]));
        const limitValues = limited ? limits.f.flatMap((fr, k) => (fr >= spanLo && fr <= spanHi ?
            [limits.upper[k], limits.lower[k]] : [])).map(v => (v === null ? v : shownMag(v))) : [];
        const values = series.flatMap(s => s.v).concat(noise || []).concat(limitValues).filter(Number.isFinite);
        if (distortion && swept && !series.some(s => s.v.some(Number.isFinite))) {
            p.frame("Hz", item.unit);
            p.message(src.message || "No harmonics read in this band");
            putText(item.readout, "");
            put(item.readout, "title", "");
            continue;
        }
        const [homeMin, homeMax] = [spanLo, spanHi];
"""

DRAW_FROM = "        if (ref) {  // the stored response, dotted under the response\n"
DRAW_TO = "        if (noise) {\n"
DRAW_NEW = r"""        if (limited) drawLimits(p, xpos, ypos, fMin, fMax, shownMag);
        for (const s of series) {
            c.strokeStyle = c.fillStyle = s.colour;
            c.lineWidth = 1.5;
            c.setLineDash(s.dash ? [5, 4] : []);
            c.beginPath();
            let previous = null;
            let previousX = 0;
            for (const [n, value] of s.v.entries()) {
                if (!Number.isFinite(value)) {
                    previous = null;
                    continue;
                }
                const x = p.m.l + xpos(s.f[n]), y = p.m.t + ypos(value);
                const jump = value - previous;
                if (previous === null) {
                    c.moveTo(x, y);
                } else {
                    if (wrapped && Math.abs(jump) > 180) {
                        const edge = jump > 0 ? -180 : 180;
                        const step = jump + 2 * edge;
                        const fraction = step === 0 ? 0.5 : (edge - previous) / step;
                        const crossing = previousX + fraction * (x - previousX);
                        c.lineTo(crossing, p.m.t + ypos(edge));
                        c.moveTo(crossing, p.m.t + ypos(-edge));
                    }
                    c.lineTo(x, y);
                }
                previous = value;
                previousX = x;
            }
            c.stroke();
            c.setLineDash([]);
            if (s.swept) continue;
            for (const [n, value] of s.v.entries()) {
                if (!Number.isFinite(value)) continue;
                c.beginPath();
                c.arc(p.m.l + xpos(s.f[n]), p.m.t + ypos(value), s.hollow ? 3.5 : 2.7, 0, 2 * Math.PI);
                if (s.hollow) c.stroke();
                else c.fill();
            }
        }
"""

READ_FROM = "            const val = traces.map((trace, i) => {\n"
READ_TO = "            if (ref) val.push(\"stored \" + fnum(Number.isFinite(ref[at]) ? ref[at] : null, 4, dec, true));\n"
READ_NEW = r"""            // each series at the frequency nearest the cursor's, on its own frequencies
            const val = series.map(s => {
                const k = s.f === frequencies ? at : nearestIndex(s.f, frequencies[at]);
                const value = s.v[k];
                return s.label + fnum(Number.isFinite(value) ? value : null, 4, dec, true);
            });
            if (noise) val.push("noise " + fnum(Number.isFinite(noise[at]) ? noise[at] : null, 4, 2, true));
"""


def cut(t, a, b, new, keep_end):
    i = t.index(a)
    j = t.index(b, i)
    assert t.count(a) == 1, a[:50]
    end = j if keep_end else j + len(b)
    return t[:i] + new + t[end:]


def main():
    raw = JS.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    assert "const multi = item.id === \"magnitude\"" not in t, "done already"
    t = cut(t, SERIES_FROM, SERIES_TO, SERIES_NEW, keep_end=False)
    # the old trace building between the multi block's end and the series: the lines after SERIES_FROM up to SERIES_TO
    t = cut(t, DRAW_FROM, DRAW_TO, DRAW_NEW, keep_end=True)
    t = cut(t, READ_FROM, READ_TO, READ_NEW, keep_end=False)
    JS.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("done: drawResponse draws the history's measurements")


if __name__ == "__main__":
    main()
