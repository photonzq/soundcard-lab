// The header shared by every page (notes/framework/interfaces.md, Section 8.3): the links to the other pages with the
// current one marked, Stop output, an indicator while the output plays, clipping badges for the input and the output,
// and the page's layout remembered across reloads. It keeps its own WebSocket to the gateway that asks for no traces,
// so that it works the same on every page without the page's script.
(() => {
    "use strict";
    const $ = id => document.getElementById(id);

    // ---- the current page -------------------------------------------------------------------------------------------
    const here = location.pathname.replace(/\/+$/, "") || "/";
    for (const a of document.querySelectorAll(".page-links a")) {
        const path = new URL(a.href, location.href).pathname.replace(/\/+$/, "") || "/";
        if (path === here) a.setAttribute("aria-current", "page");
    }

    // ---- Stop output ------------------------------------------------------------------------------------------------
    const message = document.querySelector(".stop-message");
    let request = 0, clearTimer = 0;
    function say(text, keep) {
        message.textContent = text;
        clearTimeout(clearTimer);
        if (!keep) clearTimer = setTimeout(() => { message.textContent = ""; }, 5000);
    }
    async function stopOutput() {
        const id = ++request;
        say("Stopping output…", true);
        try {
            const response = await fetch("/stop", {
                method: "POST", headers: {"Content-Type": "application/json"}, body: "{}",
            });
            const result = await response.json();
            if (id === request) say(result.message, false);
        } catch {
            if (id === request) say("Could not reach the gateway.", false);  // the fetch itself failed
        }
    }
    document.querySelector(".stop-engine").addEventListener("click", stopOutput);

    // ---- layout remembered across reloads ---------------------------------------------------------------------------
    // Every folding box with an id, and every control marked data-persist, per page. A restored control fires its
    // change event, so that the page acts on it as if the user had set it.
    const store = (() => { try { return window.localStorage; } catch { return null; } })();
    const key = id => "scm-ui:" + here + ":" + id;
    if (store) {
        for (const d of document.querySelectorAll("details[id]")) {
            const v = store.getItem(key(d.id));
            if (v !== null) d.open = v === "1";
            d.addEventListener("toggle", () => store.setItem(key(d.id), d.open ? "1" : "0"));
        }
        for (const c of document.querySelectorAll("[data-persist][id]")) {
            const v = store.getItem(key(c.id));
            const isBox = c.type === "checkbox";
            if (v !== null && (isBox ? String(c.checked) : c.value) !== v) {
                if (isBox) c.checked = v === "true"; else c.value = v;
                c.dispatchEvent(new Event("change"));
            }
            c.addEventListener("change", () => store.setItem(key(c.id), isBox ? String(c.checked) : c.value));
        }
    }

    // ---- output and clipping indicators -----------------------------------------------------------------------------
    // A clip badge shows while the stream's count of clipped samples has risen in the last HOLD_MS, so that a short
    // overload is still seen; its tooltip gives the count since the stream opened.
    const HOLD_MS = 5000;
    const clip = {input: {last: null, at: -Infinity}, output: {last: null, at: -Infinity}};  // at: the last rise
    function clipBadge(dir, stream, badge, now) {
        const c = clip[dir];
        if (!stream) { c.last = null; badge.hidden = true; return; }
        const n = stream.counters.clipped_samples;
        if (c.last !== null && n > c.last) c.at = now;
        c.last = n;
        badge.hidden = now - c.at > HOLD_MS;
        badge.title = `${n} clipped samples since the ${dir} stream opened or its counters were reset`;
    }
    // The output indicator beside Stop output: the speaker glyph (U+E767) in the success colour while anything sends
    // output; the mute glyph (U+E74F) while the output is open and silent, and greyed without an output stream or a
    // connection to the gateway. The tooltip says which.
    function outputIcon(kind, text) {
        const out = $("hdr-output");
        const glyph = kind === "sending" ? "\uE767" : "\uE74F";
        if (out.textContent !== glyph) out.textContent = glyph;
        out.className = "output-icon" + (kind === "sending" ? " status-ok" : kind === "none" ? " output-none" : "");
        out.title = text;
        out.setAttribute("aria-label", text);
        out.hidden = false;  // always shown
    }
    let lastState = null, lastRequestMessage = "";
    function show(m) {
        lastState = m;
        // a page request the gateway could not understand, said once on every page (usability review 2.8)
        if (m.request_message && m.request_message !== lastRequestMessage) {
            lastRequestMessage = m.request_message;
            say(m.request_message, false);
        }
        const now = Date.now();
        // what sends output: the tones by their numbers on the generator page, sources, the FRA, and a sweep of the
        // Sweeps page, which plays tone 1 or a source without marking them on
        const parts = [];
        if (m.tone && m.tone.on) parts.push("tone 1");
        (m.tones || []).forEach((t, k) => { if (t && t.on) parts.push(`tone ${k + 2}`); });
        const sources = (m.sources || []).filter(s => s.on || s.playing).length;
        if (sources) parts.push(sources === 1 ? "1 source" : `${sources} sources`);
        if (m.fra_phase === "aligning" || m.fra_phase === "measuring") parts.push("FRA");
        if (m.sweep && m.sweep.running) parts.push("sweep");
        if (parts.length) outputIcon("sending", "Sending output: " + parts.join(", "));
        else if (m.output) outputIcon("silent", "Output open; nothing is sending");
        else outputIcon("none", "No output stream");
        clipBadge("input", m.input, $("hdr-clip-in"), now);
        clipBadge("output", m.output, $("hdr-clip-out"), now);
    }
    setInterval(() => { if (lastState) show(lastState); }, 1000);  // the hold ends even without a new state

    function connect() {
        const ws = new WebSocket(`ws://${location.host}/ws`);
        ws.onopen = () => ws.send(JSON.stringify({type: "views", scope: false, spectrum: false, spectrogram: false}));
        ws.onmessage = ev => {
            if (typeof ev.data !== "string") return;
            const m = JSON.parse(ev.data);
            if (m.type === "state") show(m);
        };
        ws.onclose = () => {
            for (const id of ["hdr-clip-in", "hdr-clip-out"]) $(id).hidden = true;
            outputIcon("none", "No connection to the gateway");
            lastState = null;
            setTimeout(connect, 2000);
        };
    }
    connect();

    // ---- information icons ------------------------------------------------------------------------------------------
    // A description that need not be read every time sits behind an information icon (interfaces.md, Section 9.3): a
    // button of class "info" showing the Windows Info glyph, whose data-info names its bubble, an element of class
    // "info-pop" with popover="manual" (the browser's own popover element). The bubble shows while the pointer rests on
    // the icon or on the bubble, and while the icon has the keyboard focus; a click pins it until a click elsewhere, a
    // second click on the icon, or Escape. One bubble shows at a time. A page that writes a bubble's text itself hides
    // the icon while the text is empty.
    let openPop = null, pinned = false, hideTimer = 0;
    const isOpen = pop => pop.matches(":popover-open");
    function hideInfo() {
        clearTimeout(hideTimer);
        if (openPop && isOpen(openPop)) openPop.hidePopover();
        openPop = null;
        pinned = false;
    }
    // Shows a bubble below its icon, or above it where the window ends, kept inside the window.
    function showInfo(btn, pop) {
        clearTimeout(hideTimer);
        if (openPop !== pop) hideInfo();
        if (!isOpen(pop)) pop.showPopover();
        openPop = pop;
        const r = btn.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight;
        let top = r.bottom + 4;
        if (top + h > innerHeight - 8) top = Math.max(8, r.top - h - 4);
        pop.style.left = `${Math.max(8, Math.min(r.left, innerWidth - w - 8))}px`;
        pop.style.top = `${top}px`;
    }
    // The pointer left: the bubble goes after a short delay, which lets the pointer move from the icon onto the bubble.
    function hideLater() {
        clearTimeout(hideTimer);
        if (!pinned) hideTimer = setTimeout(() => { if (!pinned) hideInfo(); }, 300);
    }
    for (const btn of document.querySelectorAll("button.info")) {
        const pop = $(btn.dataset.info);
        if (!pop) continue;
        if (typeof pop.showPopover !== "function") {
            btn.title = pop.textContent.trim();  // fallback for browsers without the Popover API
            continue;
        }
        btn.setAttribute("aria-describedby", pop.id);
        btn.addEventListener("mouseenter", () => { if (!pinned) showInfo(btn, pop); });
        btn.addEventListener("mouseleave", hideLater);
        btn.addEventListener("focus", () => { if (!pinned) showInfo(btn, pop); });
        btn.addEventListener("blur", hideLater);
        pop.addEventListener("mouseenter", () => clearTimeout(hideTimer));
        pop.addEventListener("mouseleave", hideLater);
        pop.addEventListener("click", ev => ev.preventDefault());  // a bubble inside a summary does not fold its box
        btn.addEventListener("click", ev => {
            ev.preventDefault();  // nor does its icon
            if (pinned && openPop === pop) { hideInfo(); return; }
            showInfo(btn, pop);
            pinned = true;
        });
    }
    if (document.addEventListener) {
        document.addEventListener("pointerdown", ev => {
            const t = ev.target;
            if (!openPop || openPop.contains(t) || (t.closest && t.closest("button.info"))) return;
            hideInfo();
        });
        // Capture phase: an Escape that closes an open bubble does not also close a dialog underneath it.
        document.addEventListener("keydown", ev => {
            if (ev.key === "Escape" && openPop) {
                hideInfo();
                if (typeof ev.preventDefault === "function") ev.preventDefault();
                if (typeof ev.stopPropagation === "function") ev.stopPropagation();
            }
        }, true);
    }
})();
