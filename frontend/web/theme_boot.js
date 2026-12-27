// The page's light or dark theme (framework_plan.md, Section 165.7, design B of Section 165.5). Loaded in the head of
// every page, after its stylesheets and before its body, so that the theme is set before the first paint and a dark
// page does not flash light while it loads. The choice is kept by this browser with the other display settings
// (display.js, the key "scm-display", its field `theme`): "system" follows the system's light or dark setting as the
// browser reports it (the media query prefers-color-scheme), "light" and "dark" hold whatever the system says. The
// effective theme is the attribute data-theme of the root element, "light" or "dark", on which style.css keys the dark
// values; each change of it raises the event "scm-theme" on the document, on which the plots empty their colour caches
// and draw again (plot.js, lockin.js). display.js passes a choice made in the gear, or in another tab, to set().
(() => {
    "use strict";
    const CHOICES = ["system", "light", "dark"];
    let choice = "system";
    try {
        const s = JSON.parse(globalThis.localStorage?.getItem("scm-display") || "{}");
        if (CHOICES.includes(s?.theme)) choice = s.theme;
    } catch { /* no storage, or a private window: the system's setting */ }
    const query = typeof matchMedia === "function" ? matchMedia("(prefers-color-scheme: dark)") : null;
    const root = typeof document !== "undefined" ? document.documentElement : null;

    function effective() {
        return choice === "dark" || (choice === "system" && !!query?.matches) ? "dark" : "light";
    }
    function apply() {
        if (!root) return;
        const theme = effective();
        if (root.dataset.theme === theme) return;
        root.dataset.theme = theme;
        try { document.dispatchEvent(new Event("scm-theme")); } catch { /* a document without events */ }
    }
    apply();
    query?.addEventListener?.("change", apply);  // the system's setting, which matters while the choice is "system"

    globalThis.ScmTheme = {
        CHOICES,
        get choice() { return choice; },
        get theme() { return effective(); },
        set(next) {
            choice = CHOICES.includes(next) ? next : "system";
            apply();
        },
    };
})();
