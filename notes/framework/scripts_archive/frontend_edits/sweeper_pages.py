"""The pages for the general sweeper (interfaces.md, Sections 26.4 and 8.3): the link "Sweeps" after "FRA" in the shared
header of every page, and the frequency-response page without its Level sweep method (frontend/web/fra.html and
fra.js): the method's option, its fields, its two plots, its state, messages, drawing, start, cancel and CSV. The
stepped sine's distortion plot and the other methods stay. Each replacement must match once.
Usage: python sweeper_pages.py <repository root>"""
import re
import sys
from pathlib import Path

WEB = Path(sys.argv[1]) / "frontend" / "web"
LINK = '        <a href="/fra" target="scm-fra">FRA</a>\n'
NEW_LINK = LINK + '        <a href="/sweeps" target="scm-sweeps">Sweeps</a>\n'


def once(t, old, new, name):
    n = t.count(old)
    if n != 1:
        raise SystemExit(f"{name}: expected one match, found {n}: {old[:90]!r}")
    return t.replace(old, new)


def cut(t, start, end, name, keep_end=True):
    """Removes from `start` up to `end` (kept when keep_end), each matched once."""
    if t.count(start) != 1 or t.count(end) != 1:
        raise SystemExit(f"{name}: cut markers not unique: {start[:60]!r} / {end[:60]!r}")
    a, b = t.index(start), t.index(end)
    if b < a:
        raise SystemExit(f"{name}: end before start")
    return t[:a] + (t[b:] if keep_end else t[b + len(end):])


# ---- the header's links ----
for page in sorted(WEB.glob("*.html")):
    t = page.read_text(encoding="utf-8")
    if "/sweeps" in t or LINK not in t:
        continue
    page.write_text(once(t, LINK, NEW_LINK, page.name), encoding="utf-8", newline="\n")
    print(f"{page.name}: link added")

# ---- fra.html ----
p = WEB / "fra.html"
t = p.read_text(encoding="utf-8")
if 'value="level"' not in t:  # edited by an earlier run that stopped in fra.js
    print("fra.html: already without the level sweep")
else:
    t = once(t, '                            <option value="level">Level sweep</option>\n', "", "fra.html")
    t = re.sub(r'                        <label for="fra-level-[a-z]+" data-fra-level hidden>[^<]*</label>\n'
               r'                        <input id="fra-level-[a-z]+"[^>]*data-fra-level[^>]*>\n', "", t)
    if "data-fra-level " in t or "data-fra-level>" in t:
        raise SystemExit("fra.html: a level field is left")
    t = t.replace(" data-fra-not-level", "")
    t = cut(t, '        <div id="fra-leveldist-panel" class="panel plot" hidden>', "    </section>\n</main>", "fra.html")
    p.write_text(t, encoding="utf-8", newline="\n")
    print("fra.html: the level sweep removed")

# ---- fra.js ----
p = WEB / "fra.js"
t = p.read_text(encoding="utf-8")
t = once(t,
         "// Distortion against level: the gateway's own sweep of the test tone (interfaces.md, Section 21), with its own runs.\n"
         "let levelStatus = {run: 0, phase: \"idle\", done: 0, total: 0}, levelResult = null, levelCursor = null;\n"
         "let pending = false;\n"
         "const measuring = () => [\"aligning\", \"measuring\", \"analyzing\"].includes(status.phase) ||\n"
         "    levelStatus.phase === \"measuring\";\n"
         "const impulseMode = () => method.value === \"impulse\";\n"
         "const levelMode = () => method.value === \"level\";\n",
         "let pending = false;\n"
         "const measuring = () => [\"aligning\", \"measuring\", \"analyzing\"].includes(status.phase);\n"
         "const impulseMode = () => method.value === \"impulse\";\n", "fra.js")
t = cut(t, "const levelPlots = [\n", "const impulsePlot = new Plot(", "fra.js")
t = once(t,
         "// 22.2), so the page applies only the calibration's factors: the gain of the plan's Eq. (82) on the magnitude, the\n"
         "// impulse response and the level sweep's gain, and the offsets of Eqs. (76) and (79) on the level sweep's axes and on\n"
         "// the stimulus level fields. The phase, the group delay, the coherence and the distortion in dBc or % are ratios of\n"
         "// like quantities and stay as measured. Every plot here ranges its axes from the values it shows, so no axis range\n"
         "// kept in full scale needs converting; the level fields' limits are converted with their values (levelFields below).\n",
         "// 22.2), so the page applies only the calibration's factors: the gain of the plan's Eq. (82) on the magnitude and the\n"
         "// impulse response, and the offsets of Eqs. (76) and (79) on the stimulus level field. The phase, the group delay,\n"
         "// the coherence and the distortion in dBc are ratios of like quantities and stay as measured. Every plot here\n"
         "// ranges its axes from the values it shows, so no axis range kept in full scale needs converting; the level field's\n"
         "// limits are converted with its value (levelFields below). Distortion against level is on the Sweeps page.\n",
         "fra.js")
t = once(t,
         "// The outputs a result's stimulus played on. A level sweep's result carries its mask; an FRA result carries only the\n"
         "// mask's lowest output, its reference channel (interfaces.md, Section 8.5), so the shared setting stands in for the\n",
         "// The outputs a result's stimulus played on. A result that carries its mask gives it; an FRA result carries only the\n"
         "// mask's lowest output, its reference channel (interfaces.md, Section 8.5), so the shared setting stands in for the\n",
         "fra.js")
