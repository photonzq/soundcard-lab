// The FRA page's reader of a response from a file (framework_plan.md, Section 169; interfaces.md, Section 30.6): an
// FRD file, this page's own CSV files (Save and Save norm.), or any CSV or text file of two or three columns, read into
// the frequencies, the gain in dB and the phase in degrees of one response, which fra.js adds to the measurement
// history as an entry of its own. Without a phase in the file, fra.js asks the gateway for the minimum phase of the
// gain (action min_phase) before it adds the entry.
//
// The layouts read (the user's choice, option A, with the layouts documented: the Measurements panel's information and
// interfaces.md, Section 30.6):
//   - a line per frequency, the fields separated by commas or semicolons (an empty field a value missing) or else by
//     spaces and tabs; a decimal point (a comma between two digits on a line whose fields are separated by spaces or
//     tabs is a decimal comma, refused rather than read as two numbers); a UTF-8 byte-order mark left out;
//   - a line that starts with #, * or ; is a comment, an empty line is skipped;
//   - the first other line that does not start with a number is a header: one that names frequency_hz picks the
//     columns by name (this page's CSV: gain_db, relative_gain_db, h1_db or gain_db_re_ref for the gain;
//     phase_deg, relative_phase_deg, h1_phase_deg or phase_deg_re_ref for the phase; snr_db where it is there), any
//     other header is skipped; without one named so, the columns are the frequency in Hz, the gain in dB and, where
//     there is a third, the phase in degrees (an FRD file's frequency, dB and phase);
//   - a point needs a frequency above 0 Hz and a gain; a point whose gain is missing (an empty field, NaN) is left out,
//     as is one whose phase is missing while other points have one; the points are sorted by frequency, a frequency
//     repeated kept once (its first line); 2 to 200 000 points.
// The gain is taken as a gain in dB, as written (the user's choice, F1): an SPL file's dB SPL becomes a gain of so
// many dB. The phase is unwrapped along the sorted frequencies.
"use strict";
const FraImport = (() => {
    const MAX_POINTS = 200000;
    const GAIN = ["gain_db", "relative_gain_db", "h1_db", "gain_db_re_ref"];
    const PHASE = ["phase_deg", "relative_phase_deg", "h1_phase_deg", "phase_deg_re_ref"];
    const NUMBER = /^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$/;
    const MISSING = /^([+-]?(nan|inf|infinity)|null|-)?$/i;

    // A field as a number: NaN for a value missing (empty, NaN, inf, null, -), undefined for text that is no number.
    function value(cell) {
        const s = cell.trim();
        if (NUMBER.test(s)) return parseFloat(s);
        return MISSING.test(s) ? NaN : undefined;
    }
    // A line's fields: by semicolons where it has one, else by commas where it has one (an empty field a value
    // missing), else by spaces and tabs.
    function fieldsOf(line) {
        const t = line.trim();
        if (t.includes(";")) return t.split(";").map(c => c.trim());
        if (t.includes(",")) return t.split(",").map(c => c.trim());
        return t.split(/\s+/);
    }
    // A decimal comma: a comma between two digits on a line separated by semicolons, or on one whose numbers are
    // separated by spaces or tabs.
    const decimalComma = t => /\d,\d/.test(t) && (t.includes(";") || /\d\s+[+-]?\.?\d/.test(t));
    const startsWithNumber = line => /^\s*[+-]?(\d|\.\d)/.test(line);

    // The text of a file read into {ok: true, f, db, deg (null without a phase), snr (null without one), format,
    // skipped (points left out)} or {ok: false, error}; name: the file's name, whose extension .frd names the format.
    function parse(text, name = "") {
        const lines = String(text).replace(/^\uFEFF/, "").split(/\r\n|\n|\r/);
        let cols = null, format = /\.frd$/i.test(name) ? "FRD" : "text";
        const pts = [];
        let skipped = 0, phased = 0, columns = 0;
        for (let k = 0; k < lines.length; k++) {
            const line = lines[k], at = `line ${k + 1}`;
            const t = line.trim();
            if (!t || /^[#*;]/.test(t)) continue;
            if (!startsWithNumber(t)) {
                if (cols === null && pts.length === 0) {
                    const names = fieldsOf(t).map(c => c.replace(/^"|"$/g, "").toLowerCase());
                    const fi = names.indexOf("frequency_hz");
                    const gi = names.findIndex(n => GAIN.includes(n));
                    if (fi >= 0 && gi >= 0) {
                        cols = {f: fi, db: gi, deg: names.findIndex(n => PHASE.includes(n)),
                                snr: names.indexOf("snr_db")};
                        format = "this page's CSV";
                    } else cols = false;  // a header of other names: skipped, the columns by position
                }
                continue;
            }
            if (decimalComma(t))
                return {ok: false, error: `${at} writes a decimal comma: the reader takes a decimal point`};
            const cells = fieldsOf(t);
            const c = cols || {f: 0, db: 1, deg: cells.length >= 3 ? 2 : -1, snr: -1};
            if (!cols) {
                columns = Math.max(columns, cells.length);
                if (cells.length < 2) return {ok: false, error: `${at} holds a frequency but no gain`};
            }
            // the columns read, and only those: a field beyond them (this page's calibration, say) may be text
            const read = {};
            for (const key of ["f", "db", "deg", "snr"]) {
                const i = c[key];
                const v = i >= 0 && i < cells.length ? value(cells[i]) : NaN;
                if (v === undefined) return {ok: false, error: `${at} holds text where a number belongs (field ${i + 1})`};
                read[key] = v;
            }
            const {f, db, deg, snr} = read;
            if (!Number.isFinite(f) || f <= 0) return {ok: false, error: `${at} has a frequency that is not above 0 Hz`};
            if (!Number.isFinite(db)) { skipped++; continue; }
            if (Number.isFinite(deg)) phased++;
            pts.push({f, db, deg, snr});
            if (pts.length > MAX_POINTS) return {ok: false, error: `the file holds more than ${MAX_POINTS} points`};
        }
        // a phase for every point or for none: where some points have one, those without are left out
        const kept = phased ? pts.filter(p => Number.isFinite(p.deg)) : pts;
        skipped += pts.length - kept.length;
        kept.sort((a, b) => a.f - b.f);
        const out = [];
        for (const p of kept) if (!out.length || p.f > out[out.length - 1].f) out.push(p);
        skipped += kept.length - out.length;
        if (out.length < 2)
            return {ok: false, error: "the file holds fewer than two points of a frequency and a gain"};
        if (!cols && columns > 3 && format === "text") format = "text, the first three columns";
        let deg = null;
        if (phased) {  // unwrapped along the sorted frequencies
            deg = [];
            let offset = 0;
            for (let n = 0; n < out.length; n++) {
                if (n) {
                    const jump = out[n].deg - out[n - 1].deg;
                    if (jump > 180) offset -= 360 * Math.round(jump / 360);
                    else if (jump < -180) offset += 360 * Math.round(-jump / 360);
                }
                deg.push(out[n].deg + offset);
            }
        }
        const snr = out.some(p => Number.isFinite(p.snr)) ? out.map(p => (Number.isFinite(p.snr) ? p.snr : null)) : null;
        return {ok: true, f: out.map(p => p.f), db: out.map(p => p.db), deg, snr, format, skipped};
    }

    // The history entry's result of a file read (parse) with its phase deg (the file's, or the minimum phase the
    // gateway computed, minPhase true): drawn as a line like a swept run (method impulse, as the old Store's entry of
    // a swept run; the user's choice, F2), marked stored_only (only the gain and phase of H1: no impulse, harmonics or
    // coherence) and imported (the file's name, its format, whether the phase is the minimum phase, its points and the
    // points left out); run 0, no engine's run. Its SNR where the file has one (this page's CSV with snr_db), else none:
    // the curve fit then weighs the points relatively (the user's choice: a missing SNR is ignored quietly).
    function result(p, name, deg, minPhase) {
        const f = p.f;
        return {
            type: "fra_result", run: 0, method: "impulse", output: 0, response: 0, reference: -1, normalized: false,
            stored_only: true,
            imported: {name, format: p.format, min_phase: !!minPhase, points: f.length, skipped: p.skipped},
            rows: [f.slice(), p.db.slice(), deg.slice()], unwrapped_phase_deg: deg.slice(),
            low_hz: f[0], high_hz: f[f.length - 1],
            ...(p.snr ? {snr_db: p.snr.slice()} : {}),
        };
    }

    return {parse, result, MAX_POINTS};
})();
if (typeof module !== "undefined") module.exports = FraImport;
