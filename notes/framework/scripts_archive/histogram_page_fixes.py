r"""The fixes to the histogram's page part after its first checks and screenshots (framework plan, Section 41), applied to
the files as histogram_page.py and histogram_page_check.py left them (the order of meters.js's messages on connecting,
the histogram's settings last, after the views, the meters interval and the harmonic setting that the page check reads
first, was corrected in histogram_page.py itself):

  - histogram.js: the vertical axis from 0 to 1 for the cumulative distribution (the earlier range, centred by
    niceRange, ran to 2), otherwise to a round value 5 % or more above the largest, kept while the largest stays
    within a factor 1.6, and always a whole number of steps so that its top is labelled; the status line shortened
    to fit its 34 characters (the time and the bins are in their lists);
  - meters_page_check.js: checks of the counts' axis ending on a labelled step, the status within 34 characters, and
    the cumulative distribution's axis ending at 1.

Each replacement must occur exactly once, or nothing is written. Argument: the repository root.

    python histogram_page_fixes.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: {n} occurrences of {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


HISTOGRAM = [
    ("""        } else {
            const r = niceRange(0, vmax > 0 ? vmax : 1, 5, yAuto && yAuto.ymin === 0 ? yAuto : null);
            const ymax = Math.max(r.ymax, vmax > 0 ? vmax : 1), step = niceStep(ymax, 5);
            yAuto = {ymin: 0, ymax: Math.ceil(ymax / step - 1e-9) * step};
            Y = v => P.ph - v / yAuto.ymax * P.ph;
            for (let v = 0; v <= yAuto.ymax + step * 1e-6; v += step) yticks.push([v, fmt(v, step)]);
            ylabel = densUnit;
        }""",
     """        } else {
            // from 0 to 1 for the cumulative distribution; otherwise to a round value 5 % or more above the largest,
            // kept while the largest stays between 1/1.6 of it and it, so that the axis does not move with each message
            // (the top a whole number of steps, so that it is labelled)
            let top = 1, step = 0.2;
            if (show !== "cdf") {
                const need = (vmax > 0 ? vmax : 1) * 1.05;
                if (yAuto && yAuto.ymax >= need && yAuto.ymax <= 1.6 * need) { top = yAuto.ymax; step = yAuto.step; }
                else { step = niceStep(need, 5); top = Math.ceil(need / step - 1e-9) * step; }
            }
            yAuto = {ymin: 0, ymax: top, step};
            Y = v => P.ph - v / top * P.ph;
            for (let v = 0; v <= top + step * 1e-6; v += step) yticks.push([v, fmt(v, step)]);
            ylabel = densUnit;
        }"""),
    ("""        const span = f.window > 0 ? `the last ${f.window} s` : "until cleared";
        const t = `${f.seconds.toFixed(1)} s counted (${span}), ${f.bins} bins of ${+(f.dx).toPrecision(4)} FS` +
                  (f.missed > 0 ? `; ${f.missed} frames missed` : "");
        el.textContent = t;
        el.title = t;""",
     """        // within the 34 characters kept for it: the time and the bins are in their lists
        el.textContent = `${f.seconds.toFixed(1)} s counted, ` +
                         (f.missed > 0 ? `${f.missed} frames missed` : `bins of ${+(f.dx).toPrecision(3)} FS`);
        el.title = el.textContent;"""),
]

CHECK = [
    ("""    const ctx = H.byId("mt-hist-plot").ctx;
    check("the normal curve is drawn dashed (setLineDash called)", (ctx.calls.setLineDash || 0) > 0 ? 1 : 0, 1, 0);""",
     """    const ctx = H.byId("mt-hist-plot").ctx;
    check("the normal curve is drawn dashed (setLineDash called)", (ctx.calls.setLineDash || 0) > 0 ? 1 : 0, 1, 0);
    // channel 1's largest count is 63: the axis to 63 x 1.05 = 66.15, rounded up to a whole step of 10, 70, labelled
    const yc = ctx.texts.filter(t => /^[0-9]+$/.test(t)).map(Number).filter(v => v > 2);
    check(`the counts' axis ends on a labelled tick (largest of ${JSON.stringify(yc)})`, Math.max(...yc), 70, 0);
    const info = H.byId("mt-hist-info").textContent;
    check(`the status fits its 34 characters ("${info}", characters)`, Math.min(info.length, 34), info.length, 0);
    // the cumulative distribution's axis from 0 to 1, whatever the counts' axis was before
    ctx.texts.length = 0;
    H.byId("mt-hist-show").value = "cdf";
    H.byId("mt-hist-show").fire("change");
    H.flush();
    const yt = ctx.texts.filter(t => /^[0-9.]+$/.test(t)).map(Number).filter(v => v <= 2);
    check(`the cumulative distribution's axis ends at 1 (largest tick of ${JSON.stringify(yt)})`, Math.max(...yt), 1, 0);
    H.byId("mt-hist-show").value = "counts";
    H.byId("mt-hist-show").fire("change");
    H.flush();"""),
]

if __name__ == "__main__":
    edit("frontend/web/histogram.js", HISTOGRAM)
    edit("frontend/checks/meters_page_check.js", CHECK)
