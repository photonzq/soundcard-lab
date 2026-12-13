"""zoom_logic_check.js: the checks run on both copies of the zoom code, plot.js's and lockin.js's (the user's choice),
each taken from its file between the section's heading and end marker with the file's own niceStep; a first check
says that the two sections are the same text. Two parts are added: a second y axis (the Meters trend's), and an x axis
that streams (a strip chart: the view stays while x is zoomed, follows again at Home, follows under a y zoom alone).
Usage: python edit_zoom_check_copies.py <path to frontend/checks/zoom_logic_check.js>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")


def sub(old, new):
    global s
    n = s.count(old)
    assert n == 1, f"{n} matches for: {old[:80]!r}"
    s = s.replace(old, new)


sub("""// Checks the zoom of the plots (notes/framework/interfaces.md, Section 9.8) in plot.js, with stand-in plots, canvases
// and buttons and pointer events fed to the zoom's own handlers: values at pixels on linear and logarithmic axes, the
// four rules of the rectangle, Zoom turning off after a rectangle, the least width, the equal scales, the shared x
// axis of a group, Undo, Home, the dropping of a view, Escape, the buttons, the page's handlers kept out of a drag, and
// the grids of any range. No browser, gateway or engine is used.""",
    """// Checks the zoom of the plots (notes/framework/interfaces.md, Section 9.8) in both copies of its code, plot.js's and
// lockin.js's (the same text: the first check compares them), with stand-in plots, canvases and buttons and pointer
// events fed to the zoom's own handlers: values at pixels on linear and logarithmic axes, the four rules of the
// rectangle, Zoom turning off after a rectangle, the least width, the equal scales, the shared x axis of a group, Undo,
// Home, the dropping of a view, Escape, the buttons, the page's handlers kept out of a drag, a second y axis, an x axis
// that streams, and the grids of any range. Each copy is taken from its file between the section's heading and its end
// marker, with the file's own niceStep. No browser, gateway or engine is used.""")

sub("""// ---- stand-ins ------------------------------------------------------------------------------------------------------
const docListeners = {};""",
    """// The zoom section of a file, from its heading to its end marker, and the file's niceStep (linearTicks uses it).
const HEAD = "// ---- zooming a plot (interfaces.md, Section 9.8)", END = "// ---- end of zooming a plot";
function cut(src, name) {
    const i = src.indexOf(`function ${name}(`);
    if (i < 0) throw new Error(`${name} not found`);
    const end = /\\n}/.exec(src.slice(i));
    return src.slice(i, i + end.index + end[0].length);
}
function zoomSection(file) {
    const src = fs.readFileSync(path.join(WEB, file), "utf8").replace(/\\r\\n/g, "\\n");
    const a = src.indexOf(HEAD), b = src.indexOf(END);
    if (a < 0 || b < a) throw new Error(`${file}: no zoom section`);
    return {section: src.slice(a, b), niceStep: cut(src, "niceStep")};
}
const FILES = ["plot.js", "lockin.js"], SECTIONS = Object.fromEntries(FILES.map(f => [f, zoomSection(f)]));
check("lockin.js holds the same zoom section as plot.js (1 = the same text)",
      SECTIONS["lockin.js"].section === SECTIONS["plot.js"].section ? 1 : 0, 1, 0);
for (const FILE of FILES) {
console.log(`==== ${FILE}`);
// ---- stand-ins ------------------------------------------------------------------------------------------------------
const docListeners = {};""")

sub("""vm.runInContext(fs.readFileSync(path.join(WEB, "plot.js"), "utf8") +
    "\\nthis.Zoom = Zoom; this.ZoomGroup = ZoomGroup; this.zoomButtons = zoomButtons; this.axisValue = axisValue;" +
    "\\nthis.axisFraction = axisFraction; this.linearTicks = linearTicks; this.logTicks = logTicks;", sandbox, {filename: "plot.js"});""",
    """vm.runInContext(SECTIONS[FILE].niceStep + "\\n" + SECTIONS[FILE].section +
    "\\nthis.Zoom = Zoom; this.ZoomGroup = ZoomGroup; this.zoomButtons = zoomButtons; this.axisValue = axisValue;" +
    "\\nthis.axisFraction = axisFraction; this.linearTicks = linearTicks; this.logTicks = logTicks;", sandbox, {filename: FILE});""")

sub("""console.log("grids of any range");""",
    """console.log("a second y axis (the Meters trend's right-hand axis)");
const PY = plotStandIn(), zy = new Zoom(PY);
const homeY = {x: [0, 100], y: [0, 10], y2: [-60, 0]};
let vy = zy.view(homeY);
check("at home the second axis's range is its home range (lower end)", vy.y2[0], -60, 0);
zy.setActive(true);
drag(PY, 100, 30, 300, 150);  // the rows 30 to 150 of 300: 0.9 to 0.5 of the height from the bottom
vy = zy.view(homeY);
check("the rectangle's rows on y: lower end", vy.y[0], 5, 1e-12);
check("the rectangle's rows on y: upper end", vy.y[1], 9, 1e-12);
check("the same rows on the second axis: lower end (-60 + 0.5 x 60)", vy.y2[0], -30, 1e-12);
check("the same rows on the second axis: upper end (-60 + 0.9 x 60)", vy.y2[1], -6, 1e-12);
check("y2Zoomed (1 = yes)", vy.y2Zoomed ? 1 : 0, 1, 0);
zy.undo();
check("Undo drops the second axis's view too (1 = home)", zy.view(homeY).y2Zoomed ? 0 : 1, 1, 0);
zy.setActive(true);
drag(PY, 100, 30, 300, 150);
zy.reset("y");
check("reset of y drops both y views (1 = home)", zy.yView === null && zy.yView2 === null ? 1 : 0, 1, 0);

console.log("an x axis that streams (a strip chart, its home ending at the newest value)");
const PT = plotStandIn(), zt = new Zoom(PT);
const strip = t => ({x: [t - 30, t], y: [0, 1]});
zt.view(strip(100));
zt.setActive(true);
drag(PT, 100, 20, 300, 280);  // x from 0.2 to 0.6 of the width of 70 to 100 s: 76 to 88 s
let vt = zt.view(strip(130));
check("thirty seconds later the zoomed x view stays: lower end (s)", vt.x[0], 76, 1e-9);
check("  upper end (s)", vt.x[1], 88, 1e-9);
zt.home();
vt = zt.view(strip(130));
check("at Home it follows again: upper end (s)", vt.x[1], 130, 0);
zt.setActive(true);
drag(PT, 200, 50, 202, 250);  // a narrow rectangle: y alone
vt = zt.view(strip(140));
check("under a y zoom alone it keeps following: upper end (s)", vt.x[1], 140, 0);
check("  and y is zoomed (1 = yes)", vt.yZoomed ? 1 : 0, 1, 0);

console.log("grids of any range");""")

sub("""check("logTicks over a sixth of a decade: a linear grid (count in 1000..1500 Hz)", logTicks(1000, 1500).length, 6, 0);
""",
    """check("logTicks over a sixth of a decade: a linear grid (count in 1000..1500 Hz)", logTicks(1000, 1500).length, 6, 0);
}
""")

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("zoom_logic_check.js edited;", "CRLF" if crlf else "LF")
