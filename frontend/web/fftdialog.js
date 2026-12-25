// The FFT length and window, chosen in a dialog that lists what each length gives at the stream's sample rate
// (notes/framework/interfaces.md, Section 8.7): the main page's spectrum and spectrogram, and the Generator page's
// preview of the output. The dialog's markup is in each page (id "fft-dialog"); this file fills and runs it. It is
// opened with show(), never as a modal dialog, so the plots stay in use; Close or Escape shuts it.
//
// A page keeps its own <select> elements for the length and the window, hidden, as the settings' store: the gateway's
// state is followed into them, as before. The dialog sets their value and calls the page's changed(), which sends the
// settings as the lists' change events did. A click on a row applies its length at once; the dialog stays open so that
// lengths can be compared. For the spectrogram the dialog also sets the gateway's row limit and how a row combines
// several FFTs (framework_plan.md, Section 156.7), two more hidden lists of the page.
"use strict";

const FftDialog = (() => {
    const $ = id => document.getElementById(id);
    // The windows' equivalent noise bandwidth in bins, N sum(w^2) / (sum w)^2 (Heinzel, Ruediger and Schilling 2002,
    // Eq. 21, p. 14), which for the engine's periodic cosine sums (engine/src/spectrum.cpp, with the coefficients'
    // sources) is (a0^2 + sum_k a_k^2 / 2) / a0^2 at every length: what the spectrum's noise is read in, ENBW times
    // fs/N. frontend/checks/processing_checks.py recomputes each value from the coefficients.
    const ENBW_BINS = {rect: 1.0, hann: 1.5, blackmanharris: 2.0043529382170475, flattop: 3.7702464474434287,
                       blackmanharris7: 2.6319050184450474, hft90d: 3.8831671655349997, hft116d: 4.21861028930838,
                       hft144d: 4.5386047886163166, albrecht7: 2.6302513170971005};
    let cfg = null;  // the dialog's target while it is open (open())

    const enbwBins = win => ENBW_BINS[win] || 1.0;

    // Frequencies and times with four or three significant digits, the unit kept plain: 0.1831 Hz, 22.09 Hz; 171 ms,
    // 5.46 s.
    function fmtHz(v) {
        if (!(v > 0) || !isFinite(v)) return "–";
        return Engineering.frequency(v, 4, true);
    }
    function fmtTime(s) {
        if (!(s > 0) || !isFinite(s)) return "–";
        const axis = Engineering.time(s);
        return (s / axis.scale).toPrecision(3) + " " + axis.unit;
    }

    // The line under a page's two buttons and in the plots' headings: bin spacing and noise bandwidth at this rate.
    function resolutionText(n, win, rate) {
        if (!(rate > 0) || !(n > 0)) return "";
        const bin = rate / n;
        return `bin ${fmtHz(bin)} · ENBW ${fmtHz(enbwBins(win) * bin)}`;
    }

    function optionText(sel, value) {
        const o = Array.from(sel.options || []).find(x => x.value === value);
        return o ? (o.text || o.textContent || value) : value;
    }

    // The table: one row per length the page offers, the current one marked; empty cells while the rate is not known.
    function render() {
        if (!cfg) return;
        const n0 = parseInt(cfg.length.value, 10), win = cfg.window.value, rate = cfg.rate() || 0;
        const overlap = cfg.overlap(), unit = cfg.frameWord || "frame";
        $("fft-title").textContent = cfg.title;
        // the window list: the target's own choices, its value kept
        mirror(cfg.window, $("fft-window"));
        // the spectrogram's row limit and how several FFTs make one row, for a target that has them: the gateway
        // combines ceil(fs / hop / limit) FFTs into a row when they come faster than the limit (processing.cpp)
        const rowsOn = !!(cfg.maxRows && cfg.combine);
        for (const id of ["fft-maxrows-l", "fft-maxrows", "fft-combine-l", "fft-combine"])
            if ($(id)) $(id).hidden = !rowsOn;
        if (rowsOn) {
            mirror(cfg.maxRows, $("fft-maxrows"));
            mirror(cfg.combine, $("fft-combine"));
        }
        const limit = rowsOn ? parseInt(cfg.maxRows.value, 10) || 0 : 0;
        const rowsText = rowsOn
            ? `; at most ${limit} rows a second, ${optionText(cfg.combine, cfg.combine.value).toLowerCase()}` : "";
        $("fft-basis").textContent = rate > 0
            ? `At ${rate} Hz (${cfg.source}); ${optionText(cfg.window, win)}, ENBW ${enbwBins(win).toFixed(2)} bins; ` +
              `overlap ${+(overlap * 100).toFixed(1)} %${cfg.overlapFixed ? " (fixed)" : ""}${rowsText}.`
            : `No ${cfg.source} stream yet: the frequencies and times follow once it runs.`;
        const head = `<tr><th>Points</th><th>Bin</th><th>ENBW</th><th>Segment</th><th>New ${unit} every</th></tr>`;
        const rows = Array.from(cfg.length.options || []).map(o => {
            const n = parseInt(o.value, 10), cur = n === n0;
            const bin = rate > 0 ? rate / n : 0;
            const hop = Math.max(1, Math.round(n * (1 - overlap)));
            const k = limit > 0 && rate > 0 ? Math.max(1, Math.ceil(rate / hop / limit)) : 1;  // FFTs in a row
            return `<tr data-n="${n}"${cur ? ' class="current" aria-current="true"' : ""}>` +
                `<td class="num"><button type="button" class="fft-row" data-n="${n}">${n}</button></td>` +
                `<td class="num">${fmtHz(bin)}</td><td class="num">${fmtHz(bin * enbwBins(win))}</td>` +
                `<td class="num">${fmtTime(rate > 0 ? n / rate : 0)}</td>` +
                `<td class="num">${fmtTime(rate > 0 ? k * hop / rate : 0)}</td></tr>`;
        });
        $("fft-table").innerHTML = head + rows.join("");
    }

    // A list of the dialog that shows one of the target's hidden lists: its options copied once, its value kept.
    function mirror(src, sel) {
        if (!sel) return;
        if (sel.dataset.of !== src.id) {
            sel.innerHTML = Array.from(src.options || []).map(o =>
                `<option value="${o.value}">${o.text || o.textContent || o.value}</option>`).join("");
            sel.dataset.of = src.id;
        }
        sel.value = src.value;
    }

    function apply(sel, value) {
        if (sel.value === value) return;
        sel.value = value;
        cfg.changed(sel);
    }

    // Opens the dialog for one target, beside the panel of the element it was opened from, inside the window: left of
    // a narrow side panel, over the plots (place "left"), or above a wide panel's settings, over the plot above them
    // (place "above"), so that the panel's own settings stay in view. The current length's row takes the focus (not
    // the first control, the information icon, which would open its bubble). c: {title, length, window (the hidden
    // <select> elements), changed (sel) (sends the settings), rate () (Hz, 0 while unknown), overlap () (fraction),
    // overlapFixed, source ("input" or "output"), frameWord ("frame" or "row"), place, and for the spectrogram maxRows
    // and combine (two more hidden lists)}.
    function open(c, anchor) {
        cfg = c;
        render();
        const dlg = $("fft-dialog");
        if (!dlg.open) dlg.show();
        if (anchor && anchor.getBoundingClientRect && dlg.getBoundingClientRect) {
            const panel = (anchor.closest && anchor.closest(".panel")) || anchor;
            const a = anchor.getBoundingClientRect(), p = panel.getBoundingClientRect(), r = dlg.getBoundingClientRect();
            let left, top;
            if (c.place === "above") {  // above the whole panel, so that none of its settings is covered
                left = a.right - r.width;
                top = p.top - r.height - 12;
            } else {
                left = p.left - r.width - 12;
                top = a.top - 40;
            }
            dlg.style.left = Math.round(Math.max(8, Math.min(left, window.innerWidth - r.width - 8))) + "px";
            dlg.style.top = Math.round(Math.max(8, Math.min(top, window.innerHeight - r.height - 8))) + "px";
        }
        const cur = document.querySelector && document.querySelector("#fft-table tr.current button");
        if (cur && cur.focus) cur.focus();
    }

    // A length chosen (a row's click or its button): applied at once, the dialog stays open.
    function pick(n) {
        if (!cfg) return;
        apply(cfg.length, String(n));
        render();
    }

    // The page calls this when a setting or the rate changed (the state followed, a change elsewhere).
    function refresh() {
        if (cfg && $("fft-dialog").open) render();
    }

    const isOpen = () => !!($("fft-dialog") && $("fft-dialog").open);
    const target = () => cfg;

    // The dialog's own controls, wired once.
    if ($("fft-dialog")) {
        $("fft-table").addEventListener("click", e => {
            const t = e.target, row = t && t.closest ? t.closest("[data-n]") : t;
            if (row && row.dataset && row.dataset.n) pick(parseInt(row.dataset.n, 10));
        });
        $("fft-window").addEventListener("change", () => {
            if (!cfg) return;
            apply(cfg.window, $("fft-window").value);
            render();
        });
        for (const [id, key] of [["fft-maxrows", "maxRows"], ["fft-combine", "combine"]]) {
            if (!$(id)) continue;
            $(id).addEventListener("change", () => {
                if (!cfg || !cfg[key]) return;
                apply(cfg[key], $(id).value);
                render();
            });
        }
        $("fft-close").addEventListener("click", () => $("fft-dialog").close());
        // A dialog that is not modal has no Escape of its own: Escape anywhere on the page shuts it, unless a field or
        // a dropdown list used it first.
        document.addEventListener("keydown", e => {
            if (e.key !== "Escape" || e.defaultPrevented) return;
            if ($("fft-dialog").open) $("fft-dialog").close();
        });
    }

    return {open, pick, refresh, isOpen, target, enbwBins, fmtHz, fmtTime, resolutionText, ENBW_BINS};
})();
