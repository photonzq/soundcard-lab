// The curve fit of poles and zeros on the FRA page (framework_plan.md, Sections 111.14 and 111.15; interfaces.md,
// Section 13.8). A non-modal dialog, opened from the measurements' list (Fit…), sends the measurement picked last to the
// gateway with the fit's settings, shows the fit's progress and its table, and keeps each measurement's fit with it in
// the history (fra_history.js, setFit). Two free tables take a fit copied into them, or roots typed in, and are edited
// by hand. A table is shown in pole-zero, pole-residue or polynomial form with a frequency scale (Eqs. 461 to 463), its
// roots on the map of polezero.js in the s-plane, its response over the measurement on the magnitude, phase and
// group-delay plots, and, on request, as an entry of the measurements' list. There is no z domain (D13).
//
// FraFit.mount({send, measurement, entryOf, changed, shareNorm, measuredModel, saveScript, zoomView, zoomTo,
// pickEntry}) builds the dialog and returns the page's handle:
//   value()            the kept settings {mode, poles, zeros, test, k, s0, weights, floor, delay_mode, delay}
//   set(s)             the gateway's kept settings into the dialog, a field with the focus left as typed
//   onChange(fn)       fn() at each change of a kept setting
//   open(), close()    the dialog shown (show(): not modal; Close and Escape shut it) or shut
//   refresh()          the measurement picked last changed: the dialog's line, table and map follow
//   onReply(m), onProgress(m)   the gateway's fra_fit and fra_fit_progress
//   overlay()          the shown table's response over the measurement picked last, for the plots, or null:
//                      {result: {rows: [f, dB, deg], unwrapped_phase_deg, ...}, label, band}, band the region the
//                      table was fitted over ([lo, hi] or null); null while a fit of the list is shown
//   beyond()           whether the list's fits are drawn dashed outside their bands (true) or inside them only
//   synthesizedName(r) the list's words for a synthesized entry's result
// The page gives: send(message) (false when the gateway is not connected), measurement() (the entry picked last and
// its response as the plots show it: {entry, f, re, im, snr, shown_db, label, normalizedOnly, refNormalizedOnly,
// relative, picked}, or null; its gain as the 1k Norm switch shows it, shown_db the dB above its gain as measured, and
// with a measurement marked Ref the response relative to it, relative naming it; with a fit of the list picked last,
// the measurement it was fitted from, picked naming that fit's entry, whose table the Fit view then shows, Section
// 146.5), entryOf(id), changed() (the overlay or a
// fit kept changed: the plots and the list follow), shareNorm(from, to) (the list's new entry `to` takes the 1k Norm
// switch of `from` as that one is shown, where the normalization applies to it; true when `to` is then shown
// normalized) and measuredModel(table, result) (a table's response as a model of the measurement as measured, its
// shown_db taken off and its reference, relative_to, multiplied in; null once the reference is gone) and
// saveScript(kind, entry, table, name, stem) (the table and the measurement it describes saved as a MATLAB, "m", or a
// Python, "py", script, fra_export.js; {name} or {error}), zoomView() (the frequency plots' zoomed view [lo, hi], or
// null when not zoomed), zoomTo(lo, hi) (the frequency plots zoomed there as one more Undo step) and pickEntry(id)
// (that entry of the list picked last). Add to the list keeps in the entry's synthesized: the measurement's number and
// id (from, from_id), the table, the band it was fitted over (region), its shown_db, the fit's outcome and its
// reference, and names it by its band (Section 146.5); the page draws such an entry solid inside its band. A fit keeps
// the
// data's shown_db and, made relative to a reference, the reference as relative_to, {id, no}; so do the free tables
// copied from it or refined, and a free table begun empty takes those of the data shown then.
// The pure parts (FraFit.math) are checked by frontend/checks/fra_fit_check.js.
"use strict";

