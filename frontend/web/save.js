// Snapshot buttons on the pages (any element with the attribute data-snapshot): each asks the gateway to take a
// snapshot of every result it has (POST /api/snapshot; notes/framework/interfaces.md, Section 8.2) and shows the
// gateway's answer in the page's element with the attribute data-snapshot-msg. The snapshots are listed on the Files
// page. The Save CSV links of the plots are plain links to /api/trace/KEY.csv and need no script.
//
// The answer has one line on every page (the rule of [data-snapshot-msg] in style.css: one line tall also when empty,
// cut with an ellipsis), with its full text as the line's title (ui_audit.md, MTR-3 and SHR-5). A snapshot taken reads
// "Took snap-20261210-162038." on the line; the list of its traces and the folder it was saved to, which the gateway's
// answer goes on to give, are in the title. The line is not cleared after a time: whether it should be is the user's
// call (SHR-5).
"use strict";

const ScmSnapshot = (() => {
    // The visible text of an answer: "Took <name>." for a snapshot taken, the answer itself for anything else (a
    // refusal, "Nothing to take: …", a folder that could not be written).
    function shortText(message, level) {
        const text = String(message || "");
        const taken = /^Took (\S+) \(/.exec(text);
        return taken && level !== "error" ? `Took ${taken[1]}.` : text;
    }

    // The line's text, its title and the error colour; its other classes (small, the page's own) are left alone.
    function say(out, text, title, error) {
        if (!out) return;
        out.textContent = text;
        out.title = title;
        out.classList.toggle("status-error", Boolean(error));
    }

    document.querySelectorAll("[data-snapshot]").forEach(b => b.addEventListener("click", async () => {
        const out = document.querySelector("[data-snapshot-msg]");
        b.disabled = true;
        try {
            const r = await fetch("/api/snapshot", {method: "POST"});
            const m = await r.json();
            say(out, shortText(m.message, m.level), String(m.message || ""), m.level === "error");
        } catch (e) {
            say(out, "The gateway is not reachable.", "The gateway is not reachable.", true);
        } finally {
            b.disabled = false;
        }
    }));
    return {shortText};
})();
