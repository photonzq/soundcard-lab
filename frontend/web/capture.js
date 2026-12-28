// The picture of a plot panel (framework_plan.md, Section 170; interfaces.md, Section 9.15). A right-click on a plot
// takes the picture at once and opens a small menu that saves it (a download), copies it (where the browser allows the
// clipboard) or keeps it in the data folder (pictures/, through POST /api/data/upload). Shift with the right-click
// leaves the browser's own menu.
//
// The picture is what the plot's canvases hold, copied at their places into one canvas at the display's density and in
// its theme (the user's choice: as shown), under a bar that the capture writes in a small font: the page's name, the
// panel's title and the time, the heading's values as shown, and the cursor's readout. A right-click in a margin gives
// a picture without the cursor: the capture sends the canvas a pointerleave of its own, which every page answers by
// hiding its cursor, and copies after the page's next drawing; a cursor the user has pinned stays, as the page draws
// it. The cursor's lines that a page lays over the plot in HTML (the main page's scope and spectrum, and over a WebGL
// plot area) are drawn by the capture at their places; those a page draws on the canvas are in the copy already.
//
// Every plot registers itself in globalThis.ScmPlots (plot.js and lockin.js, the two Plot classes), with its canvas,
// its margins m, its plot area's size pw and ph, and, for a plot area that WebGL draws, glArea (sgramgl.js), whose
// repaint() draws its last frame again so that it is copied in the task that drew it.
"use strict";

