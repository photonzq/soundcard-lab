"""The Meters page's harmonic readings (interfaces.md, Section 26.6): in frontend/web/meters.html a Harmonics setting in
the toolbar (on or off, the reference tone, the window, an information icon, the gateway's refusal) and a table of the
readings per channel under it; in meters.js the setting kept with the page's other settings and sent to the gateway on
connecting and on every change, and the table drawn from each meters message in the units chosen, "no reading" while
the tone is off or changing. Each replacement must match once.
Usage: python meters_harmonics_page.py <repository root>"""
import sys
from pathlib import Path

WEB = Path(sys.argv[1]) / "frontend" / "web"


def once(t, old, new, name):
    n = t.count(old)
    if n != 1:
        raise SystemExit(f"{name}: expected one match, found {n}: {old[:90]!r}")
    return t.replace(old, new)


p = WEB / "meters.html"
t = p.read_text(encoding="utf-8")
t = once(t, ".trend-body canvas { flex: 1; min-height: 0; }\n",
         ".trend-body canvas { flex: 1; min-height: 0; }\n"
         ".harm-tools { display: inline-flex; align-items: baseline; gap: 6px; }\n"
         "#mt-harm { flex: none; overflow-x: auto; }\n", "meters.html")
t = once(t, '        <button type="button" id="mt-default">Default panels</button>\n',
         '        <button type="button" id="mt-default">Default panels</button>\n'
         '        <span class="harm-tools"><label><input type="checkbox" id="mt-harm-on"> Harmonics</label>'
         '<button type="button" class="info" id="mt-harm-help-i" data-info="mt-harm-help" aria-label="Information">'
         '&#xE946;</button><span id="mt-harm-help" class="info-pop" popover="manual">The engine reads every input channel '
         'over each update interval coherently at the reference tone\'s frequency f and at its harmonics k f below 0.49 fs, '
         'against the tone\'s own phase, by the demodulator the sweeps use: the fundamental\'s level (dB re a full-scale '
         'sine, or the units chosen) and its phase against the tone, THD from harmonics 2 to 10, and harmonics 2 to 5 '
         '(dBc). Whole periods: the largest whole number of the tone\'s periods in the interval, a noise bandwidth of 1 '
         'bin of them; Hann: the whole interval, 1.5 bins. An interval in which the tone is off, or changes its frequency '
         'or level, gives no reading. The engine computes them only while this box is ticked and a Meters page is '
         'open.</span>'
         '<select id="mt-harm-tone" aria-label="Reference tone of the harmonic readings">'
         '<option value="0" selected>Tone 1</option><option value="1">Tone 2</option><option value="2">Tone 3</option>'
         '<option value="3">Tone 4</option></select>'
         '<select id="mt-harm-window" aria-label="Window of the harmonic readings">'
         '<option value="periods" selected>Whole periods</option><option value="hann">Hann</option></select>'
         '<span id="mt-harm-msg" class="small status-error" role="status"></span></span>\n', "meters.html")
t = once(t, '    <div id="mt-grid" class="meter-grid"></div>\n',
         '    <section id="mt-harm" class="panel" hidden>\n'
         '        <table id="mt-harm-table" class="counters small"></table>\n'
         '    </section>\n'
         '    <div id="mt-grid" class="meter-grid"></div>\n', "meters.html")
p.write_text(t, encoding="utf-8", newline="\n")
print("meters.html: the Harmonics setting and table")

p = WEB / "meters.js"
t = p.read_text(encoding="utf-8")
t = once(t,
         "// gateway's measurements in the readout (Section 18). A trend plot at the bottom draws chosen readings against time.\n",
         "// gateway's measurements in the readout (Section 18). A trend plot at the bottom draws chosen readings against time.\n"
         "// With Harmonics ticked, a table under the toolbar shows the engine's coherent harmonic readings of each channel\n"
         "// (Section 26.6).\n", "meters.js")
t = once(t,
         "    localStorage.setItem(STORE, JSON.stringify({interval: $(\"mt-interval\").value, panels: keep,\n",
         "    localStorage.setItem(STORE, JSON.stringify({interval: $(\"mt-interval\").value, panels: keep,\n"
         "                                                harmonics: harmSetting(),\n", "meters.js")
t = once(t,
         "    if (s && s.interval) $(\"mt-interval\").value = s.interval;\n",
         "    if (s && s.interval) $(\"mt-interval\").value = s.interval;\n"
         "    if (s && s.harmonics) {\n"
         "        $(\"mt-harm-on\").checked = s.harmonics.on === true;\n"
         "        if ([\"0\", \"1\", \"2\", \"3\"].includes(String(s.harmonics.tone))) $(\"mt-harm-tone\").value = String(s.harmonics.tone);\n"
         "        if ([\"periods\", \"hann\"].includes(s.harmonics.window)) $(\"mt-harm-window\").value = s.harmonics.window;\n"
         "    }\n", "meters.js")
t = once(t,
         "    // the calibration in force: units.js offers what it allows and calls unitsChanged when the units shown change\n"
         "    CalUnits.update(m);\n}\n",
         "    // the harmonic readings' refusal by the engine, if any (Section 26.6)\n"
         "    const hm = (m.meters_harmonics && m.meters_harmonics.message) || \"\";\n"
         "    if ($(\"mt-harm-msg\").textContent !== hm) $(\"mt-harm-msg\").textContent = hm;\n"
         "    // the calibration in force: units.js offers what it allows and calls unitsChanged when the units shown change\n"
         "    CalUnits.update(m);\n}\n", "meters.js")
