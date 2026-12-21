# Page checks of the multitone's standard signals (plan Section 123): the Generator page's summary of a multitone now
# gives the peak of the tones' sum, its peak and rms in volts (generator_page_check.js, a deliberate change of its
# reference); the main page sends each tone's level and the signal's name, follows them from the state, and names the
# signal in its sources' line (page_logic_check.js). Run from the repository root.
import pathlib

edits = {
    "frontend/checks/generator_page_check.js": [
        ('check("a multitone: \'Multitone, 2 tones\' over its level per tone (1 = yes)",\n'
         '      btL[4].lines.join("|") === "Multitone, 2 tones|-17.0 dBV, 141.4 mV rms per tone" ? 1 : 0, 1, 0);\n',
         "// two tones of -20 dBFS each: the sum's peak -13.98 dBFS, -10.97 dBV with K = 2 V (+3.01 dB), 2 x 0.1 x 2 V =\n"
         "// 400 mV peak and half that rms (Eq. 488: sqrt(2 x 0.01 / 2) / 0.2 = 0.5)\n"
         'check("a multitone: \'Multitone, 2 tones\' over the peak of their sum, its peak and rms (1 = yes)",\n'
         '      btL[4].lines.join("|") === "Multitone, 2 tones|-11.0 dBV, 400 mV peak, 200 mV rms" ? 1 : 0, 1, 0);\n'),
    ],
    "frontend/checks/page_logic_check.js": [
        ('check("multitone: three tones parsed from the field", srcm.tones.length, 3, 0);\n',
         'check("multitone: three tones parsed from the field", srcm.tones.length, 3, 0);\n'
         "// plan Section 123: each tone's share of the level, the peak of the tones' sum (Eq. 488)\n"
         "const sumPeakDb = tones => 20 * Math.log10(tones.reduce((a, t) => a + 10 ** (t[1] / 20), 0));\n"
         'check("multitone: the tones\' sum peaks at the level (dBFS)", sumPeakDb(srcm.tones), srcm.level_db, 1e-9);\n'
         'check("  levels not typed for the third tone: equal to the others (dB)", srcm.tones[2][1] - srcm.tones[0][1], 0,\n'
         '      1e-12);\n'
         'check("  a custom signal: no name sent (1 = empty)", srcm.signal === "" ? 1 : 0, 1, 0);\n'
         'elements["src-signal"].value = "smpte";\n'
         'fire("src-signal");\n'
         'check("SMPTE picked: its tones and levels in the fields (1 = 60 7000, 0 -12.04)",\n'
         '      elements["src-tones"].value === "60 7000" && elements["src-tone-db"].value === "0 -12.04" ? 1 : 0, 1, 0);\n'
         'fire("src-start");\n'
         'srcm = sent.filter(m => m.type === "source").pop();\n'
         'check("SMPTE sent with its name (1 = yes)", srcm.signal === "smpte" ? 1 : 0, 1, 0);\n'
         'check("  the 60 Hz tone 4/5 of the peak (dB re the level)", srcm.tones[0][1] - srcm.level_db, 20 * Math.log10(0.8),\n'
         '      1e-9);\n'
         'check("  the 7 kHz tone 1/5 of it (dB re the level)", srcm.tones[1][1] - srcm.level_db, 20 * Math.log10(0.2), 1e-9);\n'
         'elements["src-tones"].value = "60 7001";\n'
         'fire("src-tones");\n'
         'check("another tone typed: the list back to Custom (1 = yes)", elements["src-signal"].value === "" ? 1 : 0, 1, 0);\n'
         'elements["src-tones"].value = "60 7000";\n'
         'fire("src-tones");\n'
         'check("  the signal\'s tones again: the list on SMPTE (1 = yes)", elements["src-signal"].value === "smpte" ? 1 : 0,\n'
         '      1, 0);\n'
         'elements["src-signal"].value = "";\n'
         'elements["src-tones"].value = "700, 2100 3500";\n'),
        ('check("this page\'s \\"bursts kept; …\\": a warning in the caution colour (1 = yes)",\n'
         '      line("src-state").text.includes("bursts kept") && line("src-state").warning ? 1 : 0, 1, 0);\n',
         'check("this page\'s \\"bursts kept; …\\": a warning in the caution colour (1 = yes)",\n'
         '      line("src-state").text.includes("bursts kept") && line("src-state").warning ? 1 : 0, 1, 0);\n'
         "// a CCIF multitone playing in the chosen slot (plan Section 123): its fields follow, its line names it\n"
         "st = JSON.parse(JSON.stringify(baseState));\n"
         "st.sources[kSrc] = Object.assign(st.sources[kSrc], {kind: \"multitone\", sub: 0, level_db: -20, applied_db: -20,\n"
         "    tones: [[19000, -20 + 20 * Math.log10(0.5)], [20000, -20 + 20 * Math.log10(0.5)]], signal: \"ccif\", info: 2,\n"
         "    on: true, playing: true, message: \"\"});\n"
         "deliver(JSON.stringify(st));\n"
         'check("a CCIF multitone in the state: the list, tones, levels and level follow (1 = yes)",\n'
         '      elements["src-signal"].value === "ccif" && elements["src-tones"].value === "19000 20000" &&\n'
         '      elements["src-tone-db"].value === "0 0" && Number(elements["src-level"].value) === -20 ? 1 : 0, 1, 0);\n'
         'check(`  its line: the signal and the peak of the sum ("${line("src-state").text}"; 1 = yes)`,\n'
         '      line("src-state").text.includes(`Source ${kSrc + 1}: multitone, CCIF, -20.0 dBFS peak of the sum, ` +\n'
         '                                      "crest factor 2.00") ? 1 : 0, 1, 0);\n'
         "st.sources[kSrc].signal = undefined;\n"
         "deliver(JSON.stringify(st));\n"
         'check("  the state without a name: the list on Custom (1 = yes)", elements["src-signal"].value === "" ? 1 : 0, 1, 0);\n'),
    ],
}
for name, pairs in edits.items():
    p = pathlib.Path(name)
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{name}: expected one match, found {n}: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    long = [i + 1 for i, line in enumerate(s.split("\n")) if len(line.rstrip("\r")) > 120]
    print(name, "written")

# The usability check's label of the multitone's level (frontend/checks/usability_interactions_check.py) was changed
# with it by hand: "Peak level of each tone (dBFS)" became "Peak level of the sum (dBFS)".
