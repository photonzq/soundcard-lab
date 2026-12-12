"""Clipped text shown whole on hover, on every page (the user: whenever text can be clipped, hovering must reveal it
in full; interfaces.md, Section 9.6): a handler in header.js, which every page loads. Run from the repository's root."""
from pathlib import Path
P = Path("frontend/web/header.js")
raw = P.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
END = "\n})();\n"
assert s.rstrip("\n").endswith("})();") and s.count(END) >= 1
i = s.rindex(END)
BLOCK = '''
    // ---- clipped text shown whole on hover --------------------------------------------------------------------------
    // Wherever a text is cut (an ellipsis, a clipped box, a clamp of lines, a text field narrower than its value),
    // resting the pointer on it shows the whole text as a tooltip (interfaces.md, Section 9.6). Done when the pointer
    // comes over an element, for it and the few elements around it, so that it costs nothing while the page runs: an
    // element that cuts its text and has no title of its own gets its whole text as its title, kept in
    // data-clip-title, so that a title the page sets itself is never overwritten; once the text fits again the title
    // is removed. The lists keep the routine above.
    const CLIP_DEPTH = 4;  // the element under the pointer and up to three around it
    function clipped(el) {
        const cs = getComputedStyle(el);
        if (el.tagName === "INPUT" || el.tagName === "TEXTAREA") return el.scrollWidth > el.clientWidth + 1;
        const cutX = cs.overflowX !== "visible" || cs.textOverflow === "ellipsis";
        const cutY = cs.overflowY !== "visible" || (cs.webkitLineClamp && cs.webkitLineClamp !== "none");
        return (cutX && el.scrollWidth > el.clientWidth + 1) ||
            (cutY && el.scrollHeight > el.clientHeight + 1 && cs.overflowY !== "auto" && cs.overflowY !== "scroll");
    }
    function wholeText(el) {
        const t = el.tagName === "INPUT" || el.tagName === "TEXTAREA" ? el.value : el.innerText || el.textContent || "";
        return String(t).replace(/\\s+/g, " ").trim().slice(0, 1000);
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
'''
s = s[:i] + "\n" + BLOCK.rstrip("\n") + s[i:]
P.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", P)
