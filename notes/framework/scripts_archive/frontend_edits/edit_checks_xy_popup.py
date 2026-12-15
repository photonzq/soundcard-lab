r"""frontend/checks/header_check.js and replies_check.js: the X-Y window (xy.html; framework_plan.md, Section 76) is a
window the main page opens from its scope, not a page of the header's links. It carries the shared header (its ten
links, checked as on every page) but has no link of its own, so its heading and title are its own name, "X-Y", and it
has no connection to the gateway of its own (xy.js gets everything from the main page; header.js keeps its own
connection and never uses replies.js), so it loads no replies.js. The checks count 11 pages with the shared header
and in web/, and check that xy.js opens no WebSocket. Each anchor must occur exactly once. Argument: the path of
frontend/checks.

    python edit_checks_xy_popup.py <path to frontend/checks>"""
import sys
from pathlib import Path

CHECKS = Path(sys.argv[1])


def patch(name, edits):
    p = CHECKS / name
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{name}: anchor found {n} times: {old[:90]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"patched {name}")


patch("header_check.js", [
    ("""    check("the pages with the shared header (sweeps.html among them)", pages.filter(p =>
        fs.readFileSync(path.join(WEB, p), "utf8").includes('class="page-links"')).length, 10, 0);
    // Each page's heading and window title are its link's name (ui_audit.md, SHR-16).
    for (const page of pages) {
        const html = fs.readFileSync(path.join(WEB, page), "utf8");
        const own = LINKS.find(l => l[0] === (page === "index.html" ? "/" : "/" + page.replace(/\\.html$/, "")));""",
     """    // The windows a page opens (the X-Y window, from the main page's scope; interfaces.md, Section 33) carry the shared
    // header but have no link of their own: their heading and title are their own name.
    const POPUPS = {"xy.html": "X–Y"};
    check("the pages with the shared header (sweeps.html among them), and the X–Y window", pages.filter(p =>
        fs.readFileSync(path.join(WEB, p), "utf8").includes('class="page-links"')).length,
          10 + Object.keys(POPUPS).length, 0);
    // Each page's heading and window title are its link's name (ui_audit.md, SHR-16), a window's its own name.
    for (const page of pages) {
        const html = fs.readFileSync(path.join(WEB, page), "utf8");
        const own = POPUPS[page] ? [null, null, POPUPS[page]] :
            LINKS.find(l => l[0] === (page === "index.html" ? "/" : "/" + page.replace(/\\.html$/, "")));"""),
])

patch("replies_check.js", [
    ("""console.log("the ten pages");
const pages = fs.readdirSync(WEB).filter(f => f.endsWith(".html")).sort();
check("pages in web/", pages.length, 10, 0);""",
     """console.log("the ten pages and the X–Y window");
const pages = fs.readdirSync(WEB).filter(f => f.endsWith(".html")).sort();
check("pages in web/ (ten and the X–Y window)", pages.length, 11, 0);
// The X-Y window (interfaces.md, Section 33) has no connection to the gateway of its own: the main page hands it its
// traces and pictures, and the header keeps its own connection, which never takes a page message. So it loads no
// replies.js, and its script opens no WebSocket.
const NO_CONNECTION = {"xy.html": "xy.js"};
for (const [page, script] of Object.entries(NO_CONNECTION)) {
    const html = fs.readFileSync(path.join(WEB, page), "utf8"), js = fs.readFileSync(path.join(WEB, script), "utf8");
    check(`${page}: no connection of its own (${script} opens no WebSocket) and no replies.js (1 = yes)`,
          yes(!/new WebSocket\\(/.test(js) && !html.includes("/static/replies.js")), 1, 0);
}"""),
    ("""for (const page of pages) {
    const html = fs.readFileSync(path.join(WEB, page), "utf8");
    const scripts = [...html.matchAll(""",
     """for (const page of pages.filter(p => !NO_CONNECTION[p])) {
    const html = fs.readFileSync(path.join(WEB, page), "utf8");
    const scripts = [...html.matchAll("""),
])
