"""Cache the theme colours read by cssVar (plot.js and lockin.js)."""
import sys

OLD = 'const cssVar = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();'
NEW = '''// The theme's colours, read once each: getComputedStyle on every use would make the browser recompute styles in the
// middle of drawing whenever the page had just changed (a readout written, a class toggled). The colours are fixed while
// a page is open (style.css, and /theme.css which the gateway writes from the Windows accent when it starts); should
// the system's light or dark setting change, the cache is emptied and the plots drawn again.
const cssCache = new Map();
function cssVar(name) {
    let v = cssCache.get(name);
    if (v === undefined) {
        v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
        cssCache.set(name, v);
    }
    return v;
}
if (typeof matchMedia === "function")
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
        cssCache.clear();
        if (typeof requestDraw === "function") requestDraw();
    });'''

for path in sys.argv[1:]:
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    if s.count(OLD) != 1:
        raise SystemExit(f"{path}: anchor found {s.count(OLD)} times")
    s = s.replace(OLD, NEW.replace("\n", nl))
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", path)
