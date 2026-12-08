// Snapshot buttons on the pages (any element with the attribute data-snapshot): each asks the gateway to take a
// snapshot of every result it has (POST /api/snapshot; notes/framework/interfaces.md, Section 8.2) and shows the
// gateway's answer in the page's element with the attribute data-snapshot-msg. The snapshots are listed on the Files
// page. The Save CSV links of the plots are plain links to /api/trace/KEY.csv and need no script.
"use strict";

(function () {
    document.querySelectorAll("[data-snapshot]").forEach(b => b.addEventListener("click", async () => {
        const out = document.querySelector("[data-snapshot-msg]");
        const say = (text, error) => {
            if (!out) return;
            out.textContent = text;
            out.className = "small" + (error ? " status-error" : "");
        };
        b.disabled = true;
        try {
            const r = await fetch("/api/snapshot", {method: "POST"});
            const m = await r.json();
            say(m.message, m.level === "error");
        } catch (e) {
            say("The gateway is not reachable.", true);
        } finally {
            b.disabled = false;
        }
    }));
})();
