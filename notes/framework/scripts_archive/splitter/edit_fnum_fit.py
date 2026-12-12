"""fnum keeps its box's width and fits the value in it (the user's choice; interfaces.md, Section 9; ui_audit.md,
LAY-1): plot.js and its copy in lockin.js. Run from the repository's root."""
from pathlib import Path
OLD = """function fnum(v, int, dec, signed) {
    const t = fixedText(v, dec);
    return fw(t, Math.max((signed ? 1 : 0) + int + (dec > 0 ? dec + 1 : 0), t.length));
}"""
NEW = """function fnum(v, int, dec, signed) {
    const w = (signed ? 1 : 0) + int + (dec > 0 ? dec + 1 : 0), full = fixedText(v, dec);
    const t = full.length <= w ? full : fitText(v, dec, w);
    const title = t !== full && Number.isFinite(v) ? ` title="${+v.toPrecision(10)}"` : "";
    return `<span class="fw" style="width:${Math.max(w, t.length)}ch"${title}>${t}</span>`;
}

// v in at most `max` characters (interfaces.md, Section 9): with `dec` decimals, fewer while it is too long, then in
// scientific notation; a box of fewer than 5 characters cannot hold even that, and gets the shortest form.
function fitText(v, dec, max) {
    if (v === null || v === undefined || Number.isNaN(v) || !Number.isFinite(v)) return fixedText(v, dec);
    let d = dec, t = fixedText(v, d);
    while (t.length > max && d > 0) t = fixedText(v, --d);
    return t.length <= max ? t : sciText(v, Math.max(0, max - 6 - (v < 0 ? 1 : 0)));
}"""
for path in ("frontend/web/plot.js", "frontend/web/lockin.js"):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    assert s.count(OLD) == 1, path
    s = s.replace(OLD, NEW)
    # the comment before fnum says the box widens: say what it does now
    s = s.replace("// v with `dec` decimals in a box wide enough for `int` integer digits and, if `signed`, a sign.",
                  "// v with `dec` decimals in a box wide enough for `int` integer digits and, if `signed`, a sign; a value that\n"
                  "// needs more room is fitted in the box (fitText), its full value as the box's title, so the box keeps its width.")
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)
