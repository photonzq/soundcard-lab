// Checks web/fra_export.js, the MATLAB and Python scripts of the FRA page's measurement and curve fit
// (framework_plan.md, Section 116; interfaces.md, Section 13.9):
// - the roots with each complex pair listed twice and their fixed marks, and the model in rad/s, k = K (2 pi)^(P - Z),
// - every number of both scripts read back as the double it was, NaN where a value is missing, the scripts in ASCII,
// - the Python script run: its data, its model in rad/s and its model's response, the delay applied, against
//   fra_fit.js's synthesis of Eq. 449 at the measurement's frequencies; and the model object it builds,
// - a measurement without a model and without an SNR, and a model without roots.
// With --write DIR the two scripts of the first case and the expected response (expected.json) go into DIR, for a
// run in MATLAB (notes/framework/scripts_archive/fra_export/fra_export_matlab_check.m).
//
// The Python script needs a Python with NumPy and SciPy: --python PATH, else $PYTHON, else the first of the system's
// names that imports both (python3 and python, and on Windows also the launcher's py -3; Windows' own "python" can be
// the Store's stand-in, which runs nothing). A Python given that cannot is a failure; with none found the scripts' runs
// are skipped and said so, the checks of their text stay.
//
//     node frontend/checks/fra_export_check.js [--python PATH] [--write DIR]
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const {execFileSync} = require("child_process");

const WEB = path.join(__dirname, "..", "web");
const FraExport = require(path.join(WEB, "fra_export.js"));
const FraFit = require(path.join(WEB, "fra_fit.js"));

const arg = name => { const i = process.argv.indexOf(name); return i > 0 ? process.argv[i + 1] : null; };
const failed = [];
// the Python to run the scripts with: [program, its first arguments], or null with the reason why none
function findPython() {
    const given = arg("--python") || process.env.PYTHON;
    const tries = given ? [[given]] : process.platform === "win32" ? [["python"], ["py", "-3"], ["python3"]] :
        [["python3"], ["python"]];
    for (const [exe, ...pre] of tries) {
        try {
            execFileSync(exe, [...pre, "-c", "import numpy, scipy.signal"], {stdio: "ignore", timeout: 120000});
            return {cmd: [exe, ...pre], given: !!given};
        } catch (_) { /* the next name */ }
    }
    return {cmd: null, given: !!given, tried: tries.map(x => x.join(" ")).join(", ")};
}
const PYTHON = findPython();
function check(name, value, reference, tolerance) {
    const err = Math.abs(value - reference), ok = err <= tolerance;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${value}, reference ${reference}, error ${err}, tolerance ${tolerance}`);
}
function checkText(name, value, reference) {
    const ok = value === reference;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value "${value}", reference "${reference}"`);
}

// a table of the dialog's form (roots [re, im] in Hz, a pair by its upper member) and a measurement with awkward numbers
const TABLE = {gain: 999590.0855005214, delay: 0.00025, poles: [[-19.978420841509518, 0], [-100.01721068039639, 994.8119114889112]],
               zeros: [[0.08339391803485867, 0]], pole_fixed: [true, false], zero_fixed: [false], region: [20, 20000]};
const F = [20, 1 / 3 * 100, 99.99999999999999, 1000, 1004.2, 12345.678901234567, 20000];
const H = FraFit.math.synth(TABLE, F);
const RE = H.re.map((v, i) => (i === 2 ? null : v * (1 + 1e-3 * Math.sin(i))));  // a point without a value
const IM = H.im.map((v, i) => (i === 2 ? null : v * (1 - 1e-3 * Math.cos(i))));
const SNR = [40, 41.5, null, 43.25, 1e-300, 5e300, -0];
const X = {name: "fra_5_fit", head: ["Measurement #5 (#5 stepped \u00b7 In 2 \u00b7 19:36): \u03c7\u00b2/\u03bd 0.829, \u221213.9 dB."],
           written: ["written: 2026-12-20T19:36:00.000-05:00", "written_unix: 1797813360.000"], f: F, re: RE, im: IM,
           snr: SNR, model: TABLE};

console.log("the roots and the model in rad/s");
{
    const p = FraExport.roots(TABLE.poles, TABLE.pole_fixed);
    checkText("poles: a pair listed twice, as conjugates", JSON.stringify([p.re, p.im]),
              JSON.stringify([[-19.978420841509518, -100.01721068039639, -100.01721068039639],
                              [0, 994.8119114889112, -994.8119114889112]]));
    checkText("  their fixed marks with them", JSON.stringify(p.fixed), JSON.stringify([true, false, false]));
    const r = FraExport.rad(TABLE);
    check("k = K (2 pi)^(P - Z), 3 poles and 1 zero", r.k, TABLE.gain * (2 * Math.PI) ** 2, 0);
    check("  a pole in rad/s: 2 pi times its hertz", r.p.im[1], 2 * Math.PI * 994.8119114889112, 0);
}

