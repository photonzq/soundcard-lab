"""frontend/checks/genfilter_page_check.js: the shared block list (filterblocks.js) and the map of poles and zeros
(polezero.js) loaded before the editor; the editor's fourth information icon; the map drawn from a view's roots in
each plane, the roots beyond a linear radius counted, the blocks' roots listed; the Generator page's script order.

    python polezero_page_check.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
p = root / "frontend" / "checks" / "genfilter_page_check.js"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)


rep("""// Runs the generator filter's editor (web/genfilter.js, with web/plot.js) in Node""",
    """// Runs the generator filter's editor (web/genfilter.js, with web/plot.js and the shared web/filterblocks.js and
// web/polezero.js) in Node""")
rep("""// text of the rows' filter boxes and the applied filter from the state's generator.filters; Revert; and the FRA slot""",
    """// text of the rows' filter boxes and the applied filter from the state's generator.filters; the map of poles and
// zeros in each plane and the blocks' roots listed under it (framework_plan.md, Section 32.6); Revert; and the FRA slot""")
rep("""for (const f of ["plot.js", "genfilter.js"]) vm.runInContext""",
    """for (const f of ["plot.js", "filterblocks.js", "polezero.js", "genfilter.js"]) vm.runInContext""")
rep("""check("information icons: about the filter, the kinds, the phase", icons.length, 3, 0);""",
    """check("information icons: about the filter, the kinds, the phase, the map", icons.length, 4, 0);""")
rep("""GF.view(viewMsg({output: false}));
yes("without an output stream the design line says so", byId("gf-design").textContent.endsWith(
    "designed at 48 kHz: no output stream"));
""", """GF.view(viewMsg({output: false}));
yes("without an output stream the design line says so", byId("gf-design").textContent.endsWith(
    "designed at 48 kHz: no output stream"));

// ---- the map of poles and zeros ------------------------------------------------------------------------------------------
console.log("the map of poles and zeros");
// The roots of a fourth-order Butterworth high-pass at 20 Hz, a notch at 50 Hz with Q 30 and a low-pass pole pair at
// 20 kHz, as the gateway gives them: z = exp(2 pi (sigma + j omega) / fs) from s / 2 pi in hertz.
const zOf = (sx, sy) => [Math.exp(2 * Math.PI * sx / 48000) * Math.cos(2 * Math.PI * sy / 48000),
                         Math.exp(2 * Math.PI * sx / 48000) * Math.sin(2 * Math.PI * sy / 48000)];
const both = (sx, sy, blk) => [[...zOf(sx, sy), blk], [...zOf(sx, -sy), blk]];
const roots = {
    poles: [...both(-7.654, 18.478, 0), ...both(-18.478, 7.654, 0), ...both(-0.833, 49.993, 1),
            ...both(-7000, 19000, 2)],
    zeros: [[1, 0, 0], [1, 0, 0], [1, 0, 0], [1, 0, 0], ...both(0, 50, 1)],
    fir_zeros: 254, parallel_zeros: false,
    blocks: [{block: 0, kind: "highpass", poles: [{f: 20, q: 0.5412, real: false, n: 1}, {f: 20, q: 1.3066, real: false,
              n: 1}], zeros: [{f: 0, q: null, real: true, n: 4}]},
             {block: 1, kind: "notch", poles: [{f: 50, q: 30.0, real: false, n: 1}],
              zeros: [{f: 50, q: null, real: false, n: 1}]},
             {block: 2, kind: "lowpass", poles: [{f: 20248, q: 0.723, real: false, n: 1}], zeros: []}]};
GF.view(viewMsg({roots}));
let pz = GF.debug().pzDrawn;
yes("log radius, the default: 8 poles drawn, the high-pass's 4 zeros at the centre as one, the notch's 2: 3 zeros, " +
    "none beyond", GF.debug().pzMode === "log" && pz.poles === 8 && pz.zeros === 3 && pz.beyond === 0);
yes("the map's canvas drawn on (arcs for the rings and the zeros)", (byId("gf-pz").ctx.calls.arc || 0) >= 3 + 5);
const pzText = byId("gf-pz-list").textContent;
yes("the blocks' roots listed: '1. High-pass: poles 20 Hz Q 0.541, 20 Hz Q 1.31; zeros 0 Hz ×4'",
    pzText.split("\\n")[0] === "1. High-pass: poles 20 Hz Q 0.541, 20 Hz Q 1.31; zeros 0 Hz ×4");
yes("  and '2. Notch: poles 50 Hz Q 30; zeros 50 Hz'", pzText.split("\\n")[1] === "2. Notch: poles 50 Hz Q 30; zeros 50 Hz");
yes("  and the FIR's zeros said to be left out", pzText.includes("The FIR's 254 zeros are left out of the map."));
const modeSel = byId("gf-pz-mode");
check("the planes offered", modeSel.options.length, 5, 0);
modeSel.value = "100";
modeSel.fire("change");
pz = GF.debug().pzDrawn;
yes("s-plane to 100 Hz: the low-pass pair at 20 kHz beyond the radius (2), the rest drawn",
    GF.debug().pzMode === "100" && pz.beyond === 2 && pz.poles === 6);
modeSel.value = "z";
modeSel.fire("change");
pz = GF.debug().pzDrawn;
yes("z-plane: none beyond, and roots near z = 1 fall on few places (fewer than 8 pole markers)",
    pz.beyond === 0 && pz.poles < 8);
modeSel.value = "log";
modeSel.fire("change");
GF.view(viewMsg({ok: false, summary: "refused", sections: 0, taps: 0, f: [], mag_db: [], phase_deg: [], gd_ms: [],
                 roots: {poles: [], zeros: [], fir_zeros: 0, parallel_zeros: false, blocks: []},
                 problems: ["block 2 (peaking): Q must lie between 0.1 and 100"]}));
yes("a refused design: no roots drawn and none listed", GF.debug().pzDrawn.poles === 0 &&
    byId("gf-pz-list").textContent === "");
GF.view(viewMsg({roots}));
""")
rep("""yes("generator.html loads plot.js, genfilter.js, generator.js, header.js in that order",
    order(gen, ["plot.js", "genfilter.js", "generator.js", "header.js"]));""",
    """yes("generator.html loads plot.js, filterblocks.js, polezero.js, genfilter.js, generator.js, header.js in that order",
    order(gen, ["plot.js", "filterblocks.js", "polezero.js", "genfilter.js", "generator.js", "header.js"]));""")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")

# The Generator page's own check loads the editor too: the shared scripts before it.
p2 = root / "frontend" / "checks" / "generator_page_check.js"
raw2 = p2.read_bytes().decode("utf-8")
crlf2 = "\r\n" in raw2
s2 = raw2.replace("\r\n", "\n")
old2 = 'for (const f of ["plot.js", "units.js", "genfilter.js", "generator.js"])'
new2 = 'for (const f of ["plot.js", "units.js", "filterblocks.js", "polezero.js", "genfilter.js", "generator.js"])'
assert s2.count(old2) == 1
s2 = s2.replace(old2, new2).replace(
    "// Runs the generator page's script (web/plot.js, web/units.js, web/genfilter.js and web/generator.js)",
    "// Runs the generator page's script (web/plot.js, web/units.js, web/filterblocks.js, web/polezero.js, web/genfilter.js\n// and web/generator.js)", 1)
p2.write_bytes((s2.replace("\n", "\r\n") if crlf2 else s2).encode("utf-8"))
print("ok, generator_page_check.js")
