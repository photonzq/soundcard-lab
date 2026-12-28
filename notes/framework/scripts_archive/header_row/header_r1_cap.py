"""framework_plan.md Section 68.8: the messages' room of 8 characters (the user's R1 with 8ch) set by header.js within
the room the row leaves, rather than by a class in style.css, so that it never adds to the row's overlap of the links
in a window too narrow for the row's fixed parts. Rewrites the summary's block in frontend/web/header.js and the
messages' rules in frontend/web/style.css. Argument: the repository's root. Each anchor must occur once.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def apply(path, pairs):
    p = root / path
    raw = p.read_bytes()
    if b"\0" in raw:
        raise SystemExit(f"{path}: a NUL byte (a stale read)")
    t = raw.decode("utf-8")
    crlf = "\r\n" in t  # a file kept with CRLF line ends (style.css in this checkout)
    if crlf:
        t = t.replace("\r\n", "\n")
    for a, b in pairs:
        if t.count(a) != 1:
            raise SystemExit(f"{path}: the anchor occurs {t.count(a)} times: {a[:70]!r}")
        t = t.replace(a, b)
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


js = (root / "frontend/web/header.js").read_bytes().decode("utf-8")
start = js.index("    // The summary's slot gives up its empty room before the messages give any")
end = js.index("        markMessages();  // the page's first status")
end = js.index("    }\n", end) + len("    }\n")
OLD = js[start:end]
NEW = '''    // The summary's slot gives up its empty room before the messages give any (framework_plan.md, Section 68.6, the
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
'''
apply("frontend/web/header.js", [(OLD, NEW)])

css = (root / "frontend/web/style.css").read_bytes().decode("utf-8")
if "--hdr-msgs-min" not in css:  # once only: a second run finds it applied
  apply("frontend/web/style.css", [
    ("/* While any message shows (header.js marks it has-msg), the messages keep at least 8 characters' room, a word or two\n"
     "   and the ellipsis, in a row too short for the summary's text as well (framework_plan.md, Section 68.8, the user's\n"
     "   R1 with 8ch); header.js keeps the summary's minimum below what the row leaves besides. */\n"
     ".header-msgs.has-msg { min-width: 8ch; }\n",
     ""),
    (".header-msgs { flex: 0 1 auto; min-width: 0; display: flex;",
     "/* While any message shows, the messages keep 8 characters' room, a word or two and the ellipsis, also in a row too\n"
     "   short for the summary's text, as far as the row has it: --hdr-msgs-min, which header.js sets (framework_plan.md,\n"
     "   Section 68.8, the user's R1 with 8ch). */\n"
     ".header-msgs { flex: 0 1 auto; min-width: var(--hdr-msgs-min, 0px); display: flex;"),
])
print("rewritten")