// the numbers of a MATLAB column or a Python list, by the variable's name
function mColumns(text, name) {
    const m = text.match(new RegExp(`^${name} = (?:complex\\()?\\[\\n([\\s\\S]*?)\\n\\]`, "m"));
    return m ? m[1].split("\n").map(s => Number(s.trim())) : null;
}
function mSecond(text, name) {  // the imaginary column of complex([re], [im])
    const m = text.match(new RegExp(`^${name} = complex\\(\\[\\n[\\s\\S]*?\\n\\], \\[\\n([\\s\\S]*?)\\n\\]\\);`, "m"));
    return m ? m[1].split("\n").map(s => Number(s.trim())) : null;
}
function pList(text, start) {
    const i = text.indexOf(start);
    if (i < 0) return null;
    const j = text.indexOf("\n]", i);
    return text.slice(i + start.length, j).split(/[\s,]+/).filter(Boolean).map(Number);
}
// equal as doubles, a missing value written as NaN
const same = (got, want) => got && got.length === want.length &&
    got.every((v, i) => (want[i] === null ? Number.isNaN(v) : Object.is(v, want[i]) || (v === 0 && want[i] === 0)));

const M = FraExport.matlab(X), P = FraExport.python(X);
console.log("every number read back (MATLAB)");
check("f_hz (1 = every double the same)", same(mColumns(M, "f_hz"), F) ? 1 : 0, 1, 0);
check("H's real parts", same(mColumns(M, "H"), RE) ? 1 : 0, 1, 0);
check("H's imaginary parts", same(mSecond(M, "H"), IM) ? 1 : 0, 1, 0);
check("snr_db, NaN where none", same(mColumns(M, "snr_db"), SNR.map(v => (Object.is(v, -0) ? 0 : v))) ? 1 : 0, 1, 0);
check("p_hz's real parts, each pair twice", same(mColumns(M, "p_hz"), FraExport.roots(TABLE.poles).re) ? 1 : 0, 1, 0);
check("p_hz's imaginary parts", same(mSecond(M, "p_hz"), FraExport.roots(TABLE.poles).im) ? 1 : 0, 1, 0);
check("K_hz", Number((M.match(/^K_hz = (.*);$/m) || [])[1]), TABLE.gain, 0);
check("T (s)", Number((M.match(/^T = (\S*);/m) || [])[1]), TABLE.delay, 0);
checkText("the fixed marks of the poles", (M.match(/^p_fixed = (.*);/m) || [])[1], "logical([1; 0; 0])");
checkText("the region the model was fitted over (Hz)", (M.match(/^region_hz = (\[[^\]]*\]);/m) || [])[1], "[20, 20000]");
check("ASCII only (1 = yes)", /^[\x0a\x20-\x7e]*$/.test(M) ? 1 : 0, 1, 0);
check("the page's words spelt out: chi2/nu and the minus (1 = yes)", M.includes("chi2/nu 0.829, -13.9 dB") ? 1 : 0, 1, 0);
// a delay goes into zpk as InputDelay only when it is 0 or more; a negative one, an advance, stays in H_model alone
check("MATLAB: InputDelay only for T of 0 or more, zpk without it otherwise (1 = yes)",
      M.includes("    if T >= 0\n        sys = zpk(z, p, k, 'InputDelay', T);\n    else\n") &&
      M.includes("\n        sys = zpk(z, p, k);\n    end\n") ? 1 : 0, 1, 0);
check("the scripts name no notes of the repository (1 = yes)",
      !/framework_plan|interfaces\.md|Section \d/.test(M + P) ? 1 : 0, 1, 0);

console.log("every number read back (Python)");
check("f_hz", same(pList(P, "f_hz = np.array(["), F) ? 1 : 0, 1, 0);
check("H's real parts", same(pList(P, "H = np.array(["), RE) ? 1 : 0, 1, 0);
check("H's imaginary parts", same(pList(P, ") + 1j * np.array(["), IM) ? 1 : 0, 1, 0);
check("ASCII only (1 = yes)", /^[\x0a\x20-\x7e]*$/.test(P) ? 1 : 0, 1, 0);

