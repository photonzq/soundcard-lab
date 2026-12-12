r"""frontend/checks/meters_page_check.js: histogram.js among the page's scripts, and the section "the histogram of the
samples" (the elements, the views while the panel is open, the settings sent, a message read, the table, the CSV's
counts, density and cumulative share against Eq. 131 of the plan, messages of older and newer settings, Fit, Clear,
Hold, the refusal shown, the normal curve drawn). The contract names this check (interfaces.md, Section 29).

    python histogram_page_check.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if new in s:
            continue
        assert s.count(old) == 1, (rel, old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


section = r'''
// ---- the histogram of the samples (histogram.js; interfaces.md, Section 29) --------------------------------------------
console.log("the histogram of the samples");
{
    const histJs = scripts.find(([f]) => f === "histogram.js")[1];
    const H = openPage({});
    const lookedH = [...histJs.matchAll(/\$\("([\w-]+)"\)/g)].map(m => m[1]);
    const missingH = [...new Set(lookedH)].filter(id => !H.byId(id));
    check(`every element histogram.js looks up exists in meters.html (missing: ${missingH.join(", ") || "none"})`,
          missingH.length, 0, 0);
    H.socket.onopen();
    const views = () => H.sent.filter(m => m.type === "views").pop();
    check("the panel closed: the views ask for no histogram (1 = none)", views().histogram === false ? 1 : 0, 1, 0);
    const first = H.sent.filter(m => m.type === "histogram").pop();
    check(`on connecting, the page's settings are sent with number 1 (${JSON.stringify(first)})`,
          first && first.seq === 1 && first.bins === 256 && first.lo === -1 && first.hi === 1 && first.window_s === 0 ? 1 : 0, 1, 0);
    H.byId("mt-hist-box").open = true;
    H.byId("mt-hist-box").fire("toggle");
    check("the panel opened: the views ask for the histogram (1 = yes)", views().histogram === true ? 1 : 0, 1, 0);

    // a message of kind 8: 2 channels of 64 bins over full scale, settings number 1; channel 1's bin b holds b samples
    // and 100 lie below the range; channel 2 holds 5 in every bin
    const frame = (seqN, lo, bins, ch0, ch1, held) => {
        const C = 2, buf = new ArrayBuffer(80 + C * 96 + C * bins * 8), dv = new DataView(buf);
        const dx = -2 * lo / bins;
        dv.setUint32(0, 8, true); dv.setUint32(4, C, true); dv.setUint32(8, bins, true); dv.setUint32(12, held ? 1 : 0, true);
        dv.setFloat64(16, lo, true); dv.setFloat64(24, dx, true);
        [seqN, 12.5, 48000, 0, 0, 0].forEach((v, i) => dv.setFloat64(32 + 8 * i, v, true));
        [ch0, ch1].forEach((st, c) => [st.n, st.mean, st.sd, st.rms, st.min, st.max, st.skew, st.exkurt, st.below,
                                        st.above, st.fs, 0].forEach((v, i) => dv.setFloat64(80 + c * 96 + 8 * i, v, true)));
        for (let b = 0; b < bins; b++) {
            dv.setFloat64(80 + C * 96 + b * 8, b, true);
            dv.setFloat64(80 + C * 96 + (bins + b) * 8, 5, true);
        }
        return buf;
    };
    const st0 = {n: 2116, mean: 0.01, sd: 0.1, rms: 0.1005, min: -0.4, max: 0.45, skew: 0.02, exkurt: -0.1, below: 100,
                 above: 0, fs: 0};
    const st1 = {n: 320, mean: -0.002, sd: 0.002, rms: 0.0028, min: -0.01, max: 0.008, skew: 0, exkurt: 0.05, below: 0,
                 above: 0, fs: 0};
    H.socket.onmessage({data: frame(1, -1, 64, st0, st1, false)});
    H.flush();
    check("the message of the settings in force is read (seq 1)", H.ev("ScmHistogram.current ? ScmHistogram.current.seq : -1"), 1, 0);
    check("the channel list: all channels and the two (options)", H.byId("mt-hist-ch").options.length, 3, 0);
    const table = H.byId("mt-hist-stats").innerHTML;
    check("the table has a column per channel (1 = Channel 1 and Channel 2 headed)",
          table.includes("<th>Channel 1</th>") && table.includes("<th>Channel 2</th>") ? 1 : 0, 1, 0);
    check("the table's mean in channel 1, 0.0100 FS (1 = shown)", /<th>Mean<\/th><td[^>]*><span class="fw" style="width:10ch">0\.0100<\/span>/.test(table) ? 1 : 0, 1, 0);
    check("the table's widths in characters (1 = a colgroup of 15ch and 10 + 1 + 2 + 1 ch)",
          table.includes('<col style="width:15ch">') && table.includes('<col style="width:14ch">') ? 1 : 0, 1, 0);
    // Eq. (131): bin 10 of channel 1 holds 10; density 10 / (N dx) with N = 2116 and dx = 2/64; cumulative
    // (100 + 0 + 1 + ... + 10) / N
    const rows = H.ev("ScmHistogram.csv()").split("\r\n");
    const head = rows.find(r => r.startsWith("bin,")).split(",");
    const r10 = rows.find(r => r.startsWith("10,")).split(",").map(Number);
    const col = name => r10[head.indexOf(name)];
    check("CSV: channel 1's count in bin 10", col("count_channel_1"), 10, 0);
    check("CSV: its density, c / (N dx) (per FS)", col("density_channel_1_per_FS"), 10 / (2116 * 2 / 64), 1e-12);
    check("CSV: its cumulative share, (below + counts up to bin 10) / N", col("cumulative_channel_1"), (100 + 55) / 2116, 1e-12);
    check("CSV: bin 10's lower edge, -1 + 10 x 2/64 (FS)", col("lower_fs"), -1 + 10 * 2 / 64, 1e-12);
    const ctx = H.byId("mt-hist-plot").ctx;
    check("the normal curve is drawn dashed (setLineDash called)", (ctx.calls.setLineDash || 0) > 0 ? 1 : 0, 1, 0);

    // an older message (number 0) is not taken; a newer one (another page's settings, number 5) is, and the lists follow
    H.socket.onmessage({data: frame(0, -0.5, 64, st0, st1, false)});
    check("a message of earlier settings (number 0) is not taken", H.ev("ScmHistogram.current.seq"), 1, 0);
    H.socket.onmessage({data: frame(5, -0.1, 128, st0, st1, true)});
    check("another page's newer settings (number 5) are taken", H.ev("ScmHistogram.current.seq"), 5, 0);
    check(`  and the range follows them ("${H.byId("mt-hist-span").value}")`, H.byId("mt-hist-span").value === "0.1" ? 1 : 0, 1, 0);
    check(`  and the bins ("${H.byId("mt-hist-bins").value}")`, H.byId("mt-hist-bins").value === "128" ? 1 : 0, 1, 0);
    check("  and Hold (1 = ticked)", H.byId("mt-hist-hold").checked ? 1 : 0, 1, 0);

    // Fit: the smallest span holding |mean| + 6 deviations of every channel shown: channel 2 alone, 0.002 + 0.012 = 0.014
    // -> 0.02; both channels, 0.01 + 0.6 = 0.61 -> 1
    H.byId("mt-hist-ch").value = "1";
    H.byId("mt-hist-ch").fire("change");
    check("Fit with channel 2 shown: the span 0.02 FS", H.ev("ScmHistogram.fitSpan()"), 0.02, 0);
    H.byId("mt-hist-fit").fire("click");
    const fitMsg = H.sent.filter(m => m.type === "histogram").pop();
    check(`Fit sends the span, numbered after 5 (${JSON.stringify(fitMsg)})`,
          fitMsg.lo === -0.02 && fitMsg.hi === 0.02 && fitMsg.seq === 6 ? 1 : 0, 1, 0);
    H.byId("mt-hist-ch").value = "all";
    H.byId("mt-hist-ch").fire("change");
    H.socket.onmessage({data: frame(6, -0.02, 128, st0, st1, false)});
    check("Fit with both channels shown: full scale", H.ev("ScmHistogram.fitSpan()"), 1, 0);
    H.byId("mt-hist-clear").fire("click");
    check("Clear sends the action (1 = yes)", H.last().type === "histogram" && H.last().action === "clear" ? 1 : 0, 1, 0);
    H.byId("mt-hist-hold").checked = true;
    H.byId("mt-hist-hold").fire("change");
    check("Hold sends hold: true (1 = yes)", H.last().hold === true ? 1 : 0, 1, 0);
    H.deliver({type: "state", status: "engine running", level: "ok",
               histogram: {bins: 128, lo: -0.02, hi: 0.02, window_s: 0, hold: true, seq: 7,
                           message: "range refused: from -1 to 1 FS, its low end below its high end"}});
    check("the gateway's refusal is shown (1 = in its cell)",
          H.byId("mt-hist-msg").textContent.startsWith("range refused") ? 1 : 0, 1, 0);
    H.byId("mt-hist-box").open = false;
    H.byId("mt-hist-box").fire("toggle");
    check("the panel closed again: no histogram asked for (1 = none)", views().histogram === false ? 1 : 0, 1, 0);
}
'''

edit("frontend/checks/meters_page_check.js", [
("""const scripts = ["plot.js", "replies.js", "units.js", "meters.js"].map(f => [f, fs.readFileSync(path.join(WEB, f), "utf8")]);""",
 """const scripts = ["plot.js", "replies.js", "units.js", "meters.js", "histogram.js"].map(f => [f, fs.readFileSync(path.join(WEB, f), "utf8")]);"""),
("""
console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);""", section + """
console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);"""),
])