(function () {
    const BAR_FONT_PX = 11;        // the bar's small font, CSS pixels
    const BAR_LINE_PX = 15;        // its line height
    const BAR_PAD_PX = 4;          // above and below its lines, and at its left
    const MARGIN_WAIT_MS = 400;    // the longest wait for the page's drawing after a margin's right-click
    const PICTURES_DIR = "pictures";  // the data folder's subfolder for the pictures kept there

    const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    const plots = () => globalThis.ScmPlots || [];
    const plotOf = canvas => plots().find(P => P.canvas === canvas) || null;

    // Visible as shown: not hidden, not display: none, not visibility: hidden (the heading's slot-hidden marks).
    function shown(el) {
        if (!el || el.hidden) return false;
        if (typeof el.checkVisibility === "function")
            return el.checkVisibility({visibilityProperty: true, checkVisibilityCSS: true});
        const s = getComputedStyle(el);
        return s.display !== "none" && s.visibility !== "hidden" && el.getClientRects().length > 0;
    }
    const textOf = el => (el.textContent || "").replace(/\s+/g, " ").trim();

    // The panel of a plot: its heading (the last .plot-head before the canvas within the nearest ancestor that holds
    // one) and the container in which the plot's readouts are looked for.
    function panelOf(canvas) {
        for (let a = canvas.parentElement; a && a !== document.documentElement; a = a.parentElement) {
            const heads = [...a.querySelectorAll(".plot-head")]
                .filter(h => h.compareDocumentPosition(canvas) & Node.DOCUMENT_POSITION_FOLLOWING);
            if (heads.length) return {head: heads[heads.length - 1], box: a};
        }
        return {head: null, box: canvas.parentElement};
    }

    // The heading's values as shown: the elements of class value or accent-text (marks such as "filtered") and those
    // marked data-capture, visible and not empty; not what lies in buttons, links, labels, lists or information
    // bubbles, nor an element marked data-capture="off", nor the cursor's readout, which has a line of its own. An
    // element inside one already taken is not taken again.
    function headingValues(head) {
        if (!head) return [];
        const taken = [];
        for (const el of head.querySelectorAll(".value, .accent-text, [data-capture]")) {
            if (el.dataset.capture === "off" ||
                el.closest("button, a, label, select, .info-pop, .cursor-readout, [data-capture=off]"))
                continue;
            if (taken.some(t => t.contains(el)) || !shown(el)) continue;
            if (textOf(el)) taken.push(el);
        }
        return taken.map(textOf);
    }

    // The plot's cursor readouts: the visible .cursor-readout elements of its panel in its heading (as on the FRA
    // page) or after it and before the next heading (as on the main page).
    function cursorReadouts(head, box, canvas) {
        const next = head ? [...box.querySelectorAll(".plot-head")]
            .find(h => head.compareDocumentPosition(h) & Node.DOCUMENT_POSITION_FOLLOWING) : null;
        return [...box.querySelectorAll(".cursor-readout")].filter(el => {
            if (head && !head.contains(el) && !(head.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING))
                return false;
            if (next && !(el.compareDocumentPosition(next) & Node.DOCUMENT_POSITION_FOLLOWING)) return false;
            if (!head && !(canvas.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING)) return false;
            return shown(el) && textOf(el);
        }).map(textOf);
    }

    // The canvases that show the plot: its own while it is one canvas; while it is split (framework_plan.md, Section
    // 153), the visible tiles after it, up to the next plot's own canvas: the plot area's (2D or WebGL), the four
    // margins', and the WebGL area's text over the plot area.
    function canvasesOf(P) {
        const base = P.canvas;
        if (!P.tiles && getComputedStyle(base).opacity !== "0") return [base];
        const out = [];
        for (let e = base.nextElementSibling; e; e = e.nextElementSibling) {
            if (e.tagName === "CANVAS" && !e.classList.contains("plot-tile")) break;
            if (e.tagName === "CANVAS" && shown(e)) out.push(e);
        }
        return out.length ? out : [base];
    }

    // The cursor's lines a page lays over the plot in HTML: the main page's trace-hair (its box the plot area, the
    // lines at the box's --cx and --cy) and the two lines over a WebGL plot area (sgramgl.js).
    function htmlCursorLines(P) {
        const lines = [];  // [x1, y1, x2, y2] in the page's CSS pixels
        const parent = P.canvas.parentElement;
        if (!parent) return lines;
        for (const hair of parent.querySelectorAll(":scope > .trace-hair")) {
            if (!shown(hair)) continue;
            const r = hair.getBoundingClientRect(), s = getComputedStyle(hair);
            const cx = parseFloat(s.getPropertyValue("--cx")), cy = parseFloat(s.getPropertyValue("--cy"));
            if (Number.isFinite(cx)) lines.push([r.left + cx, r.top, r.left + cx, r.bottom]);
            if (Number.isFinite(cy)) lines.push([r.left, r.top + cy, r.right, r.top + cy]);
        }
        for (let e = P.canvas.nextElementSibling; e; e = e.nextElementSibling) {
            if (e.tagName === "CANVAS" && !e.classList.contains("plot-tile")) break;
            if (!e.classList.contains("sg-gl-cursor") || !shown(e)) continue;
            const r = e.getBoundingClientRect();
            if (e.classList.contains("sg-gl-cursor-v")) lines.push([r.left, r.top, r.left, r.bottom]);
            else lines.push([r.left, r.top, r.right, r.top]);
        }
        return lines;
    }

    const two = n => String(n).padStart(2, "0");
    const dateText = t => `${t.getFullYear()}-${two(t.getMonth() + 1)}-${two(t.getDate())} ` +
                          `${two(t.getHours())}:${two(t.getMinutes())}:${two(t.getSeconds())}`;
    const stampText = t => `${t.getFullYear()}${two(t.getMonth() + 1)}${two(t.getDate())}-` +
                           `${two(t.getHours())}${two(t.getMinutes())}${two(t.getSeconds())}`;

    // The file's name: the page and the plot, as its canvas's id names it (without the page's name when the id begins
    // with it), and the time, in the characters the data folder's upload keeps (framework_plan.md, Section 86.18).
    function fileName(canvas, when) {
        const page = (location.pathname.split("/").pop() || "index").replace(/\.html?$/, "") || "index";
        const id = canvas.id || "plot";
        const stem = id === page || id.startsWith(page + "-") ? id : `${page}-${id}`;
        return `${stem}-${stampText(when)}.png`.replace(/[^A-Za-z0-9._-]/g, "_");
    }

    // The bar's lines: the page's name, the panel's title and the time; the heading's values; the cursor's readout.
    function barLines(P, when) {
        const {head, box} = panelOf(P.canvas);
        const title = head ? textOf(head.querySelector("h2") || head) : "";
        const first = [document.title, title, dateText(when)].filter(Boolean).join("  ·  ");
        const lines = [{text: first, colour: css("--text") || "#000"}];
        const values = headingValues(head);
        if (values.length) lines.push({text: values.join("   "), colour: css("--text2") || "#555"});
        // a page's own account of the plot (P.captureInfo: {settings, shown}; the main page's scope, spectrum and
        // spectrogram, framework_plan.md, Section 170.7); a page that gives none, or fails to, gives no line
        let info = null;
        try { info = typeof P.captureInfo === "function" ? P.captureInfo() : null; } catch (_) { info = null; }
        if (info && info.settings) lines.push({text: "Settings: " + info.settings, colour: css("--text2") || "#555"});
        if (info && info.shown) lines.push({text: "Shown: " + info.shown, colour: css("--text2") || "#555"});
        const cursor = cursorReadouts(head, box, P.canvas);
        if (cursor.length) lines.push({text: "Cursor: " + cursor.join("   "), colour: css("--text2") || "#555"});
        return lines;
    }

    function fit(g, text, width) {
        if (g.measureText(text).width <= width) return text;
        let lo = 0, hi = text.length;
        while (lo < hi) {  // the longest start that fits with the ellipsis
            const mid = (lo + hi + 1) >> 1;
            if (g.measureText(text.slice(0, mid) + "…").width <= width) lo = mid; else hi = mid - 1;
        }
        return text.slice(0, lo) + "…";
    }

    // The picture: the bar, then the plot's canvases at their places, then the HTML cursor's lines; at the display's
    // density (devicePixelRatio), the plot area under low-power drawing enlarged from its own.
    function compose(P, when) {
        const base = P.canvas, b = base.getBoundingClientRect();
        const s = globalThis.devicePixelRatio || 1;
        const lines = barLines(P, when);
        const barH = 2 * BAR_PAD_PX + lines.length * BAR_LINE_PX;
        const out = document.createElement("canvas");
        out.width = Math.max(1, Math.round(b.width * s));
        out.height = Math.max(1, Math.round((b.height + barH) * s));
        const g = out.getContext("2d", {alpha: false});
        const backdrop = typeof ScmDisplay !== "undefined" && ScmDisplay.backdropOf ? ScmDisplay.backdropOf(base)
                                                                                   : css("--plot") || "#fff";
        g.fillStyle = backdrop;
        g.fillRect(0, 0, out.width, out.height);
        g.save();
        g.scale(s, s);
        g.font = `${BAR_FONT_PX}px ${getComputedStyle(document.body).fontFamily}`;
        g.textBaseline = "middle";
        lines.forEach((ln, k) => {
            g.fillStyle = ln.colour;
            g.fillText(fit(g, ln.text, b.width - 2 * BAR_PAD_PX), BAR_PAD_PX, BAR_PAD_PX + (k + 0.5) * BAR_LINE_PX);
        });
        g.restore();
        if (P.glArea && typeof P.glArea.repaint === "function") P.glArea.repaint();  // copied in this task
        g.imageSmoothingQuality = "high";  // a plot area under low-power drawing, enlarged as the browser enlarges it
        for (const cv of canvasesOf(P)) {
            const r = cv.getBoundingClientRect();
            if (r.width <= 0 || r.height <= 0) continue;
            g.drawImage(cv, (r.left - b.left) * s, (r.top - b.top + barH) * s, r.width * s, r.height * s);
        }
        const hair = htmlCursorLines(P);
        if (hair.length) {
            g.save();
            g.scale(s, s);
            g.translate(-b.left, barH - b.top);
            g.strokeStyle = css("--text2") || "#555";
            g.lineWidth = 1;
            g.setLineDash([3, 3]);
            g.beginPath();
            for (const [x1, y1, x2, y2] of hair) {
                const vx = x1 === x2, ox = vx ? 0.5 : 0, oy = vx ? 0 : 0.5;
                g.moveTo(Math.round(x1) + ox, Math.round(y1) + oy);
                g.lineTo(Math.round(x2) + ox, Math.round(y2) + oy);
            }
            g.stroke();
            g.restore();
        }
        return {canvas: out, name: fileName(base, when), lines: lines.map(l => l.text), barHeight: barH, scale: s};
    }

    // The picture of plot P, a right-click at (x, y) in the canvas's CSS pixels: with the cursor where the click lies
    // in the plot area, without it in a margin.
    async function take(P, x, y) {
        const inPlot = x >= P.m.l && x <= P.m.l + P.pw && y >= P.m.t && y <= P.m.t + P.ph;
        if (!inPlot) {
            P.canvas.dispatchEvent(new PointerEvent("pointerleave", {pointerType: "mouse"}));
            if (typeof ScmDisplay !== "undefined" && ScmDisplay.nextDraw) await ScmDisplay.nextDraw(MARGIN_WAIT_MS);
            else await new Promise(r => setTimeout(r, 100));
        }
        return compose(P, new Date());
    }

    const toPng = c => new Promise((resolve, reject) =>
        c.toBlob(blob => (blob ? resolve(blob) : reject(new Error("the browser made no PNG"))), "image/png"));
    const canCopy = () => globalThis.isSecureContext && navigator.clipboard &&
                          typeof navigator.clipboard.write === "function" && typeof ClipboardItem === "function";

    // ---- the menu ---------------------------------------------------------------------------------------------------
    let menu = null, picture = null, ticket = 0;

    function say(text) {
        const p = menu.querySelector(".capture-msg");
        p.textContent = text;
        p.title = text;
    }

    function close() {
        if (menu && menu.matches(":popover-open")) menu.hidePopover();
        picture = null;
    }

    function ensureMenu() {
        if (menu) return menu;
        menu = document.createElement("div");
        menu.className = "capture-menu";
        menu.setAttribute("popover", "manual");
        menu.setAttribute("role", "menu");
        menu.setAttribute("aria-label", "Picture of the plot");
        menu.innerHTML =
            '<button type="button" role="menuitem" data-do="save">Save picture</button>' +
            '<button type="button" role="menuitem" data-do="copy">Copy picture</button>' +
            '<button type="button" role="menuitem" data-do="data">Save to the data folder</button>' +
            '<p class="small capture-msg" role="status"></p>';
        document.body.append(menu);
        menu.addEventListener("click", e => {
            const b = e.target.closest("button[data-do]");
            if (b && picture) act(b.dataset.do, picture);
        });
        menu.addEventListener("contextmenu", e => e.preventDefault());
        document.addEventListener("keydown", e => { if (e.key === "Escape") close(); });
        document.addEventListener("pointerdown", e => { if (!menu.contains(e.target)) close(); }, true);
        addEventListener("blur", close);
        return menu;
    }

    function place(x, y) {
        menu.style.left = "0px";
        menu.style.top = "0px";
        const r = menu.getBoundingClientRect();
        menu.style.left = Math.max(4, Math.min(x, innerWidth - r.width - 4)) + "px";
        menu.style.top = Math.max(4, Math.min(y, innerHeight - r.height - 4)) + "px";
    }

    async function act(what, pic) {
        try {
            if (what === "copy") {
                // The write starts in the click itself, the PNG given as a promise that the clipboard waits for:
                // Safari takes a write only during the click's gesture (WebKit, "Async Clipboard API",
                // webkit.org/blog/10855, Security and Privacy) and would refuse one made after waiting for the PNG.
                // A promise as the value is the W3C Clipboard API's ClipboardItemData; Chrome takes it from 98,
                // Firefox from 127, Safari from 13.1 (MDN's browser-compat-data; framework_plan.md, Section 171.3).
                await navigator.clipboard.write([new ClipboardItem({"image/png": toPng(pic.canvas)})]);
                say("Copied to the clipboard.");
                return;
            }
            const blob = await toPng(pic.canvas);
            if (what === "save") {
                const a = document.createElement("a");
                a.href = URL.createObjectURL(blob);
                a.download = pic.name;
                document.body.append(a);
                a.click();
                a.remove();
                setTimeout(() => URL.revokeObjectURL(a.href), 60000);
                say(`Sent to the browser's downloads as ${pic.name}.`);
            } else if (what === "data") {
                const url = `/api/data/upload?dir=${encodeURIComponent(PICTURES_DIR)}&name=${encodeURIComponent(pic.name)}`;
                const r = await fetch(url, {method: "POST", body: blob});
                let a = null;
                try { a = await r.json(); } catch (_) { a = null; }
                say(a && a.message ? a.message
                                   : r.ok ? `Saved to the data folder as ${PICTURES_DIR}/${pic.name}.`
                                          : `Not saved: the gateway answered ${r.status}.`);
            }
        } catch (e) {
            say(`Not done: ${e && e.message ? e.message : e}`);
        }
    }

    async function open(P, e) {
        ensureMenu();
        const mine = ++ticket;
        picture = null;
        for (const b of menu.querySelectorAll("button")) b.disabled = true;
        menu.querySelector('[data-do="copy"]').hidden = !canCopy();
        say("Taking the picture…");
        if (!menu.matches(":popover-open")) menu.showPopover();
        place(e.clientX, e.clientY);
        const r = P.canvas.getBoundingClientRect();
        let pic;
        try {
            pic = await take(P, e.clientX - r.left, e.clientY - r.top);
        } catch (err) {
            if (mine === ticket) say(`Not taken: ${err && err.message ? err.message : err}`);
            return;
        }
        if (mine !== ticket || !menu.matches(":popover-open")) return;  // a newer right-click, or closed meanwhile
        picture = pic;
        for (const b of menu.querySelectorAll("button")) b.disabled = false;
        say(pic.name);
    }

    document.addEventListener("contextmenu", e => {
        if (e.shiftKey || !(e.target instanceof HTMLCanvasElement)) return;  // Shift: the browser's own menu
        const P = plotOf(e.target);
        if (!P) return;
        e.preventDefault();
        open(P, e);
    });

    // for the checks (frontend/checks/capture_check.py): the picture of the plot on `canvas`, as a right-click at
    // (x, y) in its CSS pixels would take it, with its PNG as a data URL
    globalThis.ScmCapture = {
        async take(canvas, x, y) {
            const P = plotOf(canvas);
            if (!P) throw new Error("not a plot's canvas");
            const pic = await take(P, x, y);
            return {...pic, url: pic.canvas.toDataURL("image/png"), width: pic.canvas.width, height: pic.canvas.height};
        },
        fileName, plots,
    };
})();
