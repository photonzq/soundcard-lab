// The FRA page's measurement and the curve fit's table, written as a MATLAB script or a Python script for the
// control-system tools (framework_plan.md, Sections 113 and 116; interfaces.md, Section 13.9). Pure functions, checked by
// frontend/checks/fra_export_check.js; the page (fra.js) gathers what they write and saves the text.
//
//   FraExport.matlab(x), FraExport.python(x): the script's text for
//     x = {name: the file's stem, a valid name in both languages, as fra_5_fit;
//          head: comment lines (the measurement, how its data were taken, the model's source), written: their time;
//          f: frequencies (Hz), re, im: H at each, null where it has none, snr: each point's SNR (dB) or null;
//          model: null, or a table {gain, delay, poles, zeros, pole_fixed, zero_fixed, region} with the roots
//          [re, im] in Hz, a complex pair listed once by its upper member (fra_fit.js), and region [lo, hi] in Hz, the
//          band it was fitted over, where the table has one}
//   FraExport.roots(list, marks): a table's roots with each pair listed twice, and their fixed marks
//   FraExport.rad(table): the model in rad/s, {z, p, k} (Section 113.1)
//
// The model is Eq. 449 of the plan, roots in hertz, H(f) = K prod(jf - z_hz) / prod(jf - p_hz) exp(-j 2 pi f T); with
// s = j w, w = 2 pi f, each factor (jf - r) is (s - 2 pi r) / (2 pi), so z = 2 pi z_hz, p = 2 pi p_hz and
// k = K (2 pi)^(P - Z), P and Z the numbers of poles and zeros with each pair counted twice. Each number is written as
// the shortest text that reads back as the same double (JavaScript's String), which MATLAB and Python both read
// exactly. The scripts are ASCII: the page's words with signs such as chi or degree are spelt out.
"use strict";

