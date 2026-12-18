"""The Lock-in page's side of plan Section 92 as the user chose it: in frontend/web/lockin.html the quantities PLL
frequency and PLL phase error in Strip chart shows, and a Show row of tickboxes (demodulators 1 to 8, PLLs 1 and 2,
kept in the browser) with its bubble; in lockin.js the strip chart's PLL lines (the frequency as the sum of the frame's
two 32-bit parts, in Hz; the phase error in rad; an automatic range), the tickboxes' filter on the strip chart and the
X-Y plot, and the empty plot's texts; in lockin.css the Show row may wrap. Each anchor must be found once; line ends are
kept as each file has them. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
WEB = root / "frontend" / "web"


def edit(name, pairs):
    path = WEB / name
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{name}: anchor found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    path.write_bytes(s.encode("utf-8"))
    print(f"{name}: {len(pairs)} edits")


ticks = "".join(
    f'<label title="Draw demodulator {j} in the strip chart and the X-Y plot"><input type="checkbox" id="li-show-d{j}" '
    f'data-persist checked><span id="li-show-dk{j}">{j}</span></label> ' for j in range(1, 9))
ticks += '<span class="small">PLL</span> ' + "".join(
    f'<label title="Draw PLL {p} in the strip chart for its frequency or phase error"><input type="checkbox" '
    f'id="li-show-p{p}" data-persist checked><span id="li-show-pk{p}">{p}</span></label> ' for p in (1, 2))
SHOW_TIP = ("Show picks what the plots draw. The tickboxes 1 to 8 are the demodulators: their lines on the strip chart "
            "(R, X and Y, or θ) and their points on the X-Y plot; a demodulator that is off has nothing to draw. PLL 1 "
            "and 2 are the PLLs' lines on the strip chart when Strip chart shows is PLL frequency or PLL phase error. "
            "PLL frequency is the PLL's frequency f in Hz on the capture stream's clock, at every output of the lock-in; "
            "PLL phase error is the root mean square of the PLL's phase error in rad. A PLL's line breaks where it was "
            "not yet tracking. Both are in the history for Save CSV too, as PLLn_freq, PLLn_locked (1 when locked) and "
            "PLLn_phase_err. The ticks are kept in this browser.")

edit("lockin.html", [
    ('                    <option value="theta">θ</option>\n                </select>\n',
     '                    <option value="theta">θ</option>\n'
     '                    <option value="pllf">PLL frequency</option>\n'
     '                    <option value="pllerr">PLL phase error</option>\n'
     '                </select>\n'
     '                <span class="li-show-label">Show<button type="button" class="info" id="li-show-about-i" '
     'data-info="li-show-about" aria-label="Information">&#xE946;</button><span id="li-show-about" class="info-pop" '
     f'popover="manual">{SHOW_TIP}</span></span>\n'
     f'                <span id="li-show" class="plot-chs">{ticks.rstrip()}</span>\n'),
])

edit("lockin.css", [], ) if False else None
css = WEB / "lockin.css"
raw = css.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
if "#li-show" not in raw:
    add = (f"/* The Plots panel's Show row (lockin.js, shownDemods, shownPlls): ten tickboxes, which wrap in a narrow panel. */{eol}"
           f"#li-show {{ white-space: normal; }}{eol}")
    css.write_bytes((raw if raw.endswith(eol) else raw + eol).encode("utf-8") + add.encode("utf-8"))
    print("lockin.css: 1 rule")

edit("lockin.js", [
    ("const LI_DEMODS = 8, LI_PLLS = 2, LI_MAX_FRAMES = 100000;",
     "const LI_DEMODS = 8, LI_PLLS = 2, LI_MAX_FRAMES = 100000;\n"
     "// A frame of the lock-in stream: X and Y of each demodulator, then four values of each PLL, its frequency as two\n"
     "// 32-bit parts, its lock and its phase error (interfaces.md, Section 16.2; framework_plan.md, Section 92).\n"
     "const LI_PLL_BASE = 2 * LI_DEMODS, LI_PLL_COLS = 4;"),
    ("function enabled() {\n    const on = [];\n    for (let j = 0; j < LI_DEMODS; j++) if (snap && snap.demods[j].enabled) on.push(j);\n    return on;\n}\n",
     "function enabled() {\n    const on = [];\n    for (let j = 0; j < LI_DEMODS; j++) if (snap && snap.demods[j].enabled) on.push(j);\n    return on;\n}\n"
     "\n"
     "// The Plots panel's Show tickboxes (framework_plan.md, Section 92): the demodulators the strip chart and the X-Y plot\n"
     "// draw, and the PLLs the strip chart draws for the PLL quantities; a box that is missing counts as ticked.\n"
     "const ticked = id => { const b = $(id); return !b || b.checked; };\n"
     "const shownDemods = () => enabled().filter(j => ticked(`li-show-d${j + 1}`));\n"
     "function pllsOn() {\n"
     "    const on = [];\n"
     "    for (let p = 0; p < LI_PLLS; p++) if (snap && snap.plls && snap.plls[p] && snap.plls[p].enabled) on.push(p);\n"
     "    return on;\n"
     "}\n"
     "const shownPlls = () => pllsOn().filter(p => ticked(`li-show-p${p + 1}`));\n"
     "const pllQuantity = () => [\"pllf\", \"pllerr\"].includes($(\"li-quantity\").value);\n"
     "const pllColour = p => COLOURS[(4 + p) % COLOURS.length];  // apart from the first demodulators' colours\n"),
    # the strip chart
    ("    const P = strip, show = $(\"li-quantity\").value, nh = viewN(), on = enabled();\n"
     "    refreshStripX(); refreshStripY();\n"
     "    if (nh < 2 || !on.length) {\n"
     "        P.m.l = 60;\n"
     "        P.begin();\n"
     "        P.message(EMPTY_PLOT);\n",
     "    const P = strip, show = $(\"li-quantity\").value, nh = viewN(), pll = pllQuantity();\n"
     "    const on = pll ? shownPlls() : shownDemods();\n"
     "    // frames of an engine from before the PLLs' columns hold none (a new layout starts the history again)\n"
     "    const pllCols = chart.ch >= LI_PLL_BASE + LI_PLL_COLS * LI_PLLS;\n"
     "    refreshStripX(); refreshStripY();\n"
     "    if (nh < 2 || !on.length || (pll && !pllCols)) {\n"
     "        P.m.l = 60;\n"
     "        P.begin();\n"
     "        P.message(nh < 2 ? EMPTY_PLOT : pll ? (!pllCols ? \"the lock-in's frames carry no PLL\" :\n"
     "            !pllsOn().length ? \"no PLL on\" : \"no PLL ticked under Show\") :\n"
     "            !enabled().length ? EMPTY_PLOT : \"no demodulator ticked under Show\");\n"),
    ("    const lines = [];  // [demodulator, 0: X / R / theta, 1: Y]\n"
     "    for (const j of on) { lines.push([j, 0]); if (show === \"xy\") lines.push([j, 1]); }\n",
     "    const lines = [];  // [demodulator, 0: X / R / theta, 1: Y], or [PLL, 0] for the PLL quantities\n"
     "    for (const j of on) { lines.push([j, 0]); if (show === \"xy\") lines.push([j, 1]); }\n"),
    ("    const fns = lines.map(([j, w]) => {\n        const u = demodUnits(j);\n",
     "    const fns = lines.map(([j, w]) => {\n"
     "        // a PLL: its frequency as the sum of the frame's two 32-bit parts (Hz), or its phase error rms (rad)\n"
     "        if (pll) return show === \"pllf\" ? [LI_PLL_BASE + LI_PLL_COLS * j, (hi, lo) => hi + lo] :\n"
     "            [LI_PLL_BASE + LI_PLL_COLS * j + 3, x => x];\n"
     "        const u = demodUnits(j);\n"),
    ("    const axesKey = show + lines.map(([j, w]) => `${j}${w}`).join(\",\") + plotUnit(on);\n",
     "    const unitKey = pll ? show : plotUnit(on);  // the PLLs' lines are in Hz or rad whatever the units\n"
     "    const axesKey = show + lines.map(([j, w]) => `${j}${w}`).join(\",\") + unitKey;\n"),
    ("    if (show === \"theta\") { lo = -180; hi = 180; } else if (stripScale !== \"auto\") {\n",
     "    if (show === \"theta\") { lo = -180; hi = 180; } else if (stripScale !== \"auto\" && !pll) {\n"),
    ("        const key = show + lines.map(([j, w]) => `${j}${w}`).join(\",\") + plotUnit(on);\n",
     "        const key = show + lines.map(([j, w]) => `${j}${w}`).join(\",\") + unitKey;\n"),
    ("    const sy = view.yZoomed ? niceStep(hi - lo, 5) : show === \"theta\" ? 45 : stripScale !== \"auto\" ?\n",
     "    const sy = view.yZoomed ? niceStep(hi - lo, 5) : show === \"theta\" ? 45 : stripScale !== \"auto\" && !pll ?\n"),
    ("    const ps = show === \"theta\" ? 1 : axisScale(on, Math.max(Math.abs(lo), Math.abs(hi)));\n",
     "    const ps = show === \"theta\" || pll ? 1 : axisScale(on, Math.max(Math.abs(lo), Math.abs(hi)));\n"),
    ("        c.strokeStyle = cssVar(colourOf(j));\n        c.setLineDash(w ? [5, 4] : []);\n",
     "        c.strokeStyle = cssVar(pll ? pllColour(j) : colourOf(j));\n        c.setLineDash(w ? [5, 4] : []);\n"),
    ("    lines.forEach(([j, w], k) => {\n        c.fillStyle = cssVar(colourOf(j));\n        c.fillText(`${name[w]} ${j + 1}`, P.m.l + 8, P.m.t + 6 + 16 * k);\n    });\n"
     "    P.frame(timeAxis.unit + \" (0: latest)\", show === \"theta\" ? \"θ (°)\" : plotUnit(on, ps));\n",
     "    lines.forEach(([j, w], k) => {\n        c.fillStyle = cssVar(pll ? pllColour(j) : colourOf(j));\n"
     "        c.fillText(pll ? `PLL ${j + 1}` : `${name[w]} ${j + 1}`, P.m.l + 8, P.m.t + 6 + 16 * k);\n    });\n"
     "    P.frame(timeAxis.unit + \" (0: latest)\", show === \"theta\" ? \"θ (°)\" : show === \"pllf\" ? \"f (Hz)\" :\n"
     "        show === \"pllerr\" ? \"phase error (rad)\" : plotUnit(on, ps));\n"),
    # the X-Y plot
    ("    const P = polar, nh = viewN(), on = enabled(), c = P.ctx;\n",
     "    const P = polar, nh = viewN(), on = shownDemods(), c = P.ctx;  // the demodulators ticked under Show\n"),
    # the scale control: fixed for theta and the PLL quantities
    ("    fixed: () => $(\"li-quantity\").value === \"theta\", fixedText: \"±180°\"});\n",
     "    fixed: () => [\"theta\", \"pllf\", \"pllerr\"].includes($(\"li-quantity\").value),\n"
     "    get fixedText() { return $(\"li-quantity\").value === \"theta\" ? \"±180°\" : \"Auto\"; }});\n"),
    ("[\"li-quantity\", \"li-span\", \"li-persist\", \"li-fade\"].forEach(id => $(id).addEventListener(\"change\", requestDraw));\n",
     "[\"li-quantity\", \"li-span\", \"li-persist\", \"li-fade\"].forEach(id => $(id).addEventListener(\"change\", requestDraw));\n"
     "// the Show tickboxes: their numbers in the colour of the lines they draw, and a tick redraws\n"
     "for (let j = 0; j < LI_DEMODS; j++) {\n"
     "    const key = $(`li-show-dk${j + 1}`);\n"
     "    if (key && key.style) key.style.color = cssVar(colourOf(j));\n"
     "}\n"
     "for (let p = 0; p < LI_PLLS; p++) {\n"
     "    const key = $(`li-show-pk${p + 1}`);\n"
     "    if (key && key.style) key.style.color = cssVar(pllColour(p));\n"
     "}\n"
     "for (const id of [...Array(LI_DEMODS).keys()].map(j => `li-show-d${j + 1}`)\n"
     "                     .concat([...Array(LI_PLLS).keys()].map(p => `li-show-p${p + 1}`)))\n"
     "    if ($(id)) $(id).addEventListener(\"change\", requestDraw);\n"),
])
