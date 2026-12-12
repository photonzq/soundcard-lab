r"""The FRA page's noise floor of the sweep's harmonics (interfaces.md, Section 13.3; framework_plan.md, Eq. 151), after
sweepharm_page.py: fra.js keeps each harmonic's floor and the THD's in rows 11 to 15, draws the 2nd harmonic's floor as
a dashed line in the secondary text's grey, takes it into the plot's range and the readout ("noise"), and writes the
floors into the Distortion plot's CSV; fra.html gains the key "noise" and a sentence in the plot's information;
fra.css colours the key. Each replacement must occur exactly once. Argument: the repository root.

    python sweepharm_page_noise.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def edit(rel, pairs, append=None):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: not found once: {old[:70]!r}")
        s = s.replace(old, new)
    if append:
        s = s.rstrip("\n") + "\n" + append
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


JS = [
    ("""// The sweep's harmonics for the impulse shown (interfaces.md, Section 13.3), as rows laid out as the stepped result's:
// the frequencies in row 0, the THD in row 6 and the 2nd to the 5th harmonic in rows 7 to 10, NaN where not read;
// null when the impulse shown has none.""",
     """// The sweep's harmonics for the impulse shown (interfaces.md, Section 13.3), as rows laid out as the stepped result's:
// the frequencies in row 0, the THD in row 6 and the 2nd to the 5th harmonic in rows 7 to 10, then the noise floors of
// the 2nd to the 5th in rows 11 to 14 and the THD's in row 15 (plan, Eq. 151), NaN where not read; null when the
// impulse shown has none."""),
    ("""    for (let r = 1; r <= 10; ++r) rows[r] = nan();
    rows[6] = h.thd_dbc.map(v => (v === null ? NaN : v));
    for (const hk of h.harmonics) if (hk.k >= 2 && hk.k <= 5) rows[5 + hk.k] = hk.dbc.map(v => (v === null ? NaN : v));""",
     """    const num = v => (v === null || v === undefined ? NaN : v);
    for (let r = 1; r <= 15; ++r) rows[r] = nan();
    rows[6] = h.thd_dbc.map(num);
    if (h.thd_noise_dbc) rows[15] = h.thd_noise_dbc.map(num);
    for (const hk of h.harmonics) {
        if (hk.k < 2 || hk.k > 5) continue;
        rows[5 + hk.k] = hk.dbc.map(num);
        if (hk.noise_dbc) rows[9 + hk.k] = hk.noise_dbc.map(num);
    }"""),
    ("""    el("dist-csv").hidden = !swept;""",
     """    el("dist-csv").hidden = !swept;
    el("dist-noise-key").hidden = !swept;"""),
    ("""        const values = traces.flat().filter(Number.isFinite);
        if (distortion && swept && !values.length) {""",
     """        // a sweep's 2nd harmonic's noise floor (Eq. 151), drawn dashed with the harmonics and inside the plot's range
        const noise = distortion && swept ? src.rows[11] : null;
        const values = traces.flat().concat(noise || []).filter(Number.isFinite);
        if (distortion && swept && !traces.flat().some(Number.isFinite)) {"""),
    ("""        if (margins && (item.id === "magnitude" || phase))
            drawMargins(p, item, margins, xpos, ypos, domain, marginsUnity());""",
     """        if (noise) {
            c.strokeStyle = cssVar("--text2");
            c.lineWidth = 1.5;
            c.setLineDash([5, 4]);
            c.beginPath();
            let open = false;
            for (const [n, value] of noise.entries()) {
                if (!Number.isFinite(value)) { open = false; continue; }
                const x = p.m.l + xpos(frequencies[n]), y = p.m.t + ypos(value);
                if (open) c.lineTo(x, y); else c.moveTo(x, y);
                open = true;
            }
            c.stroke();
            c.setLineDash([]);
        }
        if (margins && (item.id === "magnitude" || phase))
            drawMargins(p, item, margins, xpos, ypos, domain, marginsUnity());"""),
    ("""                return label + fnum(Number.isFinite(value) ? value : null, 4, 2, true);
            });""",
     """                return label + fnum(Number.isFinite(value) ? value : null, 4, 2, true);
            });
            if (noise) val.push("noise " + fnum(Number.isFinite(noise[at]) ? noise[at] : null, 4, 2, true));"""),
    ("""// are not the gated response's: the THD and the 2nd to the 5th harmonic in dBc, empty where not read.""",
     """// are not the gated response's: the THD and the 2nd to the 5th harmonic in dBc, then their noise floors (plan,
// Eq. 151), empty where not read."""),
    ("""    const columns = [0, 6, 7, 8, 9, 10].map(r => h.rows[r]);
    const lines = h.rows[0].map((_, n) => columns.map(c => (Number.isFinite(c[n]) ? c[n] : "")).join(","));
    const text = ["frequency_hz,thd_dbc,hd2_dbc,hd3_dbc,hd4_dbc,hd5_dbc", ...lines, ""].join("\\r\\n");""",
     """    const columns = [0, 6, 7, 8, 9, 10, 15, 11, 12, 13, 14].map(r => h.rows[r]);
    const lines = h.rows[0].map((_, n) => columns.map(c => (Number.isFinite(c[n]) ? c[n] : "")).join(","));
    const text = ["frequency_hz,thd_dbc,hd2_dbc,hd3_dbc,hd4_dbc,hd5_dbc,thd_noise_dbc,hd2_noise_dbc,hd3_noise_dbc," +
                  "hd4_noise_dbc,hd5_noise_dbc", ...lines, ""].join("\\r\\n");"""),
]

HTML = [
    ("""<span class="trace-key-4">4th harmonic</span></span>""",
     """<span class="trace-key-4">4th harmonic</span><span id="fra-dist-noise-key" class="trace-key-noise" hidden> noise</span></span>"""),
    ("""The marks in the impulse plot show where each harmonic's response lies.</div>""",
     """The marks in the impulse plot show where each harmonic's response lies. The dashed grey line, noise, is the noise floor of the 2nd harmonic's reading: the same reading of a window at the end of the decay tail, where neither the response nor a harmonic lies. A level near it is the measurement's noise, not distortion; a higher level lowers it, and so does a longer sweep, whose window stays at most 100 ms long.</div>"""),
]

CSS_APPEND = """/* The noise floor of a synchronised sweep's harmonics in the Distortion plot (interfaces.md, Section 13.3): the
   secondary text's grey, as its dashed line. */
.trace-key-noise { color: var(--text2); font-weight: 600; }
"""

if __name__ == "__main__":
    edit("frontend/web/fra.js", JS)
    edit("frontend/web/fra.html", HTML)
    edit("frontend/web/fra.css", [], CSS_APPEND)