const FraExport = (() => {
    const TWO_PI = 2 * Math.PI;

    // a double as text, NaN for a missing value (each language's name for it given by `nan`)
    const num = (v, nan) => (v === null || v === undefined || !Number.isFinite(v) ? nan : String(v));

    // the page's words in ASCII, for comment lines
    function ascii(text) {
        const map = {"\u03c7": "chi", "\u00b2": "2", "\u03bd": "nu", "\u2212": "-", "\u00b1": "+-", "\u00b0": " deg",
                     "\u00b7": ";", "\u2032": "'", "\u00b5": "u", "\u03bc": "u", "\u2026": "...", "\u2013": "-",
                     "\u2014": "-", "\u2018": "'", "\u2019": "'", "\u201c": "\"", "\u201d": "\"", "\u00d7": "x",
                     "\u2009": " ", "\u00a0": " ", "\u2080": "0", "\u2081": "1", "\u2082": "2", "\u03c6": "phi",
                     "\u2264": "<=", "\u2265": ">="};
        return String(text).replace(/[^\x20-\x7e]/g, c => (c in map ? map[c] : "?"));
    }

    // a table's roots, [re, im] in Hz with a pair listed once (im > 0), with each pair as its two conjugates, and
    // the fixed marks with them: {re, im, fixed}
    function roots(list, marks) {
        const re = [], im = [], fixed = [];
        (list || []).forEach(([a, b], i) => {
            const m = !!(marks && marks[i]);
            if (b) {
                re.push(a, a);
                im.push(b, -b);
                fixed.push(m, m);
            } else {
                re.push(a);
                im.push(0);
                fixed.push(m);
            }
        });
        return {re, im, fixed};
    }

    // the model in rad/s (Section 113.1): z and p as {re, im}, k = K (2 pi)^(P - Z)
    function rad(t) {
        const z = roots(t.zeros), p = roots(t.poles);
        const scale = r => ({re: r.re.map(v => v * TWO_PI), im: r.im.map(v => v * TWO_PI)});
        return {z: scale(z), p: scale(p), k: t.gain * TWO_PI ** (p.re.length - z.re.length)};
    }

    // ---- MATLAB ----

    // a column vector of numbers, one to a line
    function mColumn(values) {
        if (!values.length) return "zeros(0, 1)";
        return "[\n" + values.map(v => "    " + num(v, "NaN")).join("\n") + "\n]";
    }
    // a column of complex roots from their real and imaginary parts
    function mRoots(r) {
        if (!r.re.length) return "complex(zeros(0, 1), zeros(0, 1))";
        return `complex(${mColumn(r.re)}, ${mColumn(r.im)})`;
    }
    const mLogical = flags => (flags.length ? `logical([${flags.map(f => (f ? 1 : 0)).join("; ")}])` :
        "false(0, 1)");
    // the band a table was fitted over, [lo, hi] in Hz, or null where it has none
    const regionOf = m => (Array.isArray(m.region) && m.region.length === 2 &&
        m.region.every(v => Number.isFinite(v)) ? m.region : null);

    function matlab(x) {
        const out = [];
        const c = line => out.push("% " + ascii(line));
        c(`${x.name}: a measurement${x.model ? " and its curve fit of poles and zeros" : ""} from soundcardlab's FRA ` +
          "page, for MATLAB.");
        for (const line of x.head) c(line);
        for (const line of x.written || []) c(line);
        c("Run it as a script; it leaves its variables in the workspace.");
        out.push("");
        c("The measurement: frequencies (Hz), H as complex numbers (NaN where a point has no value) and each point's SNR");
        c("in dB (NaN where it has none).");
        out.push(`f_hz = ${mColumn(x.f)};`);
        out.push(`H = complex(${mColumn(x.re)}, ${mColumn(x.im)});`);
        out.push(`snr_db = ${x.snr ? mColumn(x.snr) : "nan(size(f_hz))"};`);
        if (x.model) {
            const z = roots(x.model.zeros, x.model.zero_fixed), p = roots(x.model.poles, x.model.pole_fixed);
            out.push("");
            c("The model, with the roots in hertz (each complex pair listed twice):");
            c("  H(f) = K_hz * prod(1j*f - z_hz) / prod(1j*f - p_hz) * exp(-1j*2*pi*f*T)");
            out.push(`z_hz = ${mRoots(z)};`);
            out.push(`p_hz = ${mRoots(p)};`);
            out.push(`z_fixed = ${mLogical(z.fixed)};  % the zeros entered as fixed`);
            out.push(`p_fixed = ${mLogical(p.fixed)};  % the poles entered as fixed`);
            out.push(`K_hz = ${num(x.model.gain, "NaN")};`);
            out.push(`T = ${num(x.model.delay || 0, "NaN")};  % the delay (s)`);
            const rm = regionOf(x.model);
            out.push(rm ? `region_hz = [${num(rm[0], "NaN")}, ${num(rm[1], "NaN")}];  % the band it was fitted over ` +
                "(Hz), where it holds" : "region_hz = [NaN, NaN];  % no band kept with this table");
            out.push("");
            c("The same model in rad/s, s = 1j*w with w = 2*pi*f: H(s) = k * prod(s - z) / prod(s - p) * exp(-s*T).");
            c("Each factor (1j*f - r) is (s - 2*pi*r)/(2*pi), so the roots scale by 2*pi and k = K_hz*(2*pi)^(P - Z).");
            out.push("z = 2*pi*z_hz;");
            out.push("p = 2*pi*p_hz;");
            out.push("k = K_hz*(2*pi)^(numel(p) - numel(z));");
            out.push("");
            c("The model's response at the measurement's frequencies, the delay applied as exp(-1j*w*T):");
            out.push("w = 2*pi*f_hz;");
            out.push("s = 1j*w;");
            out.push("H_model = k*prod(s - z.', 2)./prod(s - p.', 2).*exp(-1j*w*T);");
        }
        out.push("");
        c(x.model ? "With the Control System Toolbox: the model with its delay as InputDelay, and the measurement as" :
            "With the Control System Toolbox: the measurement as");
        c(x.model ? "frequency-response data; for example bode(meas, sys)." : "frequency-response data; for example bode(meas).");
        out.push("if ~isempty(which('frd'))");
        out.push("    ok = ~isnan(H);");
        out.push("    meas = frd(H(ok), f_hz(ok), 'FrequencyUnit', 'Hz');");
        if (x.model) {
            out.push("    if T >= 0");
            out.push("        sys = zpk(z, p, k, 'InputDelay', T);");
            out.push("    else");
            out.push("        % a negative T is an advance, which no causal model holds: sys leaves it out, H_model has it");
            out.push("        sys = zpk(z, p, k);");
            out.push("    end");
        }
        out.push("end");
        return out.join("\n") + "\n";
    }

    // ---- Python ----

    // a list of numbers, a few to a line
    function pList(values, per = 4, indent = "    ") {
        if (!values.length) return "[]";
        const rows = [];
        for (let i = 0; i < values.length; i += per)
            rows.push(indent + values.slice(i, i + per).map(v => num(v, "nan")).join(", ") + ",");
        return "[\n" + rows.join("\n") + "\n]";
    }
    function pRoots(r) {
        if (!r.re.length) return "np.zeros(0, dtype=complex)";
        return "np.array([\n" + r.re.map((a, i) => `    complex(${num(a, "nan")}, ${num(r.im[i], "nan")}),`).join("\n") +
            "\n])";
    }
    const pBools = flags => `np.array([${flags.map(f => (f ? "True" : "False")).join(", ")}], dtype=bool)`;

    function python(x) {
        const out = [];
        const c = line => out.push("# " + ascii(line));
        out.push(`"""${ascii(x.name)}: a measurement${x.model ? " and its curve fit of poles and zeros" : ""} from ` +
                 "soundcardlab's FRA page, for Python.");
        out.push("");
        for (const line of x.head) out.push(ascii(line));
        for (const line of x.written || []) out.push(ascii(line));
        out.push("Run it, or import it: it leaves its variables in the module.");
        out.push('"""');
        out.push("import numpy as np");
        out.push("");
        out.push('nan = float("nan")');
        out.push("");
        c("The measurement: frequencies (Hz), H as complex numbers (nan where a point has no value) and each point's SNR");
        c("in dB (nan where it has none).");
        out.push(`f_hz = np.array(${pList(x.f)})`);
        out.push(`H = np.array(${pList(x.re)}) + 1j * np.array(${pList(x.im)})`);
        out.push(`snr_db = ${x.snr ? `np.array(${pList(x.snr)})` : "np.full(f_hz.shape, nan)"}`);
        if (x.model) {
            const z = roots(x.model.zeros, x.model.zero_fixed), p = roots(x.model.poles, x.model.pole_fixed);
            out.push("");
            c("The model, with the roots in hertz (each complex pair listed twice):");
            c("  H(f) = K_hz * prod(1j*f - z_hz) / prod(1j*f - p_hz) * exp(-1j*2*pi*f*T)");
            out.push(`z_hz = ${pRoots(z)}`);
            out.push(`p_hz = ${pRoots(p)}`);
            out.push(`z_fixed = ${pBools(z.fixed)}  # the zeros entered as fixed`);
            out.push(`p_fixed = ${pBools(p.fixed)}  # the poles entered as fixed`);
            out.push(`K_hz = ${num(x.model.gain, "nan")}`);
            out.push(`T = ${num(x.model.delay || 0, "nan")}  # the delay (s)`);
            const rp = regionOf(x.model);
            out.push(rp ? `region_hz = (${num(rp[0], "nan")}, ${num(rp[1], "nan")})  # the band it was fitted over ` +
                "(Hz), where it holds" : "region_hz = (nan, nan)  # no band kept with this table");
            out.push("");
            c("The same model in rad/s, s = 1j*w with w = 2*pi*f: H(s) = k * prod(s - z) / prod(s - p) * exp(-s*T).");
            c("Each factor (1j*f - r) is (s - 2*pi*r)/(2*pi), so the roots scale by 2*pi and k = K_hz*(2*pi)**(P - Z).");
            out.push("z = 2 * np.pi * z_hz");
            out.push("p = 2 * np.pi * p_hz");
            out.push("k = K_hz * (2 * np.pi) ** (len(p) - len(z))");
            out.push("");
            c("The model's response at the measurement's frequencies, the delay applied as exp(-1j*w*T):");
            out.push("w = 2 * np.pi * f_hz");
            out.push("s = 1j * w");
            out.push("H_model = (k * np.prod(s[:, None] - z[None, :], axis=1) / np.prod(s[:, None] - p[None, :], axis=1)");
            out.push("           * np.exp(-1j * w * T))");
            out.push("");
            c("The model for the control-system packages: python-control's zpk where it is installed, else SciPy's");
            c("ZerosPolesGain. Neither holds a delay exactly: T stays a number beside the model, applied as above;");
            c("control.pade(T, n) gives a Pade approximant of order n where one is wanted and T is 0 or more; a");
            c("negative T is an advance, which no causal model holds.");
            out.push("try:");
            out.push("    import control");
            out.push("    model = control.zpk(z, p, k)");
            out.push("except (ImportError, AttributeError):");
            out.push("    from scipy import signal");
            out.push("    model = signal.ZerosPolesGain(z, p, k)");
        }
        out.push("");
        c("The measurement as frequency-response data, where python-control is installed (w in rad/s).");
        out.push("try:");
        out.push("    import control");
        out.push("    ok = ~np.isnan(H)");
        out.push("    meas = control.frd(H[ok], 2 * np.pi * f_hz[ok])");
        out.push("except ImportError:");
        out.push("    meas = None");
        return out.join("\n") + "\n";
    }

    return {matlab, python, roots, rad, ascii};
})();

if (typeof module !== "undefined" && module.exports) module.exports = FraExport;
