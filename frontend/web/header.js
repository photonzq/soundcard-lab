// The header shared by every page (notes/framework/interfaces.md, Section 8.3), in one row that keeps its height
// whatever it shows: the links to the other pages with the current one marked; then, at the right end, the messages,
// that is Stop output's reply, the note of a program's change, the recording's indicator, the clipping badges for the
// input and the output and the status line, each only while it has something to say, the status line next to the
// acquisition summary (rate, mode,
// gaps, underruns); the summary with its Clear, the Settings button, the output indicator and Stop output. No line is
// kept for the messages; they take the room between the links and the summary, and none of them moves the summary or
// what follows it. It also keeps the page's layout across reloads, and gives every list (<select>) the selected
// option's text as its title, so that a text cut in a narrow list can still be read. It keeps its own WebSocket to the
// gateway that asks for no traces, so that it works the same on every page without the page's script. The status line
// is the one part the page's script writes, through ScmHeader below, since the page knows its own connection and its
// own state; a window without a connection of its own (the 3D waterfall's and the X-Y window's, whose data come from the
// main page) sets globalThis.scmStatusFromHeader, and the header writes the line from its own connection's states.
(() => {
    "use strict";
    const $ = id => document.getElementById(id);

    // ---- the status line --------------------------------------------------------------------------------------------
    // Trouble only: the gateway's status at the level "warning" or "error", or the page's own words about its
    // connection; empty while all is well (the gateway's "running" at the level "ok" is not shown). A page may put its
    // own state in front ("sweeping" on the Sweeps page, "measuring" on the FRA page), in the accent colour while
    // nothing is wrong and in the trouble's colour with it. The line is cut with an ellipsis; its title holds the full
    // text and, in brackets, the gateway's detail (the counts of the breaks in the input). The page scripts load before
    // this one, so they call it as globalThis.ScmHeader?.gateway(m): a call before this script ran is dropped and the
    // line keeps the page's first text, "connecting to the gateway".
    const UNREACHABLE = "the gateway is not reachable";
    let lastStatus = null;  // the last call, read by the checks
    // The connection's own trouble (below): the gateway's report that it dropped messages for this page because the
    // link is slower than the data, or a stall the header found. It is shown beside whatever the status says, as a
    // warning, until `until` (a few seconds after the last report), so that a status written by every state message
    // does not hide it (interfaces.md, Section 8, the queue's report).
    let linkNote = {text: "", until: 0};
    // Once the page has shut the instrument down (Shut down in the Settings dialog), the line says so whatever comes
    // after: the connection's loss that follows is the shutdown, not trouble to retry.
    const SHUT_DOWN = "the engine and the gateway were shut down from this page; start them again on their computer";
    let shutDown = false;
    function status(text, level, pageState, detail, fromState) {
        if (shutDown) [text, level, pageState, detail, fromState] = [SHUT_DOWN, "warning", "", "", false];
        const s = lastStatus = {text: text || "", level: level || "ok", pageState: pageState || "", detail: detail || "",
                                fromState: Boolean(fromState)};
        const line = $("status");
        if (!line) return;
        const mine = s.level === "warning" || s.level === "error" ? s.text : "";
        const link = linkNote.text && Date.now() < linkNote.until ? linkNote.text : "";
        const trouble = [mine, link].filter(Boolean).join(" · ");
        const shown = [s.pageState, trouble].filter(Boolean).join(" · ");
        const cls = trouble ? "status-" + (s.level === "error" ? "error" : "warning") : s.pageState ? "accent-text" : "";
        const title = trouble && s.detail ? `${shown} (${s.detail})` : shown;
        if (line.textContent !== shown) line.textContent = shown;
        if (line.className !== cls) line.className = cls;
        if (line.title !== title) line.title = title;
    }
    globalThis.ScmHeader = {
        // status(text, level, pageState, detail): any text at a level "ok", "warning" or "error"
        status: (text, level, pageState, detail) => status(text, level, pageState, detail, false),
        // the gateway's status from a state message (its fields status, level and status_detail)
        gateway: (m, pageState) => status(m.status, m.level, pageState, m.status_detail, true),
        // the page's own connection to the gateway is lost; a change made meanwhile was not sent
        retrying: () => status(UNREACHABLE + "; retrying", "error"),
        notSent: () => status(UNREACHABLE + "; the last change was not sent", "error"),
        // the page shut the instrument down: the line says so from now on
        shutDown: () => { shutDown = true; status(SHUT_DOWN, "warning"); },
        // whether the page shut the instrument down: its scripts then no longer connect (the user's choice)
        get isShutDown() { return shutDown; },
        // the input stream of the last state received (the gateway's stream_info: device, rate, channels, format),
        // null without a connection or an input: the Source of a plot's picture (capture.js; framework_plan.md,
        // Section 170.9)
        get input() { return lastState?.input || null; },
        // from the page's socket and the last state it received: closing or closed, retrying; open with a state, the
        // gateway's status; still connecting, or open before the first state, the line is left as it is
        connection: (socket, m, pageState) => {
            const rs = socket ? socket.readyState : 0;  // 0 connecting, 1 open, 2 closing, 3 closed
            if (rs === 1 && m) status(m.status, m.level, pageState, m.status_detail, true);
            else if (rs > 1) status(UNREACHABLE + "; retrying", "error");
        },
        // {text, level, pageState, detail, fromState} of the last call, or null before the first
        get last() { return lastStatus; },
    };

    // ---- the current page -------------------------------------------------------------------------------------------
    const here = location.pathname.replace(/\/+$/, "") || "/";
    for (const a of document.querySelectorAll(".page-links a")) {
        const path = new URL(a.href, location.href).pathname.replace(/\/+$/, "") || "/";
        if (path === here) a.setAttribute("aria-current", "page");
    }

    // ---- Stop output ------------------------------------------------------------------------------------------------
    // The reply shows in its slot of fixed width for 5 s, cut with an ellipsis, the full text as its title.
    const message = document.querySelector(".stop-message");
    let request = 0, clearTimer = 0;
    function say(text, keep) {
        message.textContent = text;
        message.title = text;
        clearTimeout(clearTimer);
        if (!keep) clearTimer = setTimeout(() => { message.textContent = ""; message.title = ""; }, 5000);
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
            if (id === request) say("The gateway is not reachable.", false);  // the fetch itself failed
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
            c.addEventListener("change", () => {
                // an entry a script adds for the moment (data-transient, as the main page's Bottom at the background's
                // level, framework_plan.md, Section 172) is not kept: the entry before it stays the one kept
                const o = c.selectedOptions && c.selectedOptions[0];
                if (o && o.dataset && o.dataset.transient) return;
                store.setItem(key(c.id), isBox ? String(c.checked) : c.value);
            });
        }
    }

    // ---- the Settings dialog (settings.js; interfaces.md, Section 9.7) ----------------------------------------------
    // The gear left of the output indicator opens the Settings dialog: the audio interface, the display settings and
    // Shut down. settings.js builds it before this script runs, so that its information icons are wired below with
    // the page's; this script gives it the page's connection (below, link) and every state message, and says when the
    // connection is lost.
    const S = globalThis.ScmSettings;

    // ---- output and clipping indicators -----------------------------------------------------------------------------
    // A clip badge shows while the stream's count of clipped samples has risen in the last HOLD_MS, so that a short
    // overload is still seen; its tooltip gives the count since the stream opened. A falling count is not a rise and
    // ends the hold at once: the stream's counters were reset (the × beside the input's clipped samples, Reset
    // counters, the header's Clear, from any page) or the stream reopened, so the badge goes off with the next state
    // on every page and shows again at the next rise. Off, it keeps its room (the class "off" hides it by
    // visibility), so that nothing beside it moves.
    const HOLD_MS = 5000;
    const clip = {input: {last: null, at: -Infinity}, output: {last: null, at: -Infinity}};  // at: the last rise
    const badgeOff = (badge, off) => badge.classList.toggle("off", off);
    function clipBadge(dir, stream, badge, now) {
        const c = clip[dir];
        if (!stream) { c.last = null; badgeOff(badge, true); return; }
        const n = stream.counters.clipped_samples;
        if (c.last !== null && n > c.last) c.at = now;
        else if (c.last !== null && n < c.last) c.at = -Infinity;  // counters reset or stream reopened: the hold ends
        c.last = n;
        badgeOff(badge, now - c.at > HOLD_MS);
        const title = `${n} clipped samples since the ${dir} stream opened or its counters were reset`;
        if (badge.title !== title) badge.title = title;
    }
    // The header is written again every second and at every state: only what changed is written, so that an unchanged
    // header costs the page no style or layout work.
    const put = (el, prop, v) => { if (el && el[prop] !== v) el[prop] = v; };
    // The output indicator beside Stop output: the speaker glyph (U+E767) in the success colour while anything sends
    // output; the mute glyph (U+E74F) while the output is open and silent, and greyed without an output stream or a
    // connection to the gateway. The tooltip says which.
    function outputIcon(kind, text) {
        const out = $("hdr-output");
        const glyph = kind === "sending" ? "\uE767" : "\uE74F";
        if (out.textContent !== glyph) out.textContent = glyph;
        put(out, "className", "output-icon" + (kind === "sending" ? " status-ok" : kind === "none" ? " output-none" : ""));
        put(out, "title", text);
        if (!out.getAttribute || out.getAttribute("aria-label") !== text) out.setAttribute("aria-label", text);
        put(out, "hidden", false);  // always shown
    }
    // A page request the gateway could not understand (the state's request_message) is not said here: the page that
    // sent it shows it under the panel that sent it (interfaces.md, Section 8.3; ui_audit.md, SHR-6).
    let lastState = null;
    // The acquisition summary and its Clear right after the messages, next to the status line and left of the Settings
    // button (framework_plan.md, Section 68): the summary in a slot of fixed width, the Clear's room kept while it is
    // hidden (slot-hidden), so that neither moves the header. The recording's indicator and Stop recording go among the
    // messages after Stop output's reply, before the clipping badges (interfaces.md, Section 8.3).
    document.querySelector(".header-msgs")?.insertAdjacentHTML("afterend",
        '<span id="hdr-health" class="small"></span>' +
        '<button id="hdr-health-clear" class="slot-hidden" type="button" title="Clear stream counters (gaps, underruns, clipped samples)" aria-label="Clear stream counters">&times;</button>');
    // A program's change through the REST routes (the state's `remote`; framework_plan.md, Section 50.9) shows for
    // HOLD_MS right after Stop output's reply, the least needed of the messages, cut with an ellipsis where the
    // messages are short of room, its whole text as its title. A page that opens after a change does not show it.
    document.querySelector(".stop-message")?.insertAdjacentHTML("afterend",
        '<span id="hdr-remote" class="small" hidden></span>' +
        '<a id="hdr-rec" href="/files" target="scm-files" hidden></a>' +
        '<button id="hdr-rec-stop" type="button" hidden>Stop recording</button>');
    const health = $("hdr-health"), healthClear = $("hdr-health-clear"), recLink = $("hdr-rec"), recStop = $("hdr-rec-stop");
    const remoteNote = $("hdr-remote");
    let remoteCount = null, remoteAt = -Infinity;
    function showRemote(r, now) {
        if (!remoteNote) return;
        const count = r ? r.count : 0;
        if (remoteCount !== null && count > remoteCount) {
            remoteAt = now;
            const text = `A program at ${r.address} sent ${r.type}`;
            put(remoteNote, "textContent", text);
            put(remoteNote, "title", text + " (" + new Date(r.time * 1000).toLocaleTimeString() + ")");
        }
        remoteCount = count;
        put(remoteNote, "hidden", now - remoteAt > HOLD_MS);
    }
    healthClear?.addEventListener("click", () => {
        const socket = pageSocket || own;
        if (socket?.readyState === 1)
            socket.send(JSON.stringify({type: "counters", action: "reset", streams: "both"}));
    });
    let recordingPid = null;
    recStop?.addEventListener("click", () => {
        const socket = pageSocket || own;
        if (recordingPid !== null && socket?.readyState === 1)
            socket.send(JSON.stringify({type: "record", action: "stop", pid: recordingPid}));
    });

    // The summary's slot gives up its empty room before the messages give any (framework_plan.md, Section 68.6, the
    // user's H2): style.css shrinks the slot first, down to its minimum width (--hdr-health-min), set here to its
    // text's width, so that the messages then give the rest. While any message shows, the messages keep a room of
    // their own (--hdr-msgs-min, Section 68.8, the user's R1 with 8ch): MSG_ROOM_CH times the width of "0" in their
    // font, which is CSS's ch (CSS Values and Units Module Level 4, W3C Working Draft of 12 March 2024, Section 6.1.1:
    // "the used advance measure of the '0' (ZERO, U+0030) glyph in the font used to render it"; a canvas's
    // measureText gives that advance). Both minimums stay within the room the row's right end leaves beside its other
    // parts (Clear, Settings, the output indicator, Stop output) and the gaps between them, the messages' first: where
    // the row cannot hold both, the summary's text is cut with an ellipsis, then the messages' room shrinks, and
    // neither pushes the row further over the links. Read again when the summary's text or a message changes, whoever
    // writes it (MutationObservers; without them, showAcquisition's writing), when the row's width changes and once
    // the fonts have loaded; written only when they change.
    const MSG_ROOM_CH = 8;
    const healthEnd = health ? health.parentElement : null;
    const msgs = healthEnd ? healthEnd.querySelector(":scope > .header-msgs") : null;
    const textObserved = !!health && typeof MutationObserver !== "undefined";
    let healthMin = -1, msgsMin = -1, showing = false, chFont = null, chPx = 0;
    function chWidth() {  // the width of "0" in the messages' font, kept until the font changes
        // the font from its parts: the computed shorthand `font` can be "" (headless Edge 159 gives it so here)
        const s = getComputedStyle(msgs), font = `${s.fontStyle} ${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
        if (font !== chFont) {
            const g = document.createElement("canvas").getContext?.("2d");
            if (!g) return 0;
            g.font = font;
            chFont = font;
            chPx = g.measureText("0").width;
        }
        return chPx;
    }
    function markMessages() {
        if (!msgs) return;
        showing = [...msgs.children].some(e => e.getClientRects().length && e.textContent.trim());
        fitSummary();
    }
    function fitSummary() {
        if (!health || !healthEnd || typeof document.createRange !== "function" ||
            typeof getComputedStyle !== "function") return;
        let text = 0;
        if (health.textContent) {
            const r = document.createRange();
            r.selectNodeContents(health);
            text = Math.ceil(r.getBoundingClientRect().width);  // whole pixels, so that no fraction cuts it
        }
        const parts = [...healthEnd.children].filter(e => e.getClientRects().length);  // those laid out
        const gap = parseFloat(getComputedStyle(healthEnd).columnGap) || 0;
        const fixed = parts.filter(e => e !== health && e !== msgs)
            .reduce((w, e) => w + e.getBoundingClientRect().width, 0);
        // the room for the summary and the messages together
        const free = healthEnd.clientWidth - fixed - gap * Math.max(0, parts.length - 1);
        const mMin = showing && msgs ? Math.max(0, Math.floor(Math.min(MSG_ROOM_CH * chWidth(), free))) : 0;
        const hMin = Math.max(0, Math.min(text, Math.floor(free - mMin)));
        if (msgs && mMin !== msgsMin) {
            msgsMin = mMin;
            msgs.style.setProperty("--hdr-msgs-min", mMin + "px");
        }
        if (hMin !== healthMin) {
            healthMin = hMin;
            health.style.setProperty("--hdr-health-min", hMin + "px");
        }
    }
    if (healthEnd) {
        if (typeof ResizeObserver !== "undefined") new ResizeObserver(fitSummary).observe(healthEnd);
        else if (typeof window !== "undefined" && typeof window.addEventListener === "function")
            window.addEventListener("resize", fitSummary);
        document.fonts?.ready?.then(fitSummary);  // the widths in the fonts they are drawn in
        if (textObserved) {
            new MutationObserver(fitSummary).observe(health, {childList: true, characterData: true, subtree: true});
            // a message shown or gone, whoever writes it: its text, a hidden attribute or a badge's class off
            if (msgs) new MutationObserver(markMessages).observe(msgs, {childList: true, characterData: true,
                subtree: true, attributes: true, attributeFilter: ["hidden", "class"]});
        }
        markMessages();  // the page's first status ("connecting to the gateway") is a message
    }

    function showAcquisition(m) {
        if (!health) return;
        const input = m?.input, gaps = input?.counters?.gap_events, underruns = m?.output?.counters?.gap_events;
        const summary = input ? [input.rate && input.rate / 1000 + " kHz", input.share_mode,
            gaps != null && "Gaps " + gaps] : [m ? "No input" : ""];
        if (underruns != null) summary.push("Underruns " + underruns);
        const text = summary.filter(Boolean).join(" · ");
        const textChanged = health.textContent !== text;
        put(health, "textContent", text);
        if (textChanged && !textObserved) fitSummary();
        put(health, "title", text + (input ? " · Input buffer " + input.buffer_frames + " frames" : ""));
        // the × also with the gateway's status of the input's runs of exact zeros, whose count it clears too (plan
        // Section 77); the count itself is shown on the main page's Input panel only (the user's choice)
        const hasBreaks = !!(gaps || underruns || (m?.status && /\bbreaks\b|\bexact zeros\b/i.test(m.status)));
        health.classList.toggle("status-warning", !!(gaps || underruns));  // (a toggle to the same state writes nothing)
        healthClear?.classList.toggle("slot-hidden", !hasBreaks);  // its room kept while hidden

        const active = (m?.record?.running || []).filter(r => r.alive &&
            (!r.streams.length || r.streams.some(s => !s.ended)));
        const starting = m?.record?.starting?.length || 0;
        const count = active.length + starting;
        const single = count === 1 && active[0];
        recordingPid = single ? single.pid : null;
        put(recStop, "hidden", !single);
        put(recLink, "hidden", !count);
        put(recLink, "title", active.map(r => r.name).join(", ") + " (Files)");
        // Use the longest reported stream duration, never a tab-local stopwatch.
        const seconds = single && Math.floor(Math.max(...single.streams.map(s => s.seconds).filter(Number.isFinite)));
        put(recLink, "textContent", count > 1 ? "REC × " + count : Number.isFinite(seconds)
            ? "REC " + Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0")
            : "REC starting");
    }
    function show(m) {
        showAcquisition(m);
        lastState = m;
        const now = Date.now();
        showRemote(m.remote, now);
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
    // the hold ends even without a new state; nothing to write while the tab is hidden
    setInterval(() => { if (lastState && !document.hidden) show(lastState); }, 1000);

    // The state comes on the page's own connection (performance_review.md: a connection of the header's own doubled
    // every state and readout a tab received). A page registers each WebSocket it opens with
    // (globalThis.scmSockets ||= []).push(ws), before this script runs or after (a reconnection); the header listens on
    // the newest one for the messages that start as a state message, and parses only those. A page that registers
    // none within a second gets a connection of the header's own, as before.
    let own = null, pageSocket = null;
    function lost() {
        S?.lost();
        showAcquisition(null);
        for (const id of ["hdr-clip-in", "hdr-clip-out"]) badgeOff($(id), true);
        outputIcon("none", "The gateway is not reachable");
        lastState = null;
    }
    // The connection over a slow or unreliable link (a WAN, a VPN). TCP resends what a link loses, so a loss shows as a
    // stall: nothing arrives, and a connection that a VPN or a NAT dropped can stay "open" for minutes before the
    // browser says it closed. The gateway sends the state at least once a second (interfaces.md, Section 8), so a page
    // that has received nothing for STALL_MS closes its connection, which makes it connect again and receive the newest
    // state; the line says why meanwhile. The gateway's report of messages it dropped for this page (type "queue")
    // is shown the same way.
    const STALL_MS = 6000;
    let lastMessageAt = 0;
    function note(text, ms) {
        linkNote = {text, until: Date.now() + ms};
        if (lastStatus) status(lastStatus.text, lastStatus.level, lastStatus.pageState, lastStatus.detail,
                               lastStatus.fromState);
    }
    function onQueue(m) {
        const n = Number(m.dropped) || 0;
        if (n > 0) note(`the connection is slower than the data: ${n} ${n === 1 ? "message" : "messages"} dropped`, 3000);
    }
    setInterval(() => {
        const ws = pageSocket;
        if (!ws || ws.readyState !== 1 || !lastMessageAt || Date.now() - lastMessageAt < STALL_MS) return;
        lastMessageAt = 0;
        note(`nothing from the gateway for ${STALL_MS / 1000} s; connecting again`, STALL_MS);
        try { ws.close(); } catch { /* already closing */ }
    }, 1000);
    // The page's redraw limit of the Display settings (display.js) goes to the gateway, which then sends this page's
    // newest-only views at most that often (interfaces.md, Section 8): frames a page would not draw are not sent, which
    // spares a slow link and a small server. 0: no limit.
    function sendRate(ws) {
        const D = globalThis.ScmDisplay;
        if (!D || !ws || ws.readyState !== 1) return;
        try { ws.send(JSON.stringify({type: "display", max_rate: D.settings.redraw || 0})); } catch { /* closing */ }
    }
    globalThis.ScmDisplay?.onChange(() => sendRate(pageSocket));
    function onText(data) {
        if (typeof data !== "string") return null;
        if (data.startsWith('{"type":"queue"')) { onQueue(JSON.parse(data)); return null; }
        // a preset's load report, to the page that asked (settings.js; framework_plan.md, Section 86.13)
        if (data.startsWith('{"type":"preset_report"')) { S?.presetReport?.(JSON.parse(data)); return null; }
        if (!data.startsWith('{"type":"state"')) return null;
        const m = JSON.parse(data);
        show(m);
        S?.state(m);
        return m;
    }
    // A window without a connection of its own (scmStatusFromHeader, above): the header's own connection writes the
    // status line, as a page's script writes it from its own (ScmHeader.gateway, ScmHeader.retrying).
    const statusFromHeader = () => globalThis.scmStatusFromHeader === true && !pageSocket;
    function attach(ws) {
        if (!ws || typeof ws.addEventListener !== "function") return;
        pageSocket = ws;
        lastMessageAt = Date.now();
        ws.addEventListener("message", ev => {
            if (pageSocket !== ws) return;
            lastMessageAt = Date.now();
            onText(ev.data);
        });
        ws.addEventListener("close", () => { if (pageSocket === ws) lost(); });
        if (ws.readyState === 1) sendRate(ws);
        else ws.addEventListener("open", () => { if (pageSocket === ws) sendRate(ws); });
        if (own) {  // a page registered late: its connection replaces the header's own
            const o = own;
            own = null;
            o.onclose = null;
            o.close();
        }
    }
    function connect() {
        if (pageSocket) return;
        const ws = new WebSocket(`ws://${location.host}/ws`);
        own = ws;
        ws.onopen = () => ws.send(JSON.stringify({type: "views", scope: false, spectrum: false, spectrogram: false,
                                                  readout: false}));
        // this connection's own `page` message names it for the Settings dialog's replies alone (ownReplies, below):
        // the replies a page shows are those of the page's own connection (replies.js)
        ws.onmessage = ev => {
            const pageMessage = typeof ev.data === "string" && ev.data.startsWith('{"type":"page"');
            if (pageMessage) ownReplies?.hello(JSON.parse(ev.data));
            const m = onText(ev.data);
            if (m && statusFromHeader()) status(m.status, m.level, "", m.status_detail, true);
        };
        ws.onclose = () => {
            if (own !== ws) return;
            own = null;
            lost();
            if (statusFromHeader()) status(UNREACHABLE + "; retrying", "error");
            if (!shutDown) setTimeout(connect, 2000);  // shut down from this page: nothing to connect to
        };
    }
    // The Settings dialog sends on the page's connection, or on the header's own where the page has none, and shows a
    // reply only when it answers this connection's request (replies.js): the page's tracker for the page's connection,
    // a tracker of the header's own for its own (a page without replies.js shows every reply).
    const ownReplies = globalThis.ScmReplies?.connection?.() || null;
    S?.link({
        send(message) {
            const socket = pageSocket || own;
            if (!socket || socket.readyState !== 1) return false;
            try { socket.send(JSON.stringify(message)); return true; } catch { return false; }
        },
        mine(m, path) {
            if (own && !pageSocket) return ownReplies ? ownReplies.mine(m, path) : true;
            return globalThis.ScmReplies ? globalThis.ScmReplies.mine(m, path) : true;
        },
    });
    const registered = Array.isArray(globalThis.scmSockets) ? globalThis.scmSockets : [];
    globalThis.scmSockets = {push(ws) { attach(ws); return 1; }};
    registered.forEach(attach);
    if (!pageSocket) setTimeout(connect, 1000);

    // ---- the titles of the lists ------------------------------------------------------------------------------------
    // A closed list (<select>) narrower than its selected option's text cuts that text, so every list on the page shows
    // the selected text as its title (ui_audit.md, SWP-14, FRA-15, LCK-20, GEN-17, IMP-22, FIL-13). Only a list whose
    // title is empty, or still holds what this routine wrote (kept in data-auto-title), is written: a title the page
    // sets itself (units.js, the device lists) is never overwritten, and once the page has set one the list is left to
    // it until the page empties it again. Written at once for the user's choice (a change, caught in the capture phase
    // before the page's own handlers), and once a second for values that a script sets.
    function listTitle(sel) {
        const auto = sel.dataset ? sel.dataset.autoTitle : undefined;
        if (sel.title && sel.title !== auto) {  // the page's own title
            if (auto !== undefined) delete sel.dataset.autoTitle;
            return;
        }
        const options = sel.options || [];
        const chosen = sel.multiple && sel.selectedOptions ? Array.from(sel.selectedOptions) :
            sel.selectedIndex >= 0 && options[sel.selectedIndex] ? [options[sel.selectedIndex]] : [];
        const text = chosen.map(o => String(o.label || o.text || o.textContent || "").trim()).join(", ");
        if (sel.title !== text) sel.title = text;
        if (sel.dataset && sel.dataset.autoTitle !== text) sel.dataset.autoTitle = text;
    }
    function listTitles() {
        for (const sel of document.querySelectorAll("select")) listTitle(sel);
    }
    listTitles();
    setInterval(() => { if (!document.hidden) listTitles(); }, 1000);
    if (document.addEventListener) {
        document.addEventListener("change", ev => {
            const t = ev.target;
            if (t && t.tagName === "SELECT") listTitle(t);
        }, true);
    }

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
        if (!isOpen(pop)) {
            pop.showPopover();
            pop.scrollTop = 0;  // a long bubble scrolls inside (style.css) and opens at its start
        }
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

    // ---- floating dialogs: a title bar to drag them by, the close button in it (interfaces.md, Section 9.10) --------
    // Every floating dialog (dialog.floating, not modal, opened with show()) begins with its title, an h2, and ends
    // with a row of buttons whose Close shuts it. Here the h2 becomes a title bar, as a window's: the title on the
    // left, the dialog's own Close button moved to its right end as the system's close glyph (its listeners and id
    // unchanged), and the bar to drag the dialog by. A row left without buttons goes. Dialogs the pages hold are done
    // now, and those a script builds later at their first show(). Each opener still places its dialog at its button
    // when it opens.
    const DIALOG_MARGIN = 8;  // px kept between a dialog and the window's edges, as the openers keep it
    const fitDialog = dialog => {
        if (!dialog.open) return;
        const r = dialog.getBoundingClientRect();
        const left = Math.max(DIALOG_MARGIN, Math.min(r.left, innerWidth - r.width - DIALOG_MARGIN));
        const top = Math.max(DIALOG_MARGIN, Math.min(r.top, innerHeight - r.height - DIALOG_MARGIN));
        if (left !== r.left) dialog.style.left = left + "px";
        if (top !== r.top) dialog.style.top = top + "px";
    };
    // A floating editor can change size as settings appear, or outlive a window resize.
    const resized = typeof ResizeObserver !== "undefined" ?
        new ResizeObserver(entries => entries.forEach(e => fitDialog(e.target))) : null;
    if (typeof window !== "undefined" && typeof window.addEventListener === "function")
        window.addEventListener("resize", () => document.querySelectorAll("dialog.floating[open]").forEach(fitDialog));

    // Dragging by the title bar: the dialog follows the pointer and stays inside the window; a press on the bar's
    // buttons (the information icon, Close) does what it did. An open information bubble of the dialog shuts first,
    // since it would stay where it was.
    const dragBy = (dialog, bar) => {
        bar.addEventListener("pointerdown", ev => {
            if (ev.button !== 0 || ev.target.closest("button, a, input, select, .info-pop")) return;
            const r = dialog.getBoundingClientRect();
            const dx = ev.clientX - r.left, dy = ev.clientY - r.top;
            dialog.querySelectorAll(".info-pop").forEach(p => {
                try { if (p.matches(":popover-open")) p.hidePopover(); } catch (e) { /* no popovers */ }
            });
            const move = e => {
                const w = dialog.offsetWidth, h = dialog.offsetHeight;
                dialog.style.left = Math.round(Math.max(DIALOG_MARGIN, Math.min(e.clientX - dx,
                    innerWidth - w - DIALOG_MARGIN))) + "px";
                dialog.style.top = Math.round(Math.max(DIALOG_MARGIN, Math.min(e.clientY - dy,
                    innerHeight - h - DIALOG_MARGIN))) + "px";
            };
            const end = e => {
                if (bar.hasPointerCapture && bar.hasPointerCapture(e.pointerId)) bar.releasePointerCapture(e.pointerId);
                bar.removeEventListener("pointermove", move);
                bar.removeEventListener("pointerup", end);
                bar.removeEventListener("pointercancel", end);
            };
            if (bar.setPointerCapture) bar.setPointerCapture(ev.pointerId);
            bar.addEventListener("pointermove", move);
            bar.addEventListener("pointerup", end);
            bar.addEventListener("pointercancel", end);
            ev.preventDefault();  // no text selected while dragging
        });
    };

    const titleBar = dialog => {
        if (!dialog || !dialog.classList || !dialog.classList.contains("floating") || !dialog.dataset ||
            dialog.dataset.titleBar) return;
        dialog.dataset.titleBar = "1";
        if (resized) resized.observe(dialog);
        const kids = el => Array.from((el && el.children) || []);
        const bar = kids(dialog).find(c => c.tagName === "H2");
        if (!bar || !bar.classList) return;
        bar.classList.add("dlg-bar");
        const row = kids(dialog).find(c => c.classList && c.classList.contains("dialog-buttons"));
        const close = kids(row).find(b => b.tagName === "BUTTON" && /close$/.test(b.id || ""));
        if (close && bar.appendChild) {
            close.classList.add("dlg-close");
            close.textContent = "\uE8BB";  // ChromeClose, the title bar's close glyph in Segoe Fluent Icons
            if (close.setAttribute) close.setAttribute("aria-label", "Close");
            close.title = "Close";
            bar.appendChild(close);
            if (!kids(row).length && row.remove) row.remove();
        }
        if (bar.addEventListener) dragBy(dialog, bar);
    };
    document.querySelectorAll("dialog.floating").forEach(titleBar);
    // Opening a dialog focuses its field with autofocus or, without one, its first control in the document's order
    // (the dialog focusing steps of show()), which the close glyph has become now that it heads the dialog: a press of
    // Enter or Space would then shut what was just opened. The glyph is disabled while show() runs, so the focus goes
    // where it went before the glyph moved; a dialog with no other control (Preset loaded) then holds the focus
    // itself, and it goes to the glyph, as it went to Close at the dialog's foot.
    if (typeof HTMLDialogElement !== "undefined" && HTMLDialogElement.prototype.show) {
        const show = HTMLDialogElement.prototype.show;
        HTMLDialogElement.prototype.show = function () {
            titleBar(this);
            const close = !this.open && this.querySelector && this.querySelector(":scope > h2.dlg-bar > .dlg-close");
            if (!close || close.disabled) return show.apply(this, arguments);
            close.disabled = true;
            try {
                return show.apply(this, arguments);
            } finally {
                close.disabled = false;
                if (document.activeElement === this) close.focus();
            }
        };
    }

    // ---- clipped text shown whole on hover --------------------------------------------------------------------------
    // Wherever a text is cut (an ellipsis, a clipped box, a clamp of lines, a text field narrower than its value),
    // resting the pointer on it shows the whole text as a tooltip (interfaces.md, Section 9.6). Done when the pointer
    // comes over an element, for it and the few elements around it, so that it costs nothing while the page runs: an
    // element that cuts its text and has no title of its own gets its whole text as its title, kept in
    // data-clip-title, so that a title the page sets itself is never overwritten; once the text fits again the title
    // is removed. The lists keep the routine above.
    const CLIP_DEPTH = 4;  // the element under the pointer and up to three around it
    const scrolls = v => v === "auto" || v === "scroll";
    function clipped(el) {
        const cs = getComputedStyle(el);
        if (el.tagName === "INPUT" || el.tagName === "TEXTAREA") return el.scrollWidth > el.clientWidth + 1;
        // A box that scrolls on either axis (the main page's side column, the plots' column) shows its content by
        // scrolling and cuts nothing; a box with overflow-y: auto also computes overflow-x: auto, so without this a
        // column a few pixels too narrow for one of its lines took the text of all it holds as its tooltip.
        if (scrolls(cs.overflowX) || scrolls(cs.overflowY)) return false;
        const cutX = cs.overflowX !== "visible" || cs.textOverflow === "ellipsis";
        const cutY = cs.overflowY !== "visible" || (cs.webkitLineClamp && cs.webkitLineClamp !== "none");
        return (cutX && el.scrollWidth > el.clientWidth + 1) || (cutY && el.scrollHeight > el.clientHeight + 1);
    }
    function wholeText(el) {
        const t = el.tagName === "INPUT" || el.tagName === "TEXTAREA" ? el.value : el.innerText || el.textContent || "";
        return String(t).replace(/\s+/g, " ").trim().slice(0, 1000);
    }
    if (typeof document.addEventListener === "function") document.addEventListener("mouseover", e => {
        for (let el = e.target, k = 0; el && el !== document.body && k < CLIP_DEPTH; el = el.parentElement, k++) {
            if (!(el instanceof HTMLElement) || el.tagName === "SELECT" || el.tagName === "CANVAS") continue;
            const auto = el.dataset.clipTitle;
            if (el.title && el.title !== auto) return;  // the page's own tooltip, here or nearer the pointer
            if (clipped(el)) {
                const t = wholeText(el);
                if (t && el.title !== t) { el.title = t; el.dataset.clipTitle = t; }
                return;
            }
            if (auto !== undefined) { el.removeAttribute("title"); delete el.dataset.clipTitle; }
        }
    }, {passive: true});
})();
