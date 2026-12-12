r"""The FRA page's harmonics from a synchronised sweep (interfaces.md, Section 13.3): fra.js keeps the newest
`fra_harmonics`, shows the Distortion plot for a synchronised sweep's impulse with the THD and the 2nd to the 4th
harmonic (the 5th in the THD, as for the stepped sine) on the harmonics' own frequencies, the cursor moved to the
nearest of them, the message on a line of its own, the harmonics' places marked in the impulse plot, and a Save CSV
of its own; fra.html gains the button, the line and the sweep's paragraph in the Distortion plot's information.
Each replacement must occur exactly once. Argument: the repository root.

    python sweepharm_page.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: not found once: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


JS = [
    ("""let steppedResult, gatedResult, impulse, impulseSamples, gateRevision = 0;
""",
     """let steppedResult, gatedResult, impulse, impulseSamples, gateRevision = 0;
let sweepHarmonics = null;  // the newest fra_harmonics (interfaces.md, Section 13.3); shown with the impulse of its run
"""),
    ("""function displayResult() {""",
     """// The sweep's harmonics for the impulse shown (interfaces.md, Section 13.3), as rows laid out as the stepped result's:
// the frequencies in row 0, the THD in row 6 and the 2nd to the 5th harmonic in rows 7 to 10, NaN where not read;
// null when the impulse shown has none.
function harmonicsShown() {
    const h = sweepHarmonics;
    if (!h || !impulse || h.run !== impulse.run) return null;
    const rows = [h.freq_hz.map(Number)];
    const nan = () => rows[0].map(() => NaN);
    for (let r = 1; r <= 10; ++r) rows[r] = nan();
    rows[6] = h.thd_dbc.map(v => (v === null ? NaN : v));
    for (const hk of h.harmonics) if (hk.k >= 2 && hk.k <= 5) rows[5 + hk.k] = hk.dbc.map(v => (v === null ? NaN : v));
    return {rows, message: h.message || "", run: h.run};
}

// The index of the frequency nearest to f on a logarithmic axis.
function nearestIndex(frequencies, f) {
    let best = 0;
    for (let n = 1; n < frequencies.length; ++n)
        if (Math.abs(Math.log(frequencies[n] / f)) < Math.abs(Math.log(frequencies[best] / f))) best = n;
    return best;
}

function displayResult() {"""),
    ("""    const hasDistortion = !!data && !swept && data.rows.length >= 10 &&
        data.rows[6].some(Number.isFinite);
    el("legend").hidden = el("coherence-panel").hidden = !dual;
    el("distortion-panel").hidden = !hasDistortion;""",
     """    // the stepped sine's harmonics from its rows; a synchronised sweep's from fra_harmonics (Section 13.3)
    const harmonics = swept ? harmonicsShown() : null;
    const hasDistortion = !!data && (swept ? !!harmonics : data.rows.length >= 10 && data.rows[6].some(Number.isFinite));
    el("legend").hidden = el("coherence-panel").hidden = !dual;
    el("distortion-panel").hidden = !hasDistortion;
    el("dist-csv").hidden = !swept;
    el("dist-note").hidden = !swept;
    el("dist-note").textContent = harmonics ? harmonics.message : "";
    el("dist-note").title = el("dist-note").textContent;"""),
    ("""        const rows = result.rows;
        const frequencies = rows[0];
        const swept = result.method === "impulse";
        const dual = result.reference >= 0 && !swept;
        const phase = item.id === "phase";
        const distortion = item.id === "distortion";""",
     """        const swept = result.method === "impulse";
        const distortion = item.id === "distortion";
        // a synchronised sweep's harmonics on their own frequencies (Section 13.3); the cursor at the nearest of them
        const src = distortion && swept ? harmonicsShown() : result;
        if (!src) {
            p.frame("Hz", item.unit);
            item.readout.innerHTML = "";
            continue;
        }
        const rows = src.rows;
        const frequencies = rows[0];
        const at = cursor === null || src === result ? cursor : nearestIndex(frequencies, result.rows[0][cursor]);
        const dual = result.reference >= 0 && !swept;
        const phase = item.id === "phase";"""),
    ("""        const values = traces.flat().filter(Number.isFinite);
        const fMin = swept ? result.low_hz : frequencies[0], fMax = swept ? result.high_hz : frequencies.at(-1);""",
     """        const values = traces.flat().filter(Number.isFinite);
        if (distortion && swept && !values.length) {
            p.frame("Hz", item.unit);
            p.message(src.message || "No harmonics read in this band");
            item.readout.innerHTML = "";
            item.readout.title = "";
            continue;
        }
        const fMin = swept ? result.low_hz : frequencies[0], fMax = swept ? result.high_hz : frequencies.at(-1);"""),
    ("""        if (cursor !== null && cursor < frequencies.length) {
            const x = p.m.l + xpos(frequencies[cursor]);""",
     """        if (at !== null && at < frequencies.length) {
            const x = p.m.l + xpos(frequencies[at]);"""),
    ("""            const val = traces.map((trace, i) => {
                const value = trace[cursor];""",
     """            const val = traces.map((trace, i) => {
                const value = trace[at];"""),
    ("""            item.readout.innerHTML = fnum(frequencies[cursor], 5, 1, false) + " Hz, " + val.join(", ") + " " + item.unit;""",
     """            item.readout.innerHTML = fnum(frequencies[at], 5, 1, false) + " Hz, " + val.join(", ") + " " + item.unit;"""),
    ("""    c.stroke();
    p.unclip();
    p.frame("ms", gain.unit);""",
     """    c.stroke();
    // each harmonic's place, L ln k ahead of the linear response (interfaces.md, Section 13.3), where it is in the view
    const harmonics = sweepHarmonics && sweepHarmonics.run === impulse.run ? sweepHarmonics.harmonics : [];
    c.save();
    c.strokeStyle = c.fillStyle = cssVar("--marker");
    c.setLineDash([4, 3]);
    c.font = FONT;
    c.textAlign = "center";
    c.textBaseline = "top";
    for (const hk of harmonics) {
        const frame = impulse.peak_frame + hk.offset_ms * impulse.sample_rate / 1000;
        if (frame < from || frame >= to) continue;
        const gx = Math.round(p.m.l + x(frame)) + 0.5;
        c.beginPath();
        c.moveTo(gx, p.m.t + 16);
        c.lineTo(gx, p.m.t + p.ph);
        c.stroke();
        c.fillText(String(hk.k), gx, p.m.t + 2);
    }
    c.restore();
    p.unclip();
    p.frame("ms", gain.unit);"""),
    ("""        else if (m.type === "fra_impulse") loadImpulse(m);""",
     """        else if (m.type === "fra_impulse") loadImpulse(m);
        else if (m.type === "fra_harmonics") {
            sweepHarmonics = m;
            displayResult();
        }"""),
    ("""el("wav").addEventListener("click", () => {""",
     """// The Distortion plot's own Save CSV for a synchronised sweep's harmonics (Section 13.3), on their frequencies, which
// are not the gated response's: the THD and the 2nd to the 5th harmonic in dBc, empty where not read.
el("dist-csv").addEventListener("click", () => {
    const h = harmonicsShown();
    if (!h) return;
    const columns = [0, 6, 7, 8, 9, 10].map(r => h.rows[r]);
    const lines = h.rows[0].map((_, n) => columns.map(c => (Number.isFinite(c[n]) ? c[n] : "")).join(","));
    const text = ["frequency_hz,thd_dbc,hd2_dbc,hd3_dbc,hd4_dbc,hd5_dbc", ...lines, ""].join("\\r\\n");
    const url = URL.createObjectURL(new Blob([text], {type: "text/csv"}));
    downloadFile(url, "fra-run-" + h.run + "-harmonics.csv");
    setTimeout(() => URL.revokeObjectURL(url), 1000);
});

el("wav").addEventListener("click", () => {"""),
]

SWEEP_INFO = (
    " Synchronised sweep: the deconvolution places the response of the <math><mi>k</mi></math>-th harmonic "
    "<math><mi>L</mi><mspace width='0.17em'/><mi>ln</mi><mspace width='0.17em'/><mi>k</mi></math> ahead of the linear "
    "response, with <math><mi>L</mi></math> the sweep's rate constant; each response is cut out with the same window, "
    "transformed, and read at 24 frequencies per octave, each the mean power of its band, as "
    "<math display=\"block\"><mrow><msub><mrow><mi mathvariant=\"normal\">H</mi><mi mathvariant=\"normal\">D</mi></mrow>"
    "<mi>k</mi></msub><mo stretchy=\"false\">(</mo><mi>f</mi><mo stretchy=\"false\">)</mo><mo>=</mo><mfrac><mrow>"
    "<mo>|</mo><msub><mi>H</mi><mi>k</mi></msub><mo stretchy=\"false\">(</mo><mi>k</mi><mi>f</mi><mo stretchy=\"false\">)"
    "</mo><mo>|</mo></mrow><mrow><mo>|</mo><msub><mi>H</mi><mn>1</mn></msub><mo stretchy=\"false\">(</mo><mi>f</mi>"
    "<mo stretchy=\"false\">)</mo><mo>|</mo></mrow></mfrac></mrow></math>"
    "relative to the fundamental, at the sweep's level. A harmonic is read only away from the sweep's 20 ms fades and "
    "the band's lower edge, so each ends below the top of the band divided by its order; the THD is that of the "
    "harmonics read at each frequency, the 5th included, and no noise. The marks in the impulse plot show where each "
    "harmonic's response lies."
)

HTML = [
    ("""<span id="fra-distortion-cursor" class="cursor-readout small value"></span>""",
     """<span id="fra-distortion-cursor" class="cursor-readout small value"></span><button type="button" id="fra-dist-csv" title="The THD and the 2nd to the 5th harmonic against frequency as a CSV file" hidden>Save CSV</button>"""),
    ("""            <canvas id="fra-distortion" aria-label="Harmonic distortion against frequency"></canvas>""",
     """            <p id="fra-dist-note" class="small msg-line" role="status" hidden></p>
            <canvas id="fra-distortion" aria-label="Harmonic distortion against frequency"></canvas>"""),
    ("""with the 5th as measured.</div>""",
     """with the 5th as measured.""" + SWEEP_INFO + """</div>"""),
]

if __name__ == "__main__":
    edit("frontend/web/fra.js", JS)
    edit("frontend/web/fra.html", HTML)
