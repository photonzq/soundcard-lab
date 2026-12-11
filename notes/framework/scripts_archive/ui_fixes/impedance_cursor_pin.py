"""A click on an Impedance plot pins the cursor (ui_audit.md, IMP-32; the user's choice): the values at it then stay
when the pointer leaves or moves, so that they can be selected and copied, and another click releases it at the
pointer. A new result without that frequency, or none, releases it. "where"'s frequency says "pinned"; the "At the
cursor" bubble says how. Edits frontend/web/impedance.js, impedance.html and the page's check, each by exact text
replacement in the file's own line endings. Run from the repository root:

    python notes/framework/scripts_archive/ui_fixes/impedance_cursor_pin.py
"""
import sys

EDITS = {
    "frontend/web/impedance.js": [
        ("let socket, deviceState, imp = null, result = null, cursor = null, spot = null;\n",
         "let socket, deviceState, imp = null, result = null, cursor = null, spot = null;\n"
         "let pinned = false;  // a click on a plot pinned the cursor (ui_audit.md, IMP-32)\n"),
        ('    put($("defs-at"), cursor !== null && result?.f?.length ? `(values at ${hz(result.f[cursor])})` : "(values at the cursor)");\n',
         '    put($("defs-at"), cursor !== null && result?.f?.length ?\n'
         '        `(values at ${hz(result.f[cursor])}${pinned ? ", pinned" : ""})` : "(values at the cursor)");\n'),
        ("for (const [name, p] of Object.entries(plots)) {\n"
         '    p.canvas.addEventListener("pointermove", event => {\n'
         "        if (!result?.f?.length) return;\n"
         '        if (name === "nyquist") {\n'
         "            // the point nearest the pointer on the screen\n"
         "            let best = null, bd = Infinity;\n"
         "            const re = result.z_re, im = result.z_im;\n"
         "            const xs = re.filter(Number.isFinite), ys = im.filter(Number.isFinite);\n"
         "            const rx = [Math.min(...xs), Math.max(...xs)], ry = [Math.min(...ys), Math.max(...ys)];\n"
         "            for (let i = 0; i < re.length; i++) {\n"
         "                if (!Number.isFinite(re[i]) || !Number.isFinite(im[i])) continue;\n"
         "                const dx = (re[i] - rx[0]) / ((rx[1] - rx[0]) || 1) * p.pw + p.m.l - event.offsetX;\n"
         "                const dy = (ry[1] - im[i]) / ((ry[1] - ry[0]) || 1) * p.ph + p.m.t - event.offsetY;\n"
         "                const d = dx * dx + dy * dy;\n"
         "                if (d < bd) { bd = d; best = i; }\n"
         "            }\n"
         "            cursor = best;\n"
         "        } else cursor = nearestFrequency(p, event);\n"
         "        redraw();\n"
         "    });\n"
         '    p.canvas.addEventListener("pointerleave", () => { cursor = null; redraw(); });\n'
         "}\n",
         "// The step at the pointer: on the complex plane the point nearest it on the screen, on the other plots the nearest\n"
         "// frequency.\n"
         "function cursorAt(name, p, event) {\n"
         '    if (name !== "nyquist") return nearestFrequency(p, event);\n'
         "    let best = null, bd = Infinity;\n"
         "    const re = result.z_re, im = result.z_im;\n"
         "    const xs = re.filter(Number.isFinite), ys = im.filter(Number.isFinite);\n"
         "    const rx = [Math.min(...xs), Math.max(...xs)], ry = [Math.min(...ys), Math.max(...ys)];\n"
         "    for (let i = 0; i < re.length; i++) {\n"
         "        if (!Number.isFinite(re[i]) || !Number.isFinite(im[i])) continue;\n"
         "        const dx = (re[i] - rx[0]) / ((rx[1] - rx[0]) || 1) * p.pw + p.m.l - event.offsetX;\n"
         "        const dy = (ry[1] - im[i]) / ((ry[1] - ry[0]) || 1) * p.ph + p.m.t - event.offsetY;\n"
         "        const d = dx * dx + dy * dy;\n"
         "        if (d < bd) { bd = d; best = i; }\n"
         "    }\n"
         "    return best;\n"
         "}\n"
         "// The cursor follows the pointer until a click pins it; then it stays, through moves and the pointer leaving, so that\n"
         "// its values can be selected and copied, until another click releases it at the pointer (ui_audit.md, IMP-32).\n"
         "for (const [name, p] of Object.entries(plots)) {\n"
         '    p.canvas.addEventListener("pointermove", event => {\n'
         "        if (!result?.f?.length || pinned) return;\n"
         "        cursor = cursorAt(name, p, event);\n"
         "        redraw();\n"
         "    });\n"
         '    p.canvas.addEventListener("click", event => {\n'
         "        if (!result?.f?.length) return;\n"
         "        cursor = cursorAt(name, p, event);\n"
         "        pinned = !pinned && cursor !== null;\n"
         "        redraw();\n"
         "    });\n"
         '    p.canvas.addEventListener("pointerleave", () => {\n'
         "        if (pinned) return;\n"
         "        cursor = null;\n"
         "        redraw();\n"
         "    });\n"
         "}\n"),
        ("    if (result && cursor !== null && cursor >= result.f.length) cursor = null;\n",
         "    if (result && cursor !== null && cursor >= result.f.length) cursor = null;\n"
         "    if (!result || cursor === null) pinned = false;\n"),
    ],
    "frontend/web/impedance.html": [
        ('id="imp-coherence-help" class="info-pop info-math" popover="manual">The magnitude-squared coherence ',
         'id="imp-coherence-help" class="info-pop info-math" popover="manual">A click on a plot pins the cursor, so that '
         'these values stay when the pointer leaves and can be copied; another click releases it. The magnitude-squared '
         'coherence '),
    ],
    "frontend/checks/impedance_page_check.js": [
        ('checkText("IMP-18: the |Z| readout\'s default names no equation the page does not show", $("abs-cursor").textContent,\n'
         '          "dashed: uncorrected");\n',
         'checkText("IMP-18: the |Z| readout\'s default names no equation the page does not show", $("abs-cursor").textContent,\n'
         '          "dashed: uncorrected");\n'
         '// IMP-32: a click pins the cursor; the pointer leaving and moving keep it; another click releases it\n'
         '$("abs").dispatch("pointermove", {offsetX: 60, offsetY: 20});\n'
         'const atFollow = $("defs-at").textContent;\n'
         'check(`IMP-32: the cursor follows the pointer ("${atFollow}"; 1 = yes)`, /^\\(values at .* Hz\\)$/.test(atFollow) ? 1 : 0, 1, 0);\n'
         '$("abs").dispatch("click", {offsetX: 60, offsetY: 20});\n'
         '$("abs").dispatch("pointerleave");\n'
         '$("abs").dispatch("pointermove", {offsetX: 0, offsetY: 20});\n'
         'checkText("IMP-32: pinned by a click, it stays through the pointer leaving and moving", $("defs-at").textContent,\n'
         '          atFollow.replace(/\\)$/, ", pinned)"));\n'
         'check(`IMP-32: the |Z| readout keeps its value ("${$("abs-cursor").textContent}"; 1 = yes)`,\n'
         '      / Hz: /.test($("abs-cursor").textContent) ? 1 : 0, 1, 0);\n'
         '$("abs").dispatch("click", {offsetX: 60, offsetY: 20});\n'
         'checkText("IMP-32: another click releases it at the pointer", $("defs-at").textContent, atFollow);\n'
         '$("abs").dispatch("pointerleave");\n'
         'checkText("IMP-32: released, the pointer leaving clears it", $("defs-at").textContent, "(values at the cursor)");\n'),
    ],
}


def main():
    texts = {}
    for path, edits in EDITS.items():
        text = open(path, encoding="utf-8", newline="").read()
        eol = "\r\n" if "\r\n" in text else "\n"
        for old, new in edits:
            old, new = old.replace("\n", eol), new.replace("\n", eol)
            if text.count(old) != 1:
                sys.exit(f"{path}: {text.count(old)} matches of {old[:70]!r}; nothing written")
            text = text.replace(old, new)
        texts[path] = text
    for path, text in texts.items():
        open(path, "w", encoding="utf-8", newline="").write(text)
        print(f"{path}: {len(EDITS[path])} edits")


if __name__ == "__main__":
    main()
