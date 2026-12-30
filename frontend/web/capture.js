// The picture of a plot panel (framework_plan.md, Section 170; interfaces.md, Section 9.15). A right-click on a plot
// takes the picture at once and opens a small menu that saves it (a download), copies it (where the browser allows the
// clipboard) or keeps it in the data folder (pictures/, through POST /api/data/upload), saying so while it works.
// Shift with the right-click leaves the browser's own menu.
//
// The picture is what the plot's canvases hold, copied at their places into one canvas at the display's density and in
// its theme (the user's choice: as shown), under a bar that the capture writes in a small font: the page's name, the
// panel's title and the time, the heading's values as shown, and the cursor's readout. A right-click in a margin gives
// a picture without the cursor: the capture sends the canvas a pointerleave of its own, which every page answers by
// hiding its cursor, and copies after the page's next drawing; a cursor the user has pinned stays, as the page draws
// it. The cursor's lines that a page lays over the plot in HTML (the main page's scope and spectrum, and over a WebGL
// plot area) are drawn by the capture at their places; those a page draws on the canvas are in the copy already. So is
// the text a page lays over the plot in HTML and marks data-plot-text (the 3D waterfall's labels over a WebGL plot area).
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
    // The wait before the menu's progress bar shows while a picture is saved, copied or uploaded: about 300 ms, the
    // user's choice, so that a fast save shows the line's text alone (framework_plan.md, Sections 170.11 and 170.12)
    const PROGRESS_DELAY_MS = 300;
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

    // The text a page lays over the plot in HTML, marked data-plot-text, in the canvas's parent: the 3D waterfall's
    // labels inside a plot area that WebGL draws (waterfall.js, labelAdd), which no canvas holds (framework_plan.md,
    // Section 170.13). Each with its box in the page's CSS pixels, its font and its colour as shown.
    function htmlTexts(P) {
        const parent = P.canvas.parentElement;
        if (!parent) return [];
        return [...parent.querySelectorAll(":scope > [data-plot-text]")].filter(e => shown(e) && textOf(e))
            .map(e => { const s = getComputedStyle(e);
                        return {text: textOf(e), box: e.getBoundingClientRect(), font: s.font, colour: s.color}; });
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
    // Also the picture's title for its PNG: the page's name and the panel's title.
    function barLines(P, when) {
        const {head, box} = panelOf(P.canvas);
        const title = head ? textOf(head.querySelector("h2") || head) : "";
        const first = [document.title, title, dateText(when)].filter(Boolean).join("  ·  ");
        const named = [document.title, title].filter(Boolean).join(" · ");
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
        return {lines, title: named};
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
        const {lines, title} = barLines(P, when);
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
        // the page's text over the plot, its font box centred in the element's box as the page lays a line out; drawn
        // on a transparent canvas first, whose text the browser smooths in grey as it does the page's text and the
        // plots' own canvases, where the picture's opaque canvas would give it coloured fringes
        const texts = htmlTexts(P);
        if (texts.length) {
            const layer = document.createElement("canvas");
            layer.width = out.width;
            layer.height = out.height;
            const t2 = layer.getContext("2d");
            t2.scale(s, s);
            t2.translate(-b.left, barH - b.top);
            t2.textAlign = "left";
            t2.textBaseline = "alphabetic";
            for (const t of texts) {
                t2.font = t.font;
                t2.fillStyle = t.colour;
                const m = t2.measureText(t.text);
                const asc = m.fontBoundingBoxAscent, desc = m.fontBoundingBoxDescent;
                const y = Number.isFinite(asc) && Number.isFinite(desc)
                    ? t.box.top + (t.box.height - asc - desc) / 2 + asc : t.box.bottom - 0.25 * t.box.height;
                t2.fillText(t.text, t.box.left, y);
            }
            g.drawImage(layer, 0, 0);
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
        // the PNG's text, as the picture is taken (below): the title, the moment, the bar's other lines, the device
        const text = [["Title", title], ["Creation Time", rfc3339(when)],
                      ["Description", lines.slice(1).map(l => l.text).join("\n")], ["Source", sourceText()]];
        return {canvas: out, name: fileName(base, when), lines: lines.map(l => l.text), barHeight: barH, scale: s,
                when, text};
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

    // ---- the PNG's text ---------------------------------------------------------------------------------------------
    // The browser's PNG holds the image alone (IHDR, IDAT, IEND; framework_plan.md, Section 170.8). The page writes
    // into it, in any browser, what the user chose (Section 170.9): the standard's Title (the page's name and the
    // panel's title), Creation Time (the picture's moment), Description (the bar's other lines, one a line) and Source
    // (the input device and its rate), and a tIME. From W3C, "Portable Network Graphics (PNG) Specification (Third
    // Edition)", Recommendation of 24 June 2025, https://www.w3.org/TR/2025/REC-png-3-20250624/:
    // - the signature is 89 50 4E 47 0D 0A 1A 0A, then the chunks from IHDR to IEND (Section 5.2);
    // - a chunk is its data's length (4 bytes, the most significant first), its type (4 letters), its data, and the CRC
    //   of type and data (Section 5.3, Table 5); the CRC's own references are at its code below;
    // - iTXt (Section 11.3.3.4): the keyword, a zero byte, the compression flag 0 (not compressed) and the method 0,
    //   the language tag (empty: unspecified) and a zero byte, the translated keyword (empty) and a zero byte, then the
    //   text in UTF-8, its lines ended by a line feed alone; no zero byte in it, and the other control characters
    //   (01-09, 0B-1F, 7F-9F) discouraged, so each is written as a space. iTXt is the one the standard recommends for
    //   all text (Section 11.3.3.1), and the bar's text is not all Latin-1 ("·", "µ", "Ω"), which tEXt would need;
    // - Title, Description, Creation Time and Source are the standard's own keywords (Section 11.3.3.1, Table 21);
    //   Creation Time in RFC 3339's date-time, which it prefers (G. Klyne and C. Newman, RFC 3339, "Date and Time on
    //   the Internet: Timestamps", https://www.rfc-editor.org/rfc/rfc3339, Section 5.6: date-time = full-date "T"
    //   full-time, full-time = partial-time time-offset; here time-numoffset, the local offset, as "-05:00");
    // - tIME (Section 11.3.5.1, Table 26): the year in 2 bytes, then the month, day, hour, minute and second, in UTC;
    //   the time of the image's last change, here the picture's moment, since nothing changes it after;
    // - iTXt and tIME may stand anywhere between IHDR and IEND, tIME once (Section 5.6, Table 7), and small text chunks
    //   are recommended before IDAT (Section 12.9): they go right after IHDR. A tIME the browser wrote is kept and none
    //   added.
    // One departure: Section 12.9 asks encoders to discourage lines longer than 79 code points; the Description keeps
    // the bar's lines whole, which can be longer.
    const SIGNATURE = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];  // Section 5.2
    // The chunk's CRC. Definition: the PNG specification above, Section 5.5 "CRC algorithm"
    // (https://www.w3.org/TR/2025/REC-png-3-20250624/#5CRC-algorithm): the CRC of ISO 3309 and ITU-T V.42 with the
    // polynomial x^32 + x^26 + x^23 + x^22 + x^16 + x^12 + x^11 + x^10 + x^8 + x^7 + x^5 + x^4 + x^2 + x + 1 (that of
    // gzip, RFC 1952), the register started at all ones, each byte taken from its least significant bit, the result
    // complemented. Code: a line-by-line port of the specification's Annex D "Sample CRC implementation"
    // (https://www.w3.org/TR/2025/REC-png-3-20250624/#D-CRCAppendix): CRC_TABLE is its make_crc_table (the constant
    // 0xedb88320L, the polynomial with its bits reversed, the order in which the bytes are taken), the loop in crc32
    // is its update_crc (c = crc_table[(c ^ buf[n]) & 0xff] ^ (c >> 8)), and crc32 as a whole its crc() (started at
    // 0xffffffffL, the result XORed with 0xffffffffL). The only change is JavaScript's: >>> for C's unsigned >>, and a
    // final >>> 0 to read the 32 bits as unsigned. The same CRC is CRC-32/ISO-HDLC in G. Cook's "Catalogue of
    // parametrised CRC algorithms with 17 bits or more" (https://reveng.sourceforge.io/crc-catalogue/17plus.htm,
    // #crc.cat.crc-32-iso-hdlc): poly 0x04c11db7, init 0xffffffff, refin and refout true, xorout 0xffffffff, check
    // 0xcbf43926 (the CRC of the ASCII "123456789"), the value frontend/checks/capture_png_text_check.js tests with
    // Node's zlib.crc32.
    const CRC_TABLE = (() => {  // Annex D, make_crc_table
        const t = new Uint32Array(256);
        for (let n = 0; n < 256; n++) {
            let c = n;
            for (let k = 0; k < 8; k++) c = c & 1 ? (0xedb88320 ^ (c >>> 1)) >>> 0 : c >>> 1;
            t[n] = c;
        }
        return t;
    })();
    function crc32(bytes) {  // Annex D, crc(): update_crc from 0xffffffff, then XOR 0xffffffff
        let c = 0xffffffff;
        for (let k = 0; k < bytes.length; k++) c = CRC_TABLE[(c ^ bytes[k]) & 0xff] ^ (c >>> 8);
        return (c ^ 0xffffffff) >>> 0;
    }
    function chunk(type, data) {
        const out = new Uint8Array(12 + data.length), view = new DataView(out.buffer);
        view.setUint32(0, data.length);  // DataView writes the most significant byte first
        for (let k = 0; k < 4; k++) out[4 + k] = type.charCodeAt(k);
        out.set(data, 8);
        view.setUint32(8 + data.length, crc32(out.subarray(4, 8 + data.length)));
        return out;
    }
    const plainText = s => String(s).replace(/[\u0000-\u0009\u000b-\u001f\u007f-\u009f]/g, " ");
    function itxt(keyword, text) {  // keyword: one of the standard's, ASCII
        const k = new TextEncoder().encode(keyword), t = new TextEncoder().encode(plainText(text));
        const data = new Uint8Array(k.length + 5 + t.length);  // zero-filled: the five bytes after the keyword
        data.set(k, 0);
        data.set(t, k.length + 5);
        return chunk("iTXt", data);
    }
    function timeChunk(when) {
        const data = new Uint8Array(7);
        new DataView(data.buffer).setUint16(0, when.getUTCFullYear());
        data.set([when.getUTCMonth() + 1, when.getUTCDate(), when.getUTCHours(), when.getUTCMinutes(),
                  when.getUTCSeconds()], 2);
        return chunk("tIME", data);
    }
    function rfc3339(t) {
        const east = -t.getTimezoneOffset(), a = Math.abs(east);
        return `${t.getFullYear()}-${two(t.getMonth() + 1)}-${two(t.getDate())}T` +
               `${two(t.getHours())}:${two(t.getMinutes())}:${two(t.getSeconds())}` +
               `${east < 0 ? "-" : "+"}${two(Math.floor(a / 60))}:${two(a % 60)}`;
    }
    // the input stream of the last state the header received (header.js): its device and rate; none without one
    function sourceText() {
        const input = globalThis.ScmHeader?.input;
        if (!input || !input.device) return "";
        return input.rate > 0 ? `${input.device} (input, ${input.rate} Hz)` : `${input.device} (input)`;
    }
    // png with the chunks of fields ([keyword, text], an empty text left out) and tIME at `when` after its IHDR; png
    // as it is where it is not a PNG that starts with IHDR
    function withText(png, fields, when) {
        const v = new DataView(png.buffer, png.byteOffset, png.byteLength);
        const typeAt = at => String.fromCharCode(...png.subarray(at + 4, at + 8));
        if (png.length < 33 || SIGNATURE.some((b, k) => png[k] !== b) || typeAt(8) !== "IHDR") return png;
        const ihdrEnd = 8 + 12 + v.getUint32(8);
        let timed = false;
        for (let at = 8; at + 12 <= png.length; at += 12 + v.getUint32(at)) timed ||= typeAt(at) === "tIME";
        const added = fields.filter(([, text]) => text).map(([keyword, text]) => itxt(keyword, text));
        if (when && !timed) added.push(timeChunk(when));
        const out = new Uint8Array(png.length + added.reduce((n, c) => n + c.length, 0));
        out.set(png.subarray(0, ihdrEnd), 0);
        let at = ihdrEnd;
        for (const c of added) {
            out.set(c, at);
            at += c.length;
        }
        out.set(png.subarray(ihdrEnd), at);
        return out;
    }
    // the picture's PNG with its text
    async function pngOf(pic) {
        const blob = await toPng(pic.canvas);
        return new Blob([withText(new Uint8Array(await blob.arrayBuffer()), pic.text, pic.when)], {type: "image/png"});
    }

    // ---- the menu ---------------------------------------------------------------------------------------------------
    let menu = null, picture = null, ticket = 0, busy = null;  // busy: a save in progress, with its bar's timer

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
            '<p class="small capture-msg" role="status"></p>' +
            '<progress class="capture-progress" aria-label="Picture in progress"></progress>';
        document.body.append(menu);
        menu.addEventListener("click", e => {
            const b = e.target.closest("button[data-do]");
            if (b && picture && !busy) act(b.dataset.do, picture);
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

    // A save, a copy or an upload in progress (framework_plan.md, Section 170.12, the user's case B of 170.11): every
    // item disabled, the line saying what is done, the waiting cursor (aria-busy), and the browser's progress bar
    // without a value, in the row the menu always keeps for it, once the work has taken PROGRESS_DELAY_MS.
    function working(text) {
        for (const b of menu.querySelectorAll("button")) b.disabled = true;
        menu.setAttribute("aria-busy", "true");
        say(text);
        const bar = menu.querySelector(".capture-progress");
        busy = {timer: setTimeout(() => bar.classList.add("shown"), PROGRESS_DELAY_MS)};
    }

    // The end of it: the bar hidden and its timer stopped, and the items enabled again when asked.
    function idle(enable) {
        if (busy) clearTimeout(busy.timer);
        busy = null;
        menu.querySelector(".capture-progress").classList.remove("shown");
        menu.removeAttribute("aria-busy");
        if (enable) for (const b of menu.querySelectorAll("button")) b.disabled = false;
    }

    async function act(what, pic) {
        // The outcome goes on the line only while the menu still shows this picture: a right-click meanwhile (open)
        // moves the ticket on, and the work then ends unseen, as it does when the menu is closed.
        const mine = ticket;
        const done = text => {
            if (mine !== ticket) return;
            idle(true);
            say(text);
        };
        // synchronous, so that the copy's write below still starts in the click (Section 171.3)
        working(what === "copy" ? "Copying the picture…" : what === "data" ? "Saving to the data folder…"
                                                                            : "Saving the picture…");
        try {
            if (what === "copy") {
                // The write starts in the click itself, the PNG given as a promise that the clipboard waits for:
                // Safari takes a write only during the click's gesture (WebKit, "Async Clipboard API",
                // webkit.org/blog/10855, Security and Privacy) and would refuse one made after waiting for the PNG.
                // A promise as the value is the W3C Clipboard API's ClipboardItemData; Chrome takes it from 98,
                // Firefox from 127, Safari from 13.1 (MDN's browser-compat-data; framework_plan.md, Section 171.3).
                // The PNG with its text, which the clipboard may encode again (framework_plan.md, Section 170.9).
                await navigator.clipboard.write([new ClipboardItem({"image/png": pngOf(pic)})]);
                done("Copied to the clipboard.");
                return;
            }
            const blob = await pngOf(pic);
            if (what === "save") {
                const a = document.createElement("a");
                a.href = URL.createObjectURL(blob);
                a.download = pic.name;
                document.body.append(a);
                a.click();
                a.remove();
                setTimeout(() => URL.revokeObjectURL(a.href), 60000);
                done(`Sent to the browser's downloads as ${pic.name}.`);
            } else if (what === "data") {
                const url = `/api/data/upload?dir=${encodeURIComponent(PICTURES_DIR)}&name=${encodeURIComponent(pic.name)}`;
                const r = await fetch(url, {method: "POST", body: blob});
                let a = null;
                try { a = await r.json(); } catch (_) { a = null; }
                done(a && a.message ? a.message
                                    : r.ok ? `Saved to the data folder as ${PICTURES_DIR}/${pic.name}.`
                                           : `Not saved: the gateway answered ${r.status}.`);
            }
        } catch (e) {
            done(`Not done: ${e && e.message ? e.message : e}`);
        }
    }

    async function open(P, e) {
        ensureMenu();
        const mine = ++ticket;
        picture = null;
        idle(false);  // a save of the picture before goes on unseen: its bar and its waiting cursor go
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
    // (x, y) in its CSS pixels would take it, with its PNG, text included, as a data URL; and the PNG's text writer
    // (frontend/checks/capture_png_text_check.js)
    globalThis.ScmCapture = {
        async take(canvas, x, y) {
            const P = plotOf(canvas);
            if (!P) throw new Error("not a plot's canvas");
            const pic = await take(P, x, y);
            const blob = await pngOf(pic);
            const url = await new Promise((resolve, reject) => {
                const r = new FileReader();
                r.onload = () => resolve(r.result);
                r.onerror = () => reject(r.error);
                r.readAsDataURL(blob);
            });
            return {...pic, url, width: pic.canvas.width, height: pic.canvas.height};
        },
        fileName, plots, withText, crc32, rfc3339,
    };
})();
