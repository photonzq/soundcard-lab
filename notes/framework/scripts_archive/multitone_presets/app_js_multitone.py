# Gives the main page's source dialog (frontend/web/app.js) the multitone's Signal list and Tone levels field, as
# generator_js_multitone.py gave the Generator page's (plan Section 123): the level is the peak of the tones' sum, each
# tone takes its share from Tone levels (plot.js, mtTones), and a standard signal fills both fields. Run from the
# repository root.
import pathlib

p = pathlib.Path("frontend/web/app.js")
s = p.read_text(encoding="utf-8")

edits = [
    # the fields that follow the gateway's record
    ('                       "src-repeat", "src-period", "src-order", "src-seed", "src-ramp", "src-bperiod", "src-bon",\n'
     '                       "src-tones"];\n',
     '                       "src-repeat", "src-period", "src-order", "src-seed", "src-ramp", "src-bperiod", "src-bon",\n'
     '                       "src-tones", "src-tone-db", "src-signal"];\n'),
    # the level of a multitone is the peak of its tones' sum; its tones' levels and its signal follow
    ('    follow("src-freq", s.freq); follow("src-freq2", s.freq2); follow("src-level", s.level_db);\n',
     '    follow("src-freq", s.freq); follow("src-freq2", s.freq2);\n'
     '    follow("src-level", s.kind === "multitone" ? mtLevelDb(s) : s.level_db);  // a multitone\'s: the sum\'s peak\n'),
    ('    follow("src-tones", s.tones.map(t => t[0]).join(" "));\n',
     '    follow("src-tones", s.tones.map(t => t[0]).join(" "));\n'
     '    follow("src-tone-db", mtRelText(mtRel(s.tones)));\n'
     '    follow("src-signal", MT_SIGNALS[s.signal] ? s.signal : "");\n'),
    # the message: each tone with its own level, and the signal's name while the fields hold it
    ('    const tones = $("src-tones").value.split(/[\\s,;]+/).map(parseFloat).filter(isFinite).slice(0, 4)'
     '.map(f => [f, level]);\n',
     "    // a multitone: each tone's level from Tone levels and the level, the peak of the tones' sum (Section 123); the\n"
     "    // signal the list shows, if the fields still hold it\n"
     '    const shown = $("src-signal").value;\n'
     '    const signal = kind === "multitone" && shown && mtSignalOf($("src-tones").value, $("src-tone-db").value) === '
     'shown ?\n'
     '        shown : "";\n'
     '    const tones = mtTones($("src-tones").value, $("src-tone-db").value, level, signal);\n'),
    ('            ramp_ms: num("src-ramp", 10), tones, channels: maskOf("src-outs"),\n',
     '            ramp_ms: num("src-ramp", 10), tones, signal, channels: maskOf("src-outs"),\n'),
    # the source's line under the dialog
    ("// source's level field does (sourceLevelLabel, plot.js): \"-20.0 dBFS peak\", \"dBFS rms\" for the noises, and the peak\n"
     "// of each tone for a multitone.\n"
     'const sourceLevelWords = kind => RMS_KINDS.includes(kind) ? "dBFS rms" : kind === "multitone" ? '
     '"dBFS peak per tone" :\n'
     '    "dBFS peak";\n',
     "// source's level field does (sourceLevelLabel, plot.js): \"-20.0 dBFS peak\", \"dBFS rms\" for the noises, and the peak\n"
     "// of the tones' sum for a multitone (Section 123).\n"
     'const sourceLevelWords = kind => RMS_KINDS.includes(kind) ? "dBFS rms" : kind === "multitone" ? '
     '"dBFS peak of the sum" :\n'
     '    "dBFS peak";\n'),
    ('    if (Array.isArray(name)) name = name[s.sub] || name[0];\n'
     '    let t = `Source ${k + 1}: ${name}`;\n',
     '    if (Array.isArray(name)) name = name[s.sub] || name[0];\n'
     '    if (s.kind === "multitone" && MT_SIGNALS[s.signal]) name += `, ${MT_SIGNALS[s.signal].name}`;\n'
     '    let t = `Source ${k + 1}: ${name}`;\n'),
    # a changed field restarts a playing source; the list fills the fields; typing sets the list
    ('["src-shape", "src-sweep", "src-dist", "src-colour", "src-phases", "src-freq", "src-freq2", "src-tones", '
     '"src-level",\n',
     '["src-shape", "src-sweep", "src-dist", "src-colour", "src-phases", "src-freq", "src-freq2", "src-tones",\n'
     ' "src-tone-db", "src-level",\n'),
    ('$("src-burst").addEventListener("click", () => {\n',
     "// A standard signal fills the multitone's tones and their levels, and a playing source changes to it; tones or\n"
     "// levels typed set the list to the signal they hold, or to Custom (Section 123).\n"
     '$("src-signal").addEventListener("change", () => {\n'
     '    const key = $("src-signal").value;\n'
     '    if (MT_SIGNALS[key]) {\n'
     '        $("src-tones").value = MT_SIGNALS[key].tones.join(" ");\n'
     '        $("src-tone-db").value = mtRelText(mtSignalRel(key));\n'
     '    }\n'
     '    if (sourcePlays()) startSource();\n'
     '});\n'
     'for (const id of ["src-tones", "src-tone-db"])\n'
     '    $(id).addEventListener("input", () => {\n'
     '        $("src-signal").value = mtSignalOf($("src-tones").value, $("src-tone-db").value);\n'
     '    });\n'
     '$("src-burst").addEventListener("click", () => {\n'),
]
for old, new in edits:
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"expected one match, found {n}: {old[:70]!r}")
    s = s.replace(old, new)

p.write_text(s, encoding="utf-8", newline="")
lines = s.split("\n")
print("app.js written")