// the Python script run: its arrays as JSON
function runPython(text, file) {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "fra-export-"));
    const script = path.join(dir, file);
    fs.writeFileSync(script, text);
    const probe = "import json, runpy, sys\n" +
        "g = runpy.run_path(sys.argv[1])\n" +
        "c = lambda a: [[float(x.real), float(x.imag)] for x in a]\n" +
        "out = {'f': [float(x) for x in g['f_hz']], 'H': c(g['H'])}\n" +
        "if 'H_model' in g:\n" +
        "    out.update(H_model=c(g['H_model']), z=c(g['z']), p=c(g['p']), k=float(g['k']), T=float(g['T']),\n" +
        "               model=type(g['model']).__name__, region=[float(v) for v in g['region_hz']])\n" +
        "print(json.dumps(out).replace('NaN', 'null'))\n";
    const r = execFileSync(PYTHON.cmd[0], [...PYTHON.cmd.slice(1), "-c", probe, script], {encoding: "utf8"});
    fs.rmSync(dir, {recursive: true, force: true});
    return JSON.parse(r);
}
// the scripts' runs: with a Python found, each run must work; with a Python given that cannot import NumPy and SciPy,
// that is a failure; with none found, the runs are skipped and said so
const pyRuns = PYTHON.cmd !== null;
if (PYTHON.cmd) {
    console.log("the Python script run (" + PYTHON.cmd.join(" ") + ")");
} else if (PYTHON.given) {
    failed.push("the Python given runs NumPy and SciPy");
    console.log(`  FAIL the Python given (${PYTHON.tried}) cannot import NumPy and SciPy`);
} else {
    console.log(`the Python script run: skipped, no Python with NumPy and SciPy found (tried ${PYTHON.tried}); ` +
                "pass --python PATH or set PYTHON");
}
let py = null;
if (pyRuns) {
    try {
        py = runPython(P, "fra_5_fit.py");
    } catch (e) {
        failed.push("the Python script runs");
        console.log(`  FAIL the Python script runs: ${String(e.message).split("\n")[0]}`);
    }
}
if (py) {
    const worst = (a, re, im) => Math.max(...a.map(([x, y], i) => (re[i] === null ? 0 :
        Math.hypot(x - re[i], y - im[i]) / Math.hypot(re[i], im[i]))));
    check("its H against the data written (largest relative difference)", worst(py.H, RE, IM), 0, 0);
    check("  a point without a value is nan (1 = yes)", py.H[2][0] === null ? 1 : 0, 1, 0);
    check("its model's response against fra_fit.js's synthesis, the delay applied (largest relative difference)",
          worst(py.H_model, H.re, H.im), 0, 1e-12);
    const r = FraExport.rad(TABLE);
    check("its k against k = K (2 pi)^(P - Z) (relative)", Math.abs(py.k / r.k - 1), 0, 1e-15);
    check("its poles in rad/s, each pair twice (count)", py.p.length, 3, 0);
    checkText("its region_hz", JSON.stringify(py.region), "[20,20000]");
    // python-control's zpk gives a TransferFunction; SciPy's ZerosPolesGain a ZerosPolesGainContinuous
    check(`its model object, ${py.model} (1 = python-control's or SciPy's)`,
          ["TransferFunction", "ZerosPolesGainContinuous"].includes(py.model) ? 1 : 0, 1, 0);
}

console.log("a measurement without a model and without an SNR, and a model without roots");
{
    const bare = {name: "fra_7", head: ["Measurement #7."], f: [10, 100], re: [1, 0.5], im: [0, -0.5], snr: null,
                  model: null};
    const m = FraExport.matlab(bare), p = FraExport.python(bare);
    check("MATLAB: no model (1 = no z_hz, no zpk)", !m.includes("z_hz") && !m.includes("zpk(") ? 1 : 0, 1, 0);
    check("  snr_db NaN at every point (1 = yes)", m.includes("snr_db = nan(size(f_hz));") ? 1 : 0, 1, 0);
    check("  frd still built (1 = yes)", m.includes("meas = frd(H(ok), f_hz(ok), 'FrequencyUnit', 'Hz');") ? 1 : 0, 1, 0);
    if (pyRuns) {
        try {
            const g = runPython(p, "fra_7.py");
            check("Python: runs without a model (points read)", g.f.length, 2, 0);
        } catch (e) {
            failed.push("the bare Python script runs");
            console.log(`  FAIL the bare Python script runs: ${String(e.message).split("\n")[0]}`);
        }
    }
    const flat = {...bare, name: "fra_8_table1", model: {gain: 2.5, delay: 0, poles: [], zeros: []}};
    checkText("MATLAB: a model without roots: empty columns", (FraExport.matlab(flat).match(/^z_hz = (.*);$/m) || [])[1],
              "complex(zeros(0, 1), zeros(0, 1))");
    check("  and without a region: NaN, NaN (1 = yes)",
          FraExport.matlab(flat).includes("region_hz = [NaN, NaN];  % no band kept with this table") ? 1 : 0, 1, 0);
    if (pyRuns) {
        try {
            const g = runPython(FraExport.python(flat), "fra_8_table1.py");
            check("Python: a model without roots, its response K at every frequency", g.H_model[1][0], 2.5, 0);
        } catch (e) {
            failed.push("the flat Python script runs");
            console.log(`  FAIL the flat Python script runs: ${String(e.message).split("\n")[0]}`);
        }
    }
}

const out = arg("--write");
if (out) {
    fs.mkdirSync(out, {recursive: true});
    fs.writeFileSync(path.join(out, "fra_5_fit.m"), M);
    fs.writeFileSync(path.join(out, "fra_5_fit.py"), P);
    fs.writeFileSync(path.join(out, "expected.json"), JSON.stringify({f: F, re: H.re, im: H.im, data_re: RE,
                                                                       data_im: IM, k: FraExport.rad(TABLE).k}));
    console.log(`the scripts of the first case and expected.json written to ${out}`);
}

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