t = once(t, "// The gain's scale for an FRA result, a gated result, an impulse or a level sweep (fra_math.js, fraGainScale), with\n",
         "// The gain's scale for an FRA result, a gated result or an impulse (fra_math.js, fraGainScale), with\n", "fra.js")
t = once(t,
         "    {name: \"level\", fsText: \"Stimulus peak\", text: \"Stimulus level\"},\n"
         "    {name: \"level-start\", fsText: \"Start level\", text: \"Start level\"},\n"
         "    {name: \"level-stop\", fsText: \"Stop level\", text: \"Stop level\"},\n",
         "    {name: \"level\", fsText: \"Stimulus peak\", text: \"Stimulus level\"},\n", "fra.js")
t = once(t, "// A level field's value in dBFS, as sent (interfaces.md, Sections 13 and 21.2): the level kept in dBFS while the field\n",
         "// A level field's value in dBFS, as sent (interfaces.md, Section 13): the level kept in dBFS while the field\n",
         "fra.js")
# showState
t = once(t,
         "    const level = levelMode();\n"
         "    const paired = mode.value === \"pair\" && !level;\n",
         "    const paired = mode.value === \"pair\";\n", "fra.js")
t = once(t,
         "        \"[data-fra-step], [data-fra-impulse], [data-fra-generated], [data-fra-level], [data-fra-not-level]\")) {\n"
         "        item.hidden = (item.hasAttribute(\"data-fra-step\") && (swept || level)) ||\n"
         "            (item.hasAttribute(\"data-fra-level\") && !level) ||\n"
         "            (item.hasAttribute(\"data-fra-not-level\") && level) ||\n",
         "        \"[data-fra-step], [data-fra-impulse], [data-fra-generated]\")) {\n"
         "        item.hidden = (item.hasAttribute(\"data-fra-step\") && swept) ||\n", "fra.js")
t = once(t,
         "    const shown = level ? levelStatus : status;\n"
         "    progress.max = shown.total || 1;\n"
         "    progress.value = shown.done;\n",
         "    progress.max = status.total || 1;\n"
         "    progress.value = status.done;\n", "fra.js")
t = once(t,
         "        level ? \"The test tone plays each level in turn on the outputs chosen; after the settling time a block of \" +\n"
         "            \"the dwell's length is taken from the response input and measured as the main page measures a \" +\n"
         "            \"spectrum, in the main page's measurement band. The sweep stops at the first level where the input clips.\" :\n",
         "", "fra.js")
t = cut(t, "function showLevelStatus(next) {\n", "function showStatus(next) {\n", "fra.js")
t = once(t,
         "    if (levelMode()) {  // the level sweep's messages own the line while its method is chosen\n"
         "        showState();\n"
         "        return;\n"
         "    }\n", "", "fra.js")
t = cut(t, "    const level = levelMode();\n    for (const id of [\"leveldist-panel\", \"levelgain-panel\"])",
        "    const swept = impulseMode();\n    const data = result = swept ? gatedResult : steppedResult;\n", "fra.js")
t = once(t, "    if (!result || setting === \"off\" || levelMode()) return null;\n",
         "    if (!result || setting === \"off\") return null;\n", "fra.js")
t = cut(t, "// Distortion and gain against the generator's level: a linear axis in dBFS", "function connect() {\n", "fra.js")
t = once(t,
         "        else if (m.type === \"fra_level_status\") showLevelStatus(m);\n"
         "        else if (m.type === \"fra_level_result\") {\n"
         "            if (m.run >= (levelResult?.run ?? 0)) levelResult = m;\n"
         "            if (levelMode()) displayResult();\n"
         "        }\n", "", "fra.js")
t = once(t,
         "            else if (m.ok && m.action === \"level_start\" && m.run > levelStatus.run)\n"
         "                showLevelStatus({run: m.run, phase: \"measuring\", done: 0, total: m.total, message: m.message});\n"
         "            else if (m.ok && (m.action === \"cancel\" || m.action === \"level_cancel\")) {\n",
         "            else if (m.ok && m.action === \"cancel\") {\n", "fra.js")
t = cut(t, "    if (levelMode()) {  // distortion against level: the gateway's sweep of the test tone",
        "    const ref = mode.value === \"pair\" ? get(\"reference\") : -1;\n", "fra.js")
t = once(t,
         "    socket.send(JSON.stringify({type: \"fra\", action: levelStatus.phase === \"measuring\" ? \"level_cancel\" : \"cancel\"}));\n",
         "    socket.send(JSON.stringify({type: \"fra\", action: \"cancel\"}));\n", "fra.js")
t = cut(t, "    if (levelMode()) {\n        const r = levelResult;\n        if (!r?.points?.length) return;\n",
        "    const swept = result.method === \"impulse\";\n    const dual = result.reference >= 0 && !swept;\n"
        "    const hasDist = ", "fra.js")
for word in ("levelMode", "levelResult", "levelStatus", "levelCursor", "drawLevel", "levelPlots", "level_start",
             "leveldist", "levelgain"):
    if word in t:
        raise SystemExit(f"fra.js: {word} is left")
p.write_text(t, encoding="utf-8", newline="\n")
print("fra.js: the level sweep removed")