const FraFit = (() => {
    // the floor 0.003, the delay fitted and the poles stable by default (framework_plan.md, Section 118.5)
    const DEFAULTS = {mode: "max", poles: 20, zeros: 20, test: "chi2", k: 3, s0: 2, weights: "snr", floor: 0.003,
                      delay_mode: "fitted", delay: 0, stable: true};
    const TABLES_KEY = "scm-ui:/fra:fit-tables", VIEW_KEY = "scm-ui:/fra:fit-view";
    const OVERLAY_POINTS = 600;   // the drawn response's log-spaced frequencies over the measurement's span
    const HALF_POWER_POINTS = 8;  // a resonance wants this many points in its half-power band (35670A, OG p. 16-25)
    const FAR = 10;               // a root beyond 10 times the band's top is far above it (Eq. 464)

    // ---- complex numbers, roots and the forms (pure) ----------------------------------------------------------------
    const C = (re, im = 0) => ({re, im});
    const csub = (a, b) => C(a.re - b.re, a.im - b.im);
    const cmul = (a, b) => C(a.re * b.re - a.im * b.im, a.re * b.im + a.im * b.re);
    function cdiv(a, b) {  // Smith's
        if (Math.abs(b.re) >= Math.abs(b.im)) {
            const r = b.im / b.re, d = b.re + b.im * r;
            return C((a.re + a.im * r) / d, (a.im - a.re * r) / d);
        }
        const r = b.re / b.im, d = b.re * r + b.im;
        return C((a.re * r + a.im) / d, (a.im * r - a.re) / d);
    }
    const cabs = a => Math.hypot(a.re, a.im);

    // A table's roots, [real, imaginary] for a real root or a pair's upper member, as the full list of complex roots.
    function expand(list) {
        const out = [];
        for (const [re, im] of list || []) {
            if (im === 0) out.push(C(re, 0));
            else out.push(C(re, Math.abs(im)), C(re, -Math.abs(im)));
        }
        return out;
    }
    const rootCount = list => (list || []).reduce((n, r) => n + (r[1] === 0 ? 1 : 2), 0);

    // Eq. 449 at the frequencies f (Hz): {re, im}.
    function synth(t, f) {
        const zs = expand(t.zeros), ps = expand(t.poles);
        const re = new Array(f.length), im = new Array(f.length);
        for (let i = 0; i < f.length; i++) {
            const s = C(0, f[i]);
            let n = C(t.gain, 0), d = C(1, 0);
            for (const z of zs) n = cmul(n, csub(s, z));
            for (const p of ps) d = cmul(d, csub(s, p));
            let v = cdiv(n, d);
            if (t.delay) {
                const ph = -2 * Math.PI * f[i] * t.delay;
                v = cmul(v, C(Math.cos(ph), Math.sin(ph)));
            }
            re[i] = v.re;
            im[i] = v.im;
        }
        return {re, im};
    }

    // The natural frequency and Q of a root (Hz): a pair's |r| and |r| / (-2 Re r); a real root's |r|, Q null.
    function natural([re, im]) {
        const f0 = Math.hypot(re, im);
        if (im === 0) return {f0, q: null};
        return {f0, q: re !== 0 ? f0 / (-2 * re) : Infinity};
    }

    // Ascending coefficients of the monic product of (s' - r / scale) over a table's roots.
    function polyMul(a, b) {
        const out = new Array(a.length + b.length - 1).fill(0);
        for (let i = 0; i < a.length; i++) for (let j = 0; j < b.length; j++) out[i + j] += a[i] * b[j];
        return out;
    }
    function monic(list, scale) {
        let c = [1];
        for (const [re0, im0] of list || []) {
            const re = re0 / scale, im = Math.abs(im0) / scale;
            c = polyMul(c, im === 0 ? [-re, 1] : [re * re + im * im, -2 * re, 1]);
        }
        return c;
    }
    // The quotient of N / D (ascending coefficients), D of degree at most N's.
    function quotient(N, D) {
        const n = N.length - 1, p = D.length - 1;
        if (n < p) return [];
        const r = N.slice(), q = new Array(n - p + 1).fill(0);
        for (let k = n - p; k >= 0; k--) {
            const c = r[k + p] / D[p];
            q[k] = c;
            for (let j = 0; j <= p; j++) r[k + j] -= c * D[j];
        }
        return q;
    }

    // The scaled gain of Eq. 463: K' = K scale^(Z - P).
    const scaledGain = (t, scale) => t.gain * scale ** (rootCount(t.zeros) - rootCount(t.poles));

    // The pole-residue form in s' = s / scale (Eq. 461): each pole of the table (a pair's upper member) with its
    // residue, the lower member's the conjugate, and the polynomial part c_0 ... c_(Z-P) when Z >= P; {repeated: true}
    // when two poles coincide, whose residues need the powers 1 / (s - p)^n.
    function residues(t, scale = 1) {
        const ps = expand(t.poles).map(p => C(p.re / scale, p.im / scale));
        const zs = expand(t.zeros).map(z => C(z.re / scale, z.im / scale));
        const K = scaledGain(t, scale);
        for (let i = 0; i < ps.length; i++)
            for (let j = i + 1; j < ps.length; j++)
                if (cabs(csub(ps[i], ps[j])) <= 1e-9 * Math.max(cabs(ps[i]), 1e-300)) return {repeated: true};
        const out = [];
        for (let k = 0; k < ps.length; k++) {
            if (ps[k].im < 0) continue;
            let n = C(K, 0), d = C(1, 0);
            for (const z of zs) n = cmul(n, csub(ps[k], z));
            for (let l = 0; l < ps.length; l++) if (l !== k) d = cmul(d, csub(ps[k], ps[l]));
            out.push({pole: ps[k], residue: cdiv(n, d)});
        }
        const poly = zs.length >= ps.length ? quotient(monic(t.zeros, scale).map(c => c * K), monic(t.poles, scale)) : [];
        return {repeated: false, gain: K, terms: out, poly};
    }

    // The polynomial form in s' = s / scale (Eqs. 462 and 463): K' (a_0 + ... + s'^Z) / (b_0 + ... + s'^P).
    function polynomial(t, scale = 1) {
        return {gain: scaledGain(t, scale), num: monic(t.zeros, scale), den: monic(t.poles, scale)};
    }

    // A root deleted from a table: one far above the band (beyond FAR times its top) has the gain corrected so that
    // the response in the band stays (Eq. 464): a pole p multiplies it by -1/p (1/|p|^2 for a pair), a zero z by -z
    // (|z|^2 for a pair). Returns {table, factor}, factor 1 where nothing was corrected.
    function deleteRoot(t, side, index, top) {
        const list = (t[side] || []).slice();
        const [re, im] = list[index];
        list.splice(index, 1);
        const key = side === "poles" ? "pole_fixed" : "zero_fixed";  // the fixed marks, one per root, kept in step
        const marks = Array.isArray(t[key]) ? t[key].filter((_, i) => i !== index) : undefined;
        let factor = 1;
        if (Number.isFinite(top) && top > 0 && Math.hypot(re, im) > FAR * top) {
            const m2 = re * re + im * im;
            factor = im === 0 ? (side === "poles" ? -1 / re : -re) : (side === "poles" ? 1 / m2 : m2);
        }
        return {table: {...t, [side]: list, ...(marks ? {[key]: marks} : {}), gain: t.gain * factor}, factor};
    }

    // Roots typed as a list separated by ";" or ",": "-20" (real), "-500 ± 2000j", "-500+2000j", or "-500 j 2000" as
    // the SR785 takes them (H12, p. 4-166); a pair by either member. Returns {roots} or {error}.
    const NUM = "(?:\\d+(?:\\.\\d*)?|\\.\\d+)(?:e[+-]?\\d+)?";
    const RE_REAL = new RegExp(`^([+-]?${NUM})$`, "i");
    const RE_PAIR = new RegExp(`^([+-]?${NUM})(?:\\+|-)(${NUM})?[ji]$`, "i");
    const RE_SR785 = new RegExp(`^([+-]?${NUM})[ji]([+-]?${NUM})$`, "i");
    function parseRoots(text) {
        const roots = [];
        const items = String(text || "").replace(/[−–]/g, "-").replace(/±/g, "+").split(/[;,]/)
            .map(s => s.replace(/\s+/g, "")).filter(s => s !== "");
        for (const s of items) {
            let m;
            if ((m = RE_REAL.exec(s))) roots.push([Number(m[1]), 0]);
            else if ((m = RE_PAIR.exec(s))) roots.push([Number(m[1]), Math.abs(m[2] === undefined ? 1 : Number(m[2]))]);
            else if ((m = RE_SR785.exec(s))) roots.push([Number(m[1]), Math.abs(Number(m[2]))]);
            else return {error: `"${s}" is no root: write -20, or -500 ± 2000j`};
        }
        if (roots.length > 20) return {error: "at most 20 roots"};
        return {roots};
    }

    // A number for the table: six significant digits, without trailing zeros.
    const num6 = v => (Number.isFinite(v) ? String(+v.toPrecision(6)) : "–");
    function rootText([re, im], scale = 1) {
        return im === 0 ? num6(re / scale) : `${num6(re / scale)} ± ${num6(Math.abs(im) / scale)}j`;
    }
    const cText = c => (Math.abs(c.im) <= 1e-12 * Math.abs(c.re) ? num6(c.re) :
        `${num6(c.re)} ${c.im < 0 ? "−" : "+"} ${num6(Math.abs(c.im))}j`);
    const hz = f => (!Number.isFinite(f) ? "–" :
        f >= 1000 ? `${+(f / 1000).toPrecision(4)} kHz` : `${+f.toPrecision(4)} Hz`);

    // dB, degrees within ±180 and the unwrapped degrees of a response.
    function dbDeg(h) {
        const db = h.re.map((r, i) => 20 * Math.log10(Math.hypot(r, h.im[i])));
        const deg = h.re.map((r, i) => Math.atan2(h.im[i], r) * 180 / Math.PI);
        const un = deg.slice();
        for (let i = 1; i < un.length; i++) {
            let d = deg[i] - deg[i - 1];
            d -= 360 * Math.round(d / 360);
            un[i] = un[i - 1] + d;
        }
        return {db: db.map(v => (Number.isFinite(v) ? v : null)), deg: deg.map(v => (Number.isFinite(v) ? v : null)),
                unwrapped: un.map(v => (Number.isFinite(v) ? v : null))};
    }

    // The resonances of a table whose half-power band holds fewer than HALF_POWER_POINTS of the measured points
    // (Section 111.5): [{f0, q, n}], for pairs with Q above 2 inside the fitted region.
    function thinResonances(t, f, lo, hi) {
        const out = [];
        for (const r of t.poles || []) {
            const {f0, q} = natural(r);
            if (q === null || !(q > 2) || f0 < lo || f0 > hi) continue;
            const half = f0 / (2 * q);
            const n = f.filter(x => x >= f0 - half && x <= f0 + half).length;
            if (n < HALF_POWER_POINTS) out.push({f0, q, n});
        }
        return out;
    }

    // ---- a fit's band (framework_plan.md, Section 146) ----
    // A band in words, the unit once where both ends share it: "200 to 450 Hz", "1.5 to 3.8 kHz", "500 Hz to 1.2 kHz".
    function bandText(lo, hi) {
        if (!Number.isFinite(lo) || !Number.isFinite(hi)) return "";
        const k = x => x >= 1000;
        if (k(lo) === k(hi)) {
            const s = k(lo) ? 1000 : 1;
            return `${+(lo / s).toPrecision(4)} to ${+(hi / s).toPrecision(4)} ${k(lo) ? "kHz" : "Hz"}`;
        }
        return `${hz(lo)} to ${hz(hi)}`;
    }
    // The region's ends from a frequency view [lo, hi] (From the view), at four significant digits; null for none.
    function regionFromView(v) {
        if (!Array.isArray(v) || v.length !== 2 || !(v[0] > 0) || !(v[1] > v[0])) return null;
        return [+v[0].toPrecision(4), +v[1].toPrecision(4)];
    }
    // The view that Zoom to its band shows: the band with a tenth of its span on a log scale beyond either end.
    function zoomAround(lo, hi) {
        if (!(lo > 0) || !(hi > lo)) return null;
        const k = (hi / lo) ** 0.1;
        return [lo / k, hi * k];
    }
    // The band a fit's entry of the list was fitted over (its result's synthesized.region), or null.
    function entryBand(r) {
        const g = r && r.synthesized ? r.synthesized.region : null;
        return Array.isArray(g) && g.length === 2 && g[0] > 0 && g[1] > g[0] ? [g[0], g[1]] : null;
    }
    // A fit's curve split at its band: inside, the values at the frequencies within it (null elsewhere); outside, the
    // values beyond it, each side up to and with the nearest point inside, so that the dashed parts join the solid one.
    // Without a point inside the band, all of it is outside.
    function splitAtBand(f, v, band) {
        const lo = band[0], hi = band[1];
        const ins = f.map(x => x >= lo && x <= hi);
        const fin = f.filter((x, n) => ins[n]);
        const f0 = fin.length ? Math.min(...fin) : Infinity, f1 = fin.length ? Math.max(...fin) : -Infinity;
        return {inside: v.map((x, n) => (ins[n] ? x : null)),
                outside: v.map((x, n) => (!fin.length || f[n] <= f0 || f[n] >= f1 ? x : null))};
    }

    const math = {expand, synth, natural, residues, polynomial, deleteRoot, parseRoots, rootText, scaledGain, dbDeg,
                  thinResonances, monic, quotient, HALF_POWER_POINTS, bandText, regionFromView, zoomAround, entryBand,
                  splitAtBand};

    // ---- the dialog ------------------------------------------------------------------------------------------------------
    function node(tag, props, parent) {
        const e = document.createElement(tag);
        for (const [k, v] of Object.entries(props || {})) e[k] = v;
        if (parent) parent.append(e);
        return e;
    }
    // An information icon and its bubble (interfaces.md, Section 9.3), given their behaviour by header.js, which runs
    // after this dialog is built.
    function infoIcon(id, text, parent) {
        const b = node("button", {type: "button", className: "info", id: id + "-i", textContent: "\uE946"}, parent);
        b.dataset.info = id;
        b.setAttribute("aria-label", "Information");
        const p = node("span", {className: "info-pop", id, textContent: text}, parent);
        p.setAttribute("popover", "manual");
        return b;
    }
    function readJson(key, fallback) {
        try {
            const v = JSON.parse(localStorage.getItem(key) || "null");
            return v && typeof v === "object" ? v : fallback;
        } catch (_) { return fallback; }
    }
    function writeJson(key, v) {
        try { localStorage.setItem(key, JSON.stringify(v)); } catch (_) {}
    }
    const validTable = t => t && Number.isFinite(t.gain) && Array.isArray(t.poles) && Array.isArray(t.zeros);

    function mount({send, measurement, entryOf, changed, shareNorm, measuredModel = (t, r) => r,
                    saveScript = () => ({error: "no page to save it"}), zoomView = () => null, zoomTo = () => {},
                    pickEntry = () => {}}) {
        if (typeof document === "undefined" || !(document.body && typeof document.body.append === "function")) {
            // a page check's stand-in document: the settings keep their defaults, nothing is drawn
            let last = {...DEFAULTS};
            const listeners = [];
            return {value: () => ({...last}), set: s => { if (s && typeof s === "object") last = {...last, ...s}; },
                    onChange: fn => listeners.push(fn), open() {}, close() {}, refresh() {}, onReply() {},
                    onProgress() {}, overlay: () => null, beyond: () => true, synthesizedName, math};
        }
        const listeners = [];
        let last = {...DEFAULTS};      // the kept settings' last valid values
        let tables = readJson(TABLES_KEY, {});  // {t1, t2}: the free tables
        // beyond: the list's fits drawn dashed outside their bands (framework_plan.md, Section 146.5, case 3c)
        const view = {which: "fit", form: "pz", scale: 1, show: true, map: "log", beyond: true,
                      ...readJson(VIEW_KEY, {})};
        let requestId = 0, pending = null;      // the fit asked for: {id, entryId, no}
        let statusText = "", statusLevel = "";
        let mapPlot = null, mapZoom = null;

        const dlg = node("dialog", {id: "fra-fit-dialog", className: "floating fit-dialog"});
        dlg.setAttribute("aria-labelledby", "fra-fit-title");
        const head = node("h2", {}, dlg);
        // the title takes the focus when the dialog opens (autofocus), not the information icon after it, whose bubble
        // header.js shows on focus (ui_audit.md, the bubble that opened with seven dialogs)
        node("span", {id: "fra-fit-title", textContent: "Curve fit", tabIndex: -1, autofocus: true}, head);
        infoIcon("fra-fit-about",
            "Fits the measurement picked last in the list with poles and zeros in s = jf, in hertz, as the 35670A and " +
            "the SR785 do: H(f) = K Π(jf − zᵢ) / Π(jf − pₖ) e^(−j2πfT). The gateway makes the fit: the reweighted " +
            "orthonormal fit, then maximum likelihood, the orders found by Max Order's climb or given in Fixed Order, " +
            "each fit judged against the points' noise from their SNR. The fit is kept with the measurement; " +
            "Copy to table 1 or 2 puts it into a free table to edit; Refine fits the measurement again from the table " +
            "shown, its roots refined alone at their numbers and the fixed ones kept, so that a root deleted by hand " +
            "is fitted around. Show on the plots draws the table shown over the " +
            "measurement, dashed; Add to the list adds its response as a measurement of its own, at the " +
            "measurement's frequencies and with the 1k Norm switch as the measurement's is set.", head);
        const ofLine = node("p", {id: "fra-fit-of", className: "small value msg-line"}, dlg);

        // the setup
        const grid = node("div", {className: "form fit-form"}, dlg);
        const label = (text, forId, help) => {
            const l = node("label", {htmlFor: forId, textContent: text}, grid);
            if (help) infoIcon(forId + "-help", help, l);
            return l;
        };
        const row = () => node("div", {className: "fit-row"}, grid);
        const numberInput = (id, attrs, parent) => {
            const f = node("input", {id, type: "number"}, parent);
            for (const [k, v] of Object.entries(attrs)) f.setAttribute(k, v);
            return f;
        };
        const select = (id, options, parent, aria) => {
            const s = node("select", {id}, parent);
            for (const [v, t] of options) s.add(new Option(t, v));
            if (aria) s.setAttribute("aria-label", aria);
            return s;
        };
        label("Order", "fra-fit-mode",
            "Max Order climbs from one pole and one zero, one more of each at a time within the bounds, until a fit " +
            "is good by the test; then tries one zero fewer at a time while the fit stays good, and cancels the " +
            "pole-zero pairs whose removal keeps it good. Fixed Order fits the numbers given. A complex pair counts " +
            "two; the table holds 20 poles and 20 zeros at most, fixed ones included.");
        const orderRow = row();
        const modeSel = select("fra-fit-mode", [["max", "Max Order"], ["fixed", "Fixed Order"]], orderRow);
        node("span", {className: "small", textContent: "Poles"}, orderRow);
        const polesIn = numberInput("fra-fit-poles", {min: 0, max: 20, step: 1, required: "", "aria-label": "Poles"},
                                    orderRow);
        node("span", {className: "small", textContent: "Zeros"}, orderRow);
        const zerosIn = numberInput("fra-fit-zeros", {min: 0, max: 20, step: 1, required: "", "aria-label": "Zeros"},
                                    orderRow);
        label("Region (Hz)", "fra-fit-lo",
            "The points fitted: from and to, in Hz; empty for the measurement's own ends. The table's response is " +
            "drawn over the whole measurement, which shows where the model stops holding outside the region. From " +
            "the view takes both ends from the frequency plots' zoomed view (a rectangle drawn with Zoom), at four " +
            "significant digits, and empties both when they are not zoomed; it changes no view, and Undo and Home " +
            "of the plots go back as before. Zoom to band zooms the frequency plots to the band of the table shown, " +
            "with a little room either side, as one more step that their Undo takes back.");
        const regionRow = row();
        const loIn = numberInput("fra-fit-lo", {min: 0, step: "any", placeholder: "lowest", "aria-label": "From (Hz)",
                                                "data-si-prefix": ""}, regionRow);
        node("span", {className: "small", textContent: "to"}, regionRow);
        const hiIn = numberInput("fra-fit-hi", {min: 0, step: "any", placeholder: "highest", "aria-label": "To (Hz)",
                                                "data-si-prefix": ""}, regionRow);
        const fromViewBtn = node("button", {type: "button", id: "fra-fit-from-view", textContent: "From the view",
                                            title: "The region's ends from the frequency plots' zoomed view"},
                                 regionRow);
        const zoomBandBtn = node("button", {type: "button", id: "fra-fit-zoom-band", textContent: "Zoom to band",
                                            title: "Zooms the frequency plots to the band of the table shown"},
                                 regionRow);
        label("Test", "fra-fit-test",
            "A fit is good when χ²/ν ≤ 1 + k √(2/ν), χ²/ν the weighted residual per degree of freedom, 1 at the noise " +
            "(Eq. 456; k = 3 by default), or when V0 ≤ S0 R, the weighted error-to-signal ratio against the " +
            "noise-to-signal ratio, as HP's patent tests it (Eq. 457; S0 = 2).");
        const testRow = row();
        const testSel = select("fra-fit-test", [["chi2", "χ², margin k"], ["hp", "V0 ≤ S0 R"]], testRow);
        const kIn = numberInput("fra-fit-k", {min: 0, max: 1000, step: "any", required: "", "aria-label": "k"}, testRow);
        const s0Label = node("span", {className: "small", textContent: "S0"}, testRow);
        const s0In = numberInput("fra-fit-s0", {min: 0.001, max: 1000, step: "any", required: "", "aria-label": "S0"},
                                 testRow);
        label("Weights", "fra-fit-weights",
            "From the SNR: each point weighs 1/σ², σ = |H| max(10^(−SNR/20), floor), as maximum likelihood wants. " +
            "Uniform: every point alike, which favours the loud parts. Relative: 1/|H|², every point alike in dB. The " +
            "floor is the least relative noise of a point, 0.003 by default (0.026 dB and 0.17°), so that a fit that " +
            "close counts as good however low the noise; 0: the noise alone. A measurement without an SNR has " +
            "noise only from the floor, and Max Order and the cancellation need some.");
        const weightRow = row();
        const weightsSel = select("fra-fit-weights", [["snr", "From the SNR"], ["uniform", "Uniform"],
                                                      ["relative", "Relative"]], weightRow);
        node("span", {className: "small", textContent: "Floor"}, weightRow);
        const floorIn = numberInput("fra-fit-floor", {min: 0, max: 1, step: "any", required: "", "aria-label": "Floor"},
                                    weightRow);
        label("Delay", "fra-fit-delay-mode",
            "A pure delay e^(−j2πfT) beside the roots: none; entered in ms, divided out as the 35670A and the SR785 " +
            "do; or fitted, from the slope of the phase over the region's top octave, refined with the roots.");
        const delayRow = row();
        const delaySel = select("fra-fit-delay-mode", [["none", "None"], ["entered", "Entered"], ["fitted", "Fitted"]],
                                delayRow);
        const delayIn = numberInput("fra-fit-delay", {min: -10000, max: 10000, step: "any", required: "",
                                                      "aria-label": "Delay (ms)"}, delayRow);
        node("span", {className: "small", textContent: "ms"}, delayRow);
        label("Stability", "fra-fit-stable",
            "On: every free pole stays in the left half-plane, so that the model is stable read as a causal system, " +
            "as MATLAB, python-control and SciPy read it. A pole the fit puts on the right is moved to its mirror " +
            "image, and the refinement keeps it on the left. A response that leads its alignment then needs the " +
            "delay fitted, which takes the lead as a negative delay. Off: the poles go where the fit puts them; one " +
            "on the right then stands for response before t = 0.");
        const stableRow = row();
        const stableLabel = node("label", {className: "small"}, stableRow);
        const stableBox = node("input", {type: "checkbox", id: "fra-fit-stable"}, stableLabel);
        stableLabel.append(" Stable poles");
        label("Fixed poles", "fra-fit-fixed-p",
            "Roots kept as typed, in Hz, separated by semicolons: -20 for a real root, -500 ± 2000j for a pair. " +
            "They are divided out of the measurement before the fit and stand in the table, marked fixed.");
        const fixedP = node("input", {id: "fra-fit-fixed-p", type: "text", placeholder: "-20; -500 ± 2000j"}, grid);
        label("Fixed zeros", "fra-fit-fixed-z");
        const fixedZ = node("input", {id: "fra-fit-fixed-z", type: "text"}, grid);

        const actions = node("div", {className: "buttons"}, dlg);
        const fitBtn = node("button", {type: "button", id: "fra-fit-go", className: "button-primary", textContent: "Fit"},
                            actions);
        const refineBtn = node("button", {type: "button", id: "fra-fit-refine", textContent: "Refine",
                                          title: "Fits the measurement again from the table shown: its roots refined " +
                                              "alone, at their numbers, the fixed ones kept"}, actions);
        const stopBtn = node("button", {type: "button", id: "fra-fit-stop", textContent: "Stop", disabled: true},
                             actions);
        const pairsBtn = node("button", {type: "button", id: "fra-fit-pairs", textContent: "Cancel pairs",
                                         title: "Fixed Order: fits again and cancels the pole-zero pairs whose " +
                                             "removal keeps the fit good"}, actions);
        const status = node("p", {id: "fra-fit-status", className: "small msg-line", role: "status"}, dlg);

        // the table
        const tableHead = node("div", {className: "fit-table-head"}, dlg);
        const whichSel = select("fra-fit-which", [["fit", "Fit"], ["t1", "Table 1"], ["t2", "Table 2"]], tableHead,
                                "Table shown");
        const formSel = select("fra-fit-form", [["pz", "Pole-zero"], ["residue", "Pole-residue"],
                                                ["poly", "Polynomial"]], tableHead, "Form");
        node("span", {className: "small", textContent: "Scale (Hz)"}, tableHead);
        const scaleIn = numberInput("fra-fit-scale", {min: 1e-12, step: "any", required: "",
                                                      "aria-label": "Frequency scale (Hz)", "data-si-prefix": ""},
                                    tableHead);
        infoIcon("fra-fit-forms",
            "Pole-zero: each root in Hz, a pair as a ± bj with its natural frequency and Q. Pole-residue: " +
            "Σ rₖ / (s′ − pₖ) and the polynomial part when the zeros are as many as the poles or more (Eq. 461). " +
            "Polynomial: K′ (a₀ + a₁ s′ + …) / (b₀ + b₁ s′ + …) (Eq. 462). Every form is in s′ = s / scale, the roots " +
            "divided by the scale and K′ = K scale^(Z − P) (Eq. 463): a scale near the roots keeps the polynomials' " +
            "coefficients near one; 0.159155 (1/2π) shows the roots in rad/s. Roots more than a decade outside the " +
            "fitted region are grey: the data hardly determine them. In a free table, a root deleted more than ten " +
            "times above the band corrects the gain so that the band keeps its response (Eq. 464).", tableHead);
        const tableBox = node("div", {id: "fra-fit-table", className: "fit-table"}, dlg);
        const tableActions = node("div", {className: "buttons"}, dlg);
        const copy1 = node("button", {type: "button", id: "fra-fit-copy1", textContent: "Copy to table 1"},
                           tableActions);
        const copy2 = node("button", {type: "button", id: "fra-fit-copy2", textContent: "Copy to table 2"},
                           tableActions);
        const addPole = node("button", {type: "button", id: "fra-fit-add-pole", textContent: "Add pole"}, tableActions);
        const addZero = node("button", {type: "button", id: "fra-fit-add-zero", textContent: "Add zero"}, tableActions);
        const showRow = node("div", {className: "buttons fit-show"}, dlg);
        const showLabel = node("label", {className: "small"}, showRow);
        const showBox = node("input", {type: "checkbox", id: "fra-fit-show"}, showLabel);
        showLabel.append(" Show on the plots");
        const addBtn = node("button", {type: "button", id: "fra-fit-add", textContent: "Add to the list",
                                       title: "Adds the table's response at the measurement's frequencies to the list"},
                            showRow);
        // the table shown and the measurement it describes as scripts for MATLAB and Python (plan Section 116)
        const saveM = node("button", {type: "button", id: "fra-fit-save-m", textContent: "Save .m",
                                      title: "Saves the table shown and the measurement as it was fitted, as a MATLAB " +
                                          "script"}, showRow);
        const savePy = node("button", {type: "button", id: "fra-fit-save-py", textContent: "Save .py",
                                       title: "Saves the table shown and the measurement as it was fitted, as a Python " +
                                           "script"}, showRow);
        infoIcon("fra-fit-scripts",
                 "Save .m and Save .py write the table shown and the measurement as the table was fitted to it (over its " +
                 "reference, its gain as the 1k Norm switch showed it) as a script that builds both: the roots in " +
                 "hertz (z_hz, p_hz, K_hz, each pair twice) and in rad/s (z, p, k = K_hz (2\u03c0)^(P \u2212 Z)), the " +
                 "delay T in seconds, and the model's response at the measurement's frequencies with the delay " +
                 "applied as exp(\u2212j\u03c9T). MATLAB builds zpk(z, p, k, 'InputDelay', T) and frd where the " +
                 "Control System Toolbox is there; Python builds python-control's zpk, else SciPy's ZerosPolesGain, " +
                 "with T beside the model.", showRow);
        // the list's fits outside their bands: dashed, the model extrapolated, or not drawn (Section 146.5, case 3c)
        const beyondRow = node("div", {className: "buttons fit-show"}, dlg);
        const beyondLabel = node("label", {className: "small"}, beyondRow);
        const beyondBox = node("input", {type: "checkbox", id: "fra-fit-beyond"}, beyondLabel);
        beyondLabel.append(" Fits dashed outside their band");
        infoIcon("fra-fit-beyond-help",
                 "Add to the list keeps the band each fit was fitted over, and names the entry by it. Ticked, each " +
                 "fit of the list is drawn solid inside its band and dashed outside it, its model extrapolated; " +
                 "unticked, inside its band only. Outside its band a fit can stray far from the measurement, and the " +
                 "roots it puts there stand for the rest of the response rather than for resonances of their own. The " +
                 "data of each entry keep the whole span either way. While a fit of the list is the one picked last, " +
                 "its band is shaded on the magnitude, phase and group-delay plots, and this dialog shows its table " +
                 "and fits the measurement it was fitted from.", beyondRow);
        const tableNote = node("p", {id: "fra-fit-table-note", className: "small msg-line"}, dlg);

        // the map
        const mapBox = node("div", {className: "fit-map"}, dlg);
        const mapHead = node("div", {className: "plot-head"}, mapBox);
        node("span", {className: "small", textContent: "Poles and zeros"}, mapHead);
        const mapSel = select("fra-fit-map-mode", PoleZero.MODES.filter(([v]) => v !== "z"), mapHead, "Radius of the map");
        const mapCanvas = node("canvas", {id: "fra-fit-map"}, mapBox);
        mapCanvas.setAttribute("aria-label", "Poles and zeros of the table shown");
        const close = node("div", {className: "buttons dialog-buttons"}, dlg);
        const closeBtn = node("button", {type: "button", id: "fra-fit-close", textContent: "Close"}, close);
        document.body.append(dlg);

        // ---- the kept settings ----
        const numberOf = (f, key, lo, hi, whole, scale = 1) => {
            const v = Number(f.value);
            const ok = f.value !== "" && Number.isFinite(v) && v * scale >= lo && v * scale <= hi &&
                (!whole || Number.isInteger(v));
            if (ok) last[key] = v * scale;
            return last[key];
        };
        function value() {
            return {mode: modeSel.value, poles: numberOf(polesIn, "poles", 0, 20, true),
                    zeros: numberOf(zerosIn, "zeros", 0, 20, true), test: testSel.value,
                    k: numberOf(kIn, "k", 0, 1000, false), s0: numberOf(s0In, "s0", 0.001, 1000, false),
                    weights: weightsSel.value, floor: numberOf(floorIn, "floor", 0, 1, false),
                    delay_mode: delaySel.value, delay: numberOf(delayIn, "delay", -10, 10, false, 1e-3),
                    stable: stableBox.checked};
        }
        function set(s) {
            if (!s || typeof s !== "object") return;
            const put = (f, v, scale = 1) => {
                if (v === undefined || v === null || document.activeElement === f) return;
                if (f.tagName === "SELECT") {
                    if ([...f.options].some(o => o.value === String(v))) f.value = String(v);
                } else if (Number(f.value) !== v / scale || f.value === "") f.value = String(+(v / scale).toPrecision(12));
            };
            for (const k of Object.keys(DEFAULTS)) if (s[k] !== undefined && s[k] !== null) last[k] = s[k];
            put(modeSel, s.mode);
            put(polesIn, s.poles);
            put(zerosIn, s.zeros);
            put(testSel, s.test);
            put(kIn, s.k);
            put(s0In, s.s0);
            put(weightsSel, s.weights);
            put(floorIn, s.floor);
            put(delaySel, s.delay_mode);
            put(delayIn, s.delay, 1e-3);
            if (typeof s.stable === "boolean" && document.activeElement !== stableBox) stableBox.checked = s.stable;
            showSetup();
        }
        function showSetup() {
            const hp = testSel.value === "hp";
            kIn.hidden = hp;
            s0Label.hidden = s0In.hidden = !hp;
            delayIn.disabled = delaySel.value !== "entered";
            pairsBtn.disabled = modeSel.value !== "fixed" || !!pending;
        }
        set(DEFAULTS);
        const settingsChanged = () => { showSetup(); for (const fn of listeners) fn(); };
        for (const f of [modeSel, polesIn, zerosIn, testSel, kIn, s0In, weightsSel, floorIn, delaySel, delayIn,
                         stableBox])
            f.addEventListener("change", settingsChanged);

        // ---- status ----
        function setStatus(text, level = "") {
            statusText = text;
            statusLevel = level;
            if (status.textContent !== text) status.textContent = text;
            if (status.title !== text) status.title = text;
            status.className = "small msg-line" + (level ? " status-" + level : "");
        }

        // ---- the tables ----
        const entryFit = () => {
            const m = measurement();
            return m && m.entry && validTable(m.entry.fit) ? m.entry.fit : null;
        };
        // A fit of the list picked last (the page's measurement() gives it as m.picked, beside the measurement it was
        // fitted from, Section 146.5, case 4a): its table as Add to the list kept it, with its band, its reference
        // and, for a fit, the fit's outcome; shown in the Fit view and not edited there (Copy to a table edits it).
        const pickedFit = () => {
            const m = measurement();
            const s = m && m.picked && m.picked.result ? m.picked.result.synthesized : null;
            if (!s || !validTable(s.table)) return null;
            const band = entryBand(m.picked.result);
            return {...(s.outcome || {}), ...s.table, ...(band ? {region: band} : {}), shown_db: s.shown_db || 0,
                    ...(s.relative_to ? {relative_to: s.relative_to} : {}), listEntry: m.picked};
        };
        function shownTable() {
            if (view.which === "fit") return pickedFit() || entryFit();
            const t = tables[view.which];
            return validTable(t) ? t : null;
        }
        const saveTables = () => writeJson(TABLES_KEY, tables);
        const saveView = () => writeJson(VIEW_KEY, view);
        const editable = () => view.which !== "fit";
        // the band a table belongs to: the region it was fitted over, else the measurement picked last's span
        function bandOf(t) {
            if (t && Array.isArray(t.region) && t.region.length === 2) return t.region;
            const m = measurement();
            if (m && m.f.length) return [Math.min(...m.f.filter(x => x > 0)), Math.max(...m.f)];
            return [NaN, NaN];
        }

        function renderTable() {
            const t = shownTable(), scale = view.scale;
            const [lo, hi] = bandOf(t);
            const out = [];
            if (!t) {
                const empty = view.which === "fit" ? "No fit of this measurement yet: Fit makes one" :
                    `Table ${view.which === "t1" ? 1 : 2} is empty: copy a fit into it, or add roots`;
                tableBox.replaceChildren(node("p", {className: "small", textContent: empty}));
                drawMap(null);
                return;
            }
            if (t.relative_to) {
                // the reference the table was fitted against: the overlay and Add to the list multiply by it
                const gone = !entryOf(t.relative_to.id);
                out.push(node("p", {className: "small" + (gone ? " status-warning" : ""), textContent:
                    `Relative to #${t.relative_to.no}` + (gone ? ", which is gone: no overlay" : "")}));
            }
            // A measurement averaged over hits with the exponential window e^(-t / tau_w) on the response
            // (framework_plan.md, Section 176.3, Eq. 577; its result's external.tau_w_s): the window added 1 / tau_w
            // to every root's decay rate, 1 / (2 pi tau_w) in these roots' hertz. In the Fit view the last column
            // gives each root's Q with that taken out, its real part raised by `back`; the roots, f0, Q and the
            // curve stay the fit's, of the response as measured.
            const xr = view.which === "fit" ? measurement()?.entry?.result?.external : null;
            const tauW = xr && xr.mode === 2 && xr.tau_w_s > 0 ? xr.tau_w_s : 0;
            const back = tauW > 0 ? 1 / (2 * Math.PI * tauW) : 0;
            if (back > 0 && view.form === "pz") {
                const line = node("p", {className: "small", textContent: `Response window ${num6(tauW)} s`});
                infoIcon("fra-fit-window", "The hits were averaged with the response weighted by e^(-t / tau) " +
                    "from the trigger on, tau being the Window time constant, which adds 1 / tau to the decay " +
                    "rate of every pole and zero (Herlufsen, pp. 52 and 53). Q, window out is each root's Q with " +
                    `that taken out: its real part raised by 1 / (2 pi tau) = ${num6(back)} Hz. The roots, f0, Q ` +
                    "and the curve are the fit's, of the response as measured.", line);
                out.push(line);
            }
            const tbl = node("table", {className: "fit-roots"});
            const tr = (cells, cls) => {
                const r = node("tr", {className: cls || ""}, tbl);
                for (const c of cells) {
                    const td = node("td", {}, r);
                    if (c instanceof Node) td.append(c);
                    else {
                        td.textContent = c;
                        td.className = "fit-text";  // the text of a root far outside the region is greyed, no control
                    }
                }
                return r;
            };
            const far = r => {
                const a = Math.hypot(r[0], r[1]);
                return Number.isFinite(lo) && (a < lo / 10 || a > hi * 10);
            };
            if (view.form === "pz") {
                // a free table is typed in the units shown: K' and the roots divided by the scale (Eq. 463)
                const unscale = scale ** (rootCount(t.zeros) - rootCount(t.poles));
                const gainCell = editable() ?
                    editNumber(scaledGain(t, scale), v => change({...t, gain: v / unscale}), "Gain K") :
                    num6(scaledGain(t, scale));
                tr([`K${scale !== 1 ? "′" : ""}`, gainCell, "", ""]);
                const delayCell = editable() ? editNumber(t.delay * 1e3, v => change({...t, delay: v * 1e-3}), "Delay (ms)")
                    : num6(t.delay * 1e3);
                tr(["T (ms)", delayCell, "", ""]);
                tr(["", "Root", "f₀", "Q", ...(back > 0 ? ["Q, window out"] : [])], "fit-head");
                for (const side of ["poles", "zeros"]) {
                    (t[side] || []).forEach((r, i) => {
                        const {f0, q} = natural(r);
                        const fixed = Array.isArray(t[side === "poles" ? "pole_fixed" : "zero_fixed"]) &&
                            t[side === "poles" ? "pole_fixed" : "zero_fixed"][i];
                        const kind = (side === "poles" ? "Pole" : "Zero") + (fixed ? " (fixed)" : "");
                        const rootCell = editable() ? editRoot(t, side, i, scale) : rootText(r, scale);
                        const qText = q === null ? "real" : num6(q);
                        const qOut = back > 0 ? natural([r[0] + back, r[1]]).q : null;
                        const cells = [kind, rootCell, hz(f0), qText,
                                       ...(back > 0 ? [qOut === null ? "real" : num6(qOut)] : [])];
                        const rr = tr(cells, far(r) ? "fit-far" : "");
                        if (editable()) {
                            const td = node("td", {}, rr);
                            const del = node("button", {type: "button", textContent: "Delete", className: "fit-del"}, td);
                            del.addEventListener("click", () => {
                                const d = deleteRoot(t, side, i, hi);
                                change(d.table, d.factor !== 1 ?
                                    `the gain corrected by ${num6(d.factor)} so that the band keeps its response (Eq. 464)` :
                                    "");
                            });
                        }
                    });
                }
            } else if (view.form === "residue") {
                const r = residues(t, scale);
                if (r.repeated) {
                    tbl.append(node("caption", {className: "small", textContent:
                        "Two poles coincide: their residues need powers 1/(s′ − p)ⁿ, which this form does not show"}));
                } else {
                    tr(["", "Pole", "Residue"], "fit-head");
                    for (const term of r.terms) {
                        tr(["r", cText(term.pole) + (term.pole.im > 0 ? " (and its conjugate)" : ""),
                            cText(term.residue)]);
                    }
                    r.poly.forEach((c, l) => tr([`c${l}`, l === 0 ? "constant" : `s′^${l}`, num6(c)]));
                }
            } else {
                const p = polynomial(t, scale);
                tr([`K${scale !== 1 ? "′" : ""}`, num6(p.gain), ""]);
                tr(["", "Numerator aₗ", "Denominator bₗ"], "fit-head");
                for (let l = 0; l < Math.max(p.num.length, p.den.length); l++)
                    tr([`s′^${l}`, l < p.num.length ? num6(p.num[l]) : "", l < p.den.length ? num6(p.den[l]) : ""]);
            }
            out.push(tbl);
            tableBox.replaceChildren(...out);
            drawMap(t);
        }

        function editNumber(v, onValue, aria) {
            const f = node("input", {type: "number", step: "any", value: String(+v.toPrecision(12))});
            f.setAttribute("aria-label", aria);
            f.addEventListener("change", () => {
                const x = Number(f.value);
                if (f.value !== "" && Number.isFinite(x)) onValue(x);
            });
            return f;
        }
        function editRoot(t, side, i, scale) {
            const f = node("input", {type: "text", value: rootText(t[side][i], scale), className: "fit-root-in"});
            f.setAttribute("aria-label", side === "poles" ? "Pole" : "Zero");
            f.addEventListener("change", () => {
                const p = parseRoots(f.value);
                if (p.error || p.roots.length !== 1) {
                    setTable(p.error || "one root per line", "warning");
                    return;
                }
                const list = t[side].slice();
                list[i] = [p.roots[0][0] * scale, p.roots[0][1] * scale];
                change({...t, [side]: list});
            });
            return f;
        }
        function setTable(text, level) {
            tableNote.textContent = text;
            tableNote.title = text;
            tableNote.className = "small msg-line" + (level ? " status-" + level : "");
        }
        // a free table changed by hand
        function change(t, note = "") {
            const nPoles = rootCount(t.poles), nZeros = rootCount(t.zeros);
            if (nPoles > 20 || nZeros > 20) {
                setTable("A table holds 20 poles and 20 zeros at most", "warning");
                renderTable();
                return;
            }
            tables[view.which] = {...t};
            saveTables();
            setTable(note);
            renderTable();
            changed();
        }

        function drawMap(t) {
            if (!dlg.open) return;
            if (!mapPlot) {
                mapPlot = new Plot(mapCanvas, 12, () => drawMap(shownTable()));
                mapZoom = new Zoom(mapPlot, {equal: true, onChange: () => drawMap(shownTable())});
            }
            const hi = bandOf(t)[1];
            // the log radius's edge: a decade above the band's top, as the roots the data determine lie within it
            const edge = Number.isFinite(hi) ? 10 * hi : 24000;
            const roots = t ? {poles: expand(t.poles).map(r => [r.re, r.im]), zeros: expand(t.zeros).map(r => [r.re, r.im])}
                : {poles: [], zeros: []};
            PoleZero.draw(mapPlot, {s: true, edge, roots}, view.map);
        }

        // ---- the measurement and the fit ----
        function refresh() {
            const m = measurement();
            const text = !m ? "No measurement picked: pick one in the list" :
                `${m.label}` + (m.relative ? ` · relative to Ref #${m.relative.no}` : "") +
                ` · ${m.f.length} points` + (m.snr ? "" : " · no SNR") +
                (m.normalizedOnly ? " · normalized when measured, its 1 kHz value not kept" : "") +
                (m.refNormalizedOnly ? ` · #${m.relative.no} normalized when measured, its 1 kHz value not kept` : "");
            if (ofLine.textContent !== text) { ofLine.textContent = text; ofLine.title = text; }
            // a fit of the list picked last: the Fit view shows its table, kept as it was added (Section 146.5)
            const listed = view.which === "fit" ? pickedFit() : null;
            const listedName = listed ? `#${listed.listEntry.no} ${synthesizedName(listed.listEntry.result)}` : "";
            whichSel.options[0].textContent = listed ? listedName : m ? `Fit of #${m.entry.no}` : "Fit";
            fitBtn.disabled = !m || !!pending;
            refineBtn.disabled = !m || !!pending || !shownTable() || !!listed;
            copy1.disabled = copy2.disabled = !shownTable();
            addPole.disabled = addZero.disabled = !editable();
            addBtn.disabled = !m || !shownTable() || !!listed;
            saveM.disabled = savePy.disabled = !m || !shownTable();
            const band = shownTable() ? entryBandOf(shownTable()) : null;
            zoomBandBtn.disabled = !band;
            if (!pending) {
                const fit = listed || entryFit();
                setStatus(!fit ? "" : fit.listEntry && !fit.why ?
                    `#${fit.listEntry.no} ${synthesizedName(fit.listEntry.result)}: a table added to the list` :
                    summary(fit, m));
            }
            if (dlg.open) renderTable();
        }
        // the band of a table to zoom to: the region it was fitted over, when it has one
        function entryBandOf(t) {
            const g = t && Array.isArray(t.region) ? t.region : null;
            return g && g.length === 2 && g[0] > 0 && g[1] > g[0] ? [g[0], g[1]] : null;
        }

        function summary(fit, m) {
            const orders = `${fit.free_poles} pole${fit.free_poles === 1 ? "" : "s"} and ${fit.free_zeros} ` +
                `zero${fit.free_zeros === 1 ? "" : "s"}`;
            const chi = Number.isFinite(fit.chi2_nu) ? `, χ²/ν ${+fit.chi2_nu.toPrecision(3)}` : "";
            const fits = `${fit.steps.length} fit${fit.steps.length === 1 ? "" : "s"}`;
            const words = {good: "Good fit", bounds: "No good fit within the bounds: the closest",
                           points: "No good fit before the points ran out: the closest", fixed: "Fixed Order",
                           refined: "Refined"}[fit.why] ||
                fit.why;
            let text = `${words}: ${orders}${chi} (${fits}` +
                (fit.cancelled ? `, ${fit.cancelled} pole${fit.cancelled === 1 ? "" : "s"} cancelled` : "") + ")";
            if (m && fit.region) {
                const thin = thinResonances(fit, m.f, fit.region[0], fit.region[1]);
                if (thin.length) {
                    const r = thin[0];
                    const points = `${r.n} point${r.n === 1 ? "" : "s"}`;
                    text += `; the resonance at ${hz(r.f0)} (Q ${+r.q.toPrecision(3)}) has ${points} in ` +
                        `its half-power band, fewer than ${HALF_POWER_POINTS}: the automatic refinement adds them`;
                }
            }
            // a fit made against another reference, or against none, than the one marked now
            const madeRe = fit.relative_to ? fit.relative_to.id : null, nowRe = m && m.relative ? m.relative.id : null;
            const dDb = (fit.shown_db || 0) - (m && m.shown_db ? m.shown_db : 0);
            if (m && madeRe !== nowRe) {
                const gone = fit.relative_to && !entryOf(fit.relative_to.id) ? ", which is gone: no overlay" : "";
                text += `; fitted ${fit.relative_to ? `relative to #${fit.relative_to.no}${gone}` : "without a reference"}`;
            } else if (m && Math.abs(dDb) > 1e-9) {
                // the gain fitted was shown otherwise then: the 1k Norm switched since (Section 115)
                text += `; the 1k Norm has changed since: K is for the gain ${num6(Math.abs(dDb))} dB ` +
                    `${dDb > 0 ? "above" : "below"} the one shown`;
            } else if (m && fit.signature && fit.signature !== signature(m)) text += "; the measurement has changed since";
            return text;
        }

        // what identifies the data fitted: their count, ends and a sum, so that a fit can say its measurement changed
        function signature(m) {
            let s = 0;
            for (let i = 0; i < m.f.length; i++) s += (Number(m.re[i]) || 0) + 2 * (Number(m.im[i]) || 0);
            return `${m.f.length}:${m.f[0]}:${m.f[m.f.length - 1]}:${s.toPrecision(12)}`;
        }

        function fitSettings(cancel) {
            const s = value();
            const lo = loIn.value === "" ? null : Number(loIn.value), hi = hiIn.value === "" ? null : Number(hiIn.value);
            if ((lo !== null && !(lo >= 0)) || (hi !== null && !(hi > 0)) || (lo !== null && hi !== null && !(lo < hi)))
                return {error: "The region's ends: from below to, in Hz"};
            const fp = parseRoots(fixedP.value), fz = parseRoots(fixedZ.value);
            if (fp.error) return {error: "Fixed poles: " + fp.error};
            if (fz.error) return {error: "Fixed zeros: " + fz.error};
            return {...s, f_lo: lo, f_hi: hi, cancel: !!cancel, fixed_poles: fp.roots, fixed_zeros: fz.roots};
        }

        // Fit (cancel: Fixed Order's Cancel pairs), or with refine the page's Refine (interfaces.md, Section 13.8): the
        // table shown's roots not marked fixed are the start, its fixed ones stay fixed, and the result replaces it
        function startFit(cancel, refine = false) {
            const m = measurement();
            if (!m) { setStatus("Pick a measurement in the list first", "warning"); return; }
            const s = fitSettings(cancel);
            if (s.error) { setStatus(s.error, "warning"); return; }
            const msg = {type: "fra", action: "fit", f: m.f, re: m.re, im: m.im, snr_db: m.snr, settings: s};
            const t = refine ? shownTable() : null;
            if (refine) {
                if (!t) { setStatus("No table to refine", "warning"); return; }
                const split = side => {
                    const marks = t[side === "poles" ? "pole_fixed" : "zero_fixed"] || [];
                    const out = {fixed: [], free: []};
                    t[side].forEach((r, i) => (marks[i] ? out.fixed : out.free).push(r));
                    return out;
                };
                const ps = split("poles"), zs = split("zeros");
                s.fixed_poles = ps.fixed;
                s.fixed_zeros = zs.fixed;
                s.cancel = false;
                msg.start = {poles: ps.free, zeros: zs.free, delay: t.delay || 0};
            }
            const id = ++requestId;
            msg.id = id;
            if (!send(msg)) { setStatus("The gateway is not connected", "error"); return; }
            pending = {id, entryId: m.entry.id, no: m.entry.no, sig: signature(m), settings: s, steps: 0,
                       refine, target: view.which, relative: m.relative || null, shown_db: m.shown_db || 0,
                       picked: m.picked ? m.picked.id : null};
            setStatus(refine ? `Refining the ${view.which === "fit" ? `fit of #${m.entry.no}` :
                `table ${view.which === "t1" ? 1 : 2}`}…` : `Fitting #${m.entry.no}…`);
            stopBtn.disabled = false;
            showSetup();
            refresh();
        }

        function onProgress(msg) {
            if (!pending || msg.id !== pending.id) return;
            pending.steps++;
            const sc = Number.isFinite(msg.score) ? `, score ${+msg.score.toPrecision(3)}` : "";
            setStatus(`Fitting #${pending.no}: ${msg.poles} poles, ${msg.zeros} zeros${sc} (fit ${pending.steps})`);
        }

        function onReply(msg) {
            if (!pending || msg.id !== pending.id) return;
            const p = pending;
            pending = null;
            stopBtn.disabled = true;
            showSetup();
            if (!msg.ok) {
                setStatus(msg.error === "cancelled" ? `The fit of #${p.no} stopped` : `#${p.no}: ${msg.error}`,
                          msg.error === "cancelled" ? "" : "error");
                refresh();
                return;
            }
            const fit = {gain: msg.gain, delay: msg.delay, poles: msg.poles, zeros: msg.zeros,
                         pole_fixed: msg.pole_fixed, zero_fixed: msg.zero_fixed, why: msg.why, steps: msg.steps,
                         cancelled: msg.cancelled, free_poles: msg.free_poles, free_zeros: msg.free_zeros,
                         chi2_nu: msg.chi2_nu, score: msg.score, es_db: msg.es_db, ns_db: msg.ns_db,
                         points: msg.points, region: [msg.f_lo, msg.f_hi], settings: msg.settings,
                         signature: p.sig, made_at: Date.now(), shown_db: p.shown_db,
                         ...(p.relative ? {relative_to: p.relative} : {})};
            const e = entryOf(p.entryId);
            if (!e) { setStatus(`#${p.no} was deleted before its fit came`, "warning"); return; }
            if (p.refine && p.target !== "fit") {
                tables[p.target] = {gain: fit.gain, delay: fit.delay, poles: fit.poles, zeros: fit.zeros,
                                    pole_fixed: fit.pole_fixed, zero_fixed: fit.zero_fixed, region: fit.region,
                                    shown_db: p.shown_db, ...(p.relative ? {relative_to: p.relative} : {})};
                saveTables();
                view.which = p.target;
                setTable(`Table ${p.target === "t1" ? 1 : 2} refined from its roots`);
            } else {
                FraHistory.setFit(p.entryId, fit);
                view.which = "fit";
                setTable(p.refine ? "The fit refined from its roots" : "");
                // fitted while a fit of the list was picked: the measurement is picked again, so that its new fit,
                // not the entry's table, is the one shown (Section 146.5, case 4a)
                if (p.picked !== null) pickEntry(p.entryId);
            }
            whichSel.value = view.which;
            saveView();
            refresh();  // which shows the measurement's own fit's summary: a refined free table's replaces it
            if (p.refine && p.target !== "fit") setStatus(summary(fit, measurement()));
            changed();
        }

        // ---- the overlay and the list entry ----
        function synthesizedResult(t, f) {
            const h = synth(t, f);
            const d = dbDeg(h);
            return {rows: [f, d.db, d.deg], unwrapped_phase_deg: d.unwrapped};
        }
        function overlay() {
            if (!view.show) return null;
            const m = measurement(), t = shownTable();
            if (!m || !t || !m.f.length || t.listEntry) return null;  // a fit of the list is drawn as its own entry
            const pos = m.f.filter(x => x > 0);
            if (!pos.length) return null;
            const lo = Math.min(...pos), hi = Math.max(...pos);
            const f = [];
            for (let i = 0; i < OVERLAY_POINTS; i++) f.push(lo * (hi / lo) ** (i / (OVERLAY_POINTS - 1)));
            const label = view.which === "fit" ? `fit #${m.entry.no}` : `table ${view.which === "t1" ? 1 : 2}`;
            // the page makes it a model of the measurement as measured (measuredModel) and shows it as the measurement;
            // band: the region the table was fitted over, which the page shades while the overlay is shown
            return {result: {...synthesizedResult(t, f), reference: -1, normalized: false, method: "stepped"}, label,
                    table: {gain: t.gain, delay: t.delay, poles: t.poles, zeros: t.zeros},
                    relative_to: t.relative_to || null, shown_db: t.shown_db || 0, band: entryBandOf(t)};
        }
        // The table shown as a list entry, at the measurement's frequencies, made a model of the measurement as
        // measured (measuredModel: its shown_db taken off, a reference it was fitted relative to multiplied in), as every
        // entry of the list is a measurement as measured: shown as the measurement was when the table was fitted, it is
        // the table's own response.
        function addToList() {
            const m = measurement(), t = shownTable();
            if (!m || !t) return;
            const r = measuredModel(t, synthesizedResult(t, m.f));
            if (!r) {
                setTable(`#${t.relative_to.no}, the reference this table was fitted against, is gone: not added`,
                         "warning");
                return;
            }
            const rel = t.relative_to ? ` relative to #${t.relative_to.no}, times #${t.relative_to.no}` : "";
            // the band it was fitted over, in its name and kept with it (Section 146.5, case 1a): so that a
            // measurement's fits over several bands are told apart, each drawn solid in its band, its band shaded
            const band = entryBandOf(t);
            const name = (view.which === "fit" ? `fit of #${m.entry.no}` : `table ${view.which === "t1" ? 1 : 2}`) +
                (band ? `, ${bandText(band[0], band[1])}` : "") + rel;
            const fit = view.which === "fit" ? entryFit() : null;
            const outcome = fit ? {why: fit.why, free_poles: fit.free_poles, free_zeros: fit.free_zeros,
                                   chi2_nu: fit.chi2_nu, steps: fit.steps, cancelled: fit.cancelled,
                                   signature: fit.signature, made_at: fit.made_at} : null;
            const result = {type: "fra_result", run: 0, method: "stepped", output: m.entry.result.output ?? 0,
                            response: m.entry.result.response ?? 0, reference: -1, normalized: false, stored_only: true,
                            synthesized: {name, from: m.entry.no, from_id: m.entry.id,
                                          table: {gain: t.gain, delay: t.delay, poles: t.poles, zeros: t.zeros},
                                          ...(band ? {region: band} : {}), shown_db: t.shown_db || 0,
                                          ...(outcome ? {outcome} : {}),
                                          ...(t.relative_to ? {relative_to: t.relative_to} : {})},
                            rows: r.rows, unwrapped_phase_deg: r.unwrapped_phase_deg};
            // picked at once, so that its band shows and this dialog shows its table (Section 146.6)
            const entry = FraHistory.addOwn(`synth:${Date.now()}:${Math.random().toString(36).slice(2, 8)}`,
                                            Date.now(), result, false, true);
            // the new entry is shown normalized at 1 kHz when the measurement it comes from is
            const norm = entry && shareNorm ? shareNorm(m.entry, entry) : false;
            setTable(`Added to the list and picked: the response of the ${name}${rel ? "," : ""} at #${m.entry.no}'s ` +
                     `${m.f.length} frequencies` +
                     (norm ? `, 1k Norm as #${m.entry.no}` : ""));
        }

        // ---- events ----
        fitBtn.addEventListener("click", () => startFit(false));
        refineBtn.addEventListener("click", () => startFit(false, true));
        pairsBtn.addEventListener("click", () => startFit(true));
        stopBtn.addEventListener("click", () => { if (pending) send({type: "fra", action: "fit_cancel"}); });
        whichSel.value = view.which;
        formSel.value = view.form;
        scaleIn.value = String(view.scale);
        showBox.checked = view.show !== false;
        mapSel.value = PoleZero.MODES.some(([v]) => v === view.map) && view.map !== "z" ? view.map : "log";
        whichSel.addEventListener("change", () => {
            view.which = whichSel.value;
            saveView();
            setTable("");
            refresh();
            changed();
        });
        formSel.addEventListener("change", () => { view.form = formSel.value; saveView(); renderTable(); });
        scaleIn.addEventListener("change", () => {
            const v = Number(scaleIn.value);
            if (scaleIn.value !== "" && Number.isFinite(v) && v > 0) { view.scale = v; saveView(); renderTable(); }
        });
        showBox.addEventListener("change", () => { view.show = showBox.checked; saveView(); changed(); });
        beyondBox.checked = view.beyond !== false;
        beyondBox.addEventListener("change", () => { view.beyond = beyondBox.checked; saveView(); changed(); });
        // the region from the frequency plots' zoomed view, or emptied when they are not zoomed; no view changes
        fromViewBtn.addEventListener("click", () => {
            const g = regionFromView(zoomView());
            loIn.value = g ? String(g[0]) : "";
            hiIn.value = g ? String(g[1]) : "";
            setStatus(g ? `The region from the view: ${bandText(g[0], g[1])}` :
                "The plots are not zoomed: the region is the measurement's own span");
        });
        // the frequency plots zoomed to the band of the table shown, one more step for their Undo
        zoomBandBtn.addEventListener("click", () => {
            const band = shownTable() ? entryBandOf(shownTable()) : null;
            const v = band ? zoomAround(band[0], band[1]) : null;
            if (v) zoomTo(v[0], v[1]);
        });
        mapSel.addEventListener("change", () => {
            view.map = mapSel.value;
            saveView();
            if (mapZoom) mapZoom.reset();
            drawMap(shownTable());
        });
        const copyTo = key => {
            const t = shownTable();
            if (!t) return;
            const [lo, hi] = bandOf(t);
            tables[key] = {gain: t.gain, delay: t.delay, poles: t.poles.slice(), zeros: t.zeros.slice(),
                           pole_fixed: (t.pole_fixed || t.poles.map(() => false)).slice(),
                           zero_fixed: (t.zero_fixed || t.zeros.map(() => false)).slice(),
                           region: Number.isFinite(lo) ? [lo, hi] : undefined, shown_db: t.shown_db || 0,
                           ...(t.relative_to ? {relative_to: {...t.relative_to}} : {})};
            saveTables();
            view.which = key;
            whichSel.value = key;
            saveView();
            setTable(`Copied into table ${key === "t1" ? 1 : 2}`);
            refresh();
            changed();
        };
        copy1.addEventListener("click", () => copyTo("t1"));
        copy2.addEventListener("click", () => copyTo("t2"));
        const addRoot = side => {
            if (!editable()) return;
            // a table begun empty belongs to the data as shown now: their shown_db and reference (Section 115)
            const m = measurement();
            const t = tables[view.which] && validTable(tables[view.which]) ? tables[view.which] :
                {gain: 1, delay: 0, poles: [], zeros: [], shown_db: m && m.shown_db ? m.shown_db : 0,
                 ...(m && m.relative ? {relative_to: m.relative} : {})};
            const [lo, hi] = bandOf(t);
            const f = Number.isFinite(lo) ? Math.sqrt(lo * hi) : 1000;  // a real root at the band's middle
            const key = side === "poles" ? "pole_fixed" : "zero_fixed";
            change({...t, [side]: t[side].concat([[-+f.toPrecision(3), 0]]),
                    [key]: (t[key] || t[side].map(() => false)).concat([false])});
        };
        addPole.addEventListener("click", () => addRoot("poles"));
        addZero.addEventListener("click", () => addRoot("zeros"));
        addBtn.addEventListener("click", addToList);
        const saveTable = kind => {
            const m = measurement(), t = shownTable();
            if (!m || !t) return;
            const own = view.which === "fit", listed = t.listEntry || null;
            const name = listed ? `#${listed.no}, the ${synthesizedName(listed.result)}` :
                own ? `the fit of #${m.entry.no}` : `table ${view.which === "t1" ? 1 : 2}`;
            const stem = listed ? `fra_${m.entry.no}_fit_${listed.no}` :
                `fra_${m.entry.no}_${own ? "fit" : view.which === "t1" ? "table1" : "table2"}`;
            const r = saveScript(kind, m.entry, t, name, stem);
            setTable(r.error ? `${r.error}: not saved` : `Saved ${r.name}`, r.error ? "warning" : "");
        };
        saveM.addEventListener("click", () => saveTable("m"));
        savePy.addEventListener("click", () => saveTable("py"));
        closeBtn.addEventListener("click", () => dlg.close());
        document.addEventListener("keydown", e => {
            if (e.key !== "Escape" || e.defaultPrevented) return;
            if (dlg.open) dlg.close();
        });

        function open() {
            if (dlg.open) return;
            dlg.show();
            const w = dlg.offsetWidth || 480, width = globalThis.innerWidth || 1280;
            dlg.style.left = `${Math.max(8, width - w - 16)}px`;
            dlg.style.top = "56px";
            refresh();
        }

        showSetup();
        return {value, set, onChange: fn => listeners.push(fn), open, close: () => { if (dlg.open) dlg.close(); },
                refresh, onReply, onProgress, overlay, beyond: () => view.beyond !== false, synthesizedName, math};
    }

    // The list's words for a synthesized entry: "fit of #5" or "table 1".
    function synthesizedName(r) {
        return r && r.synthesized && typeof r.synthesized.name === "string" ? r.synthesized.name : "";
    }

    return {mount, math, synthesizedName, DEFAULTS};
})();

if (typeof module !== "undefined" && module.exports) module.exports = FraFit;