t = once(t,
         "    fillTrendUnits();\n    trendAuto.clear();\n    renderTraceList();\n    scheduleTrend();\n}\n",
         "    fillTrendUnits();\n    trendAuto.clear();\n    renderTraceList();\n    scheduleTrend();\n"
         "    showHarmonics();\n}\n", "meters.js")
t = once(t,
         "        (c ? \"; a channel reached full scale\" : \"\") + (m.channels.some(x => x.break) ? \"; a break in the data\" : \"\");\n"
         "    onUpdate(\"meters\");\n}\n",
         "        (c ? \"; a channel reached full scale\" : \"\") + (m.channels.some(x => x.break) ? \"; a break in the data\" : \"\");\n"
         "    onUpdate(\"meters\");\n"
         "    showHarmonics();\n}\n"
         "\n"
         "// ---- the harmonic readings (interfaces.md, Section 26.6) ------------------------------------------------------------\n"
         "// The setting goes to the gateway, which has the engine compute them only while a Meters page is open with it on.\n"
         "// The table: per channel the tone's frequency, the fundamental's level in the units chosen (its offset, Eq. 76 or\n"
         "// 79; dBFS where the channel cannot be converted), its phase against the tone, THD in dB and % and harmonics 2 to\n"
         "// 5 in dBc, or \"no reading\" for an interval in which the tone was off or changing.\n"
         "function harmSetting() {\n"
         "    return {on: $(\"mt-harm-on\").checked, tone: parseInt($(\"mt-harm-tone\").value, 10), window: $(\"mt-harm-window\").value};\n"
         "}\n"
         "\n"
         "function sendHarmonics() {\n"
         "    send({type: \"meters\", harmonics: harmSetting()});\n"
         "    save();\n"
         "    showHarmonics();\n"
         "}\n"
         "\n"
         "function showHarmonics() {\n"
         "    const on = $(\"mt-harm-on\").checked;\n"
         "    $(\"mt-harm-tone\").disabled = $(\"mt-harm-window\").disabled = !on;\n"
         "    $(\"mt-harm\").hidden = !on;\n"
         "    if (!on) return;\n"
         "    const chans = lastMeters ? lastMeters.channels : [];\n"
         "    const table = $(\"mt-harm-table\");\n"
         "    if (!chans.length) { showIn(table, \"<tr><td>Waiting for the meters.</td></tr>\"); return; }\n"
         "    if (chans.every(c => c.harmonics === null || c.harmonics === undefined)) {\n"
         "        showIn(table, \"<tr><td>This engine gives no harmonic readings.</td></tr>\");\n"
         "        return;\n"
         "    }\n"
         "    const tone = `tone ${parseInt($(\"mt-harm-tone\").value, 10) + 1}`;\n"
         "    let html = \"<tr><th>Channel</th><th class=\\\"num\\\">f (Hz)</th><th class=\\\"num\\\">Fundamental</th>\" +\n"
         "        \"<th class=\\\"num\\\">Phase (°)</th><th class=\\\"num\\\">THD (dB)</th><th class=\\\"num\\\">THD (%)</th>\" +\n"
         "        \"<th class=\\\"num\\\">2nd</th><th class=\\\"num\\\">3rd</th><th class=\\\"num\\\">4th</th><th class=\\\"num\\\">5th (dBc)</th></tr>\";\n"
         "    chans.forEach((c, ch) => {\n"
         "        const h = c.harmonics;\n"
         "        if (!h || !h.reading) {\n"
         "            html += `<tr><td>Ch ${ch + 1}</td><td colspan=\"9\">no reading (${tone} off or changing)</td></tr>`;\n"
         "            return;\n"
         "        }\n"
         "        const off = CalUnits.offset(ch, \"input\");\n"
         "        const unit = off === null ? \"dBFS\" : CalUnits.levelUnit(ch, \"input\");\n"
         "        const lv = h.level_dbfs === null ? null : h.level_dbfs + (off || 0);\n"
         "        html += `<tr><td>Ch ${ch + 1}</td><td class=\"num\">${fnum(h.freq_hz, 5, 2, false)}</td>` +\n"
         "            `<td class=\"num\">${fnum(lv, 3, 2, true)} ${unit}</td><td class=\"num\">${fnum(h.phase_deg, 3, 2, true)}</td>` +\n"
         "            `<td class=\"num\">${fnum(h.thd_db, 3, 2, true)}</td><td class=\"num\">${fnum(h.thd_pct, 2, 4, false)}</td>` +\n"
         "            h.hd_dbc.map(v => `<td class=\"num\">${fnum(v, 3, 1, true)}</td>`).join(\"\") + \"</tr>\";\n"
         "    });\n"
         "    showIn(table, html);\n"
         "}\n", "meters.js")
t = once(t,
         "        send({type: \"meters\", interval_s: parseFloat($(\"mt-interval\").value)});\n    };\n",
         "        send({type: \"meters\", interval_s: parseFloat($(\"mt-interval\").value)});\n"
         "        send({type: \"meters\", harmonics: harmSetting()});  // the setting kept in this browser (Section 26.6)\n"
         "    };\n", "meters.js")
t = once(t,
         "$(\"mt-tr-csv\").addEventListener(\"click\", saveCsv);\n",
         "$(\"mt-tr-csv\").addEventListener(\"click\", saveCsv);\n"
         "[\"mt-harm-on\", \"mt-harm-tone\", \"mt-harm-window\"].forEach(id => $(id).addEventListener(\"change\", sendHarmonics));\n",
         "meters.js")
t = once(t, "load();\nconnect();\n", "load();\nshowHarmonics();\nconnect();\n", "meters.js")
p.write_text(t, encoding="utf-8", newline="\n")
print("meters.js: the harmonic readings")
