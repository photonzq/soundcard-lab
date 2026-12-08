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
    let lastState = null, lastRequestMessage = "";
    function show(m) {
        lastState = m;
        // a page request the gateway could not understand, said once on every page (usability review 2.8)
        if (m.request_message && m.request_message !== lastRequestMessage) {
            lastRequestMessage = m.request_message;
            say(m.request_message, false);
        }
        const now = Date.now();
        const parts = [];
        if (m.tone && m.tone.on) parts.push("tone");
        const sources = (m.sources || []).filter(s => s.on || s.playing).length;
        if (sources) parts.push(sources === 1 ? "1 source" : `${sources} sources`);
        if (m.fra_phase === "aligning" || m.fra_phase === "measuring") parts.push("FRA");
        const out = $("hdr-output");
        out.hidden = parts.length === 0;
        out.textContent = "Output: " + parts.join(", ");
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
            for (const id of ["hdr-output", "hdr-clip-in", "hdr-clip-out"]) $(id).hidden = true;
            lastState = null;
            setTimeout(connect, 2000);
        };
    }
    connect();
})();
