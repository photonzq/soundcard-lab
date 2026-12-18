"""The FRA page's saves in one place (the user's choice: the buttons together, the files apart): the Distortion plot's
Save CSV (a synchronised sweep's harmonics, on their 1/24-octave grid) and the Room acoustics panel's Save CSV (the
ISO 3382 parameters per band) move from the plots' headings into the Measurements panel's row after Save norm., as
Save harm. and Save room, shown only while the measurement picked last has them (the user: "these buttons only
appear when applicable"); they stay last in the row, so their coming and going moves no other button. In
frontend/web/fra.html, fra.js, frontend/checks/fra_page_check.js and notes/framework/interfaces.md (Sections 13.3,
13.4 and the history's section). Each anchor must be found once; line ends are kept. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, pairs):
    path = root / rel
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{rel}: anchor found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    path.write_bytes(s.encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("frontend/web/fra.html", [
    ('<button type="button" id="fra-dist-csv" title="The THD and the 2nd to the 5th harmonic against frequency as a CSV file" hidden>Save CSV</button>', ""),
    ('\n                <button type="button" id="fra-room-csv" title="The ISO 3382 room parameters per band as a CSV file">Save CSV</button>', ""),
    ('                <button id="fra-hist-save-rel" type="button" disabled title="Saves the measurement picked last relative to the reference, as CSV">Save norm.</button>\n',
     '                <button id="fra-hist-save-rel" type="button" disabled title="Saves the measurement picked last relative to the reference, as CSV">Save norm.</button>\n'
     '                <button id="fra-dist-csv" type="button" hidden title="Saves the THD and the 2nd to the 5th harmonic of the measurement picked last, a synchronised sweep, with their noise floors, on their own frequencies (1/24 octave apart), as CSV">Save harm.</button>\n'
     '                <button id="fra-room-csv" type="button" hidden title="Saves the ISO 3382 room parameters per band of the measurement picked last, as CSV">Save room</button>\n'),
])

edit("frontend/web/fra.js", [
    ('    for (const id of ["dist-csv", "dist-noise-key", "dist-note"]) put(el(id), "hidden", !swept);\n',
     '    for (const id of ["dist-noise-key", "dist-note"]) put(el(id), "hidden", !swept);\n'),
    ('    el("room-csv").disabled = !bands.length;\n', ""),
    ('    put(el("hist-save-rel"), "disabled", !last || !ref || last.id === ref.id);\n',
     '    put(el("hist-save-rel"), "disabled", !last || !ref || last.id === ref.id);\n'
     '    // a swept run\'s harmonics (1/24 octave apart) and room parameters (per band), whose frequencies are not the\n'
     '    // response\'s, in files of their own, beside Save and shown only while the measurement picked last has them (the\n'
     '    // user\'s choice); last in the row, so that their coming and going moves no other button\n'
     '    put(el("dist-csv"), "hidden", !harmonicsShown());\n'
     '    const roomNow = roomShown();\n'
     '    put(el("room-csv"), "hidden", !(roomNow && roomNow.bands && roomNow.bands.length));\n'),
    ("// The Distortion plot's own Save CSV for a synchronised sweep's harmonics (Section 13.3), on their frequencies, which\n"
     "// are not the gated response's:",
     "// Save harm., in the Measurements panel: a synchronised sweep's harmonics (Section 13.3), on their frequencies,\n"
     "// which are not the gated response's:"),
])

edit("frontend/checks/fra_page_check.js", [
    ('        check("  its Save CSV shown (1 = shown)", $("dist-csv").hidden ? 0 : 1, 1, 0);\n',
     '        check("  Save harm. shown in the Measurements panel (1 = shown)", $("dist-csv").hidden ? 0 : 1, 1, 0);\n'),
    ('        check("a stepped measurement picked last: the sweep\'s Save CSV, line and key \\"noise\\" hidden (1 = hidden)",\n',
     '        check("a stepped measurement picked last: Save harm., the sweep\'s line and key \\"noise\\" hidden (1 = hidden)",\n'),
    ('        $("room-csv").click();\n',
     '        check("  Save room shown in the Measurements panel (1 = shown)", $("room-csv").hidden ? 0 : 1, 1, 0);\n'
     '        $("room-csv").click();\n'),
])

edit("notes/framework/interfaces.md", [
    ("text's grey, keyed \"noise\", and the readout gives it last. Its own Save CSV writes `frequency_hz`, `thd_dbc`,\n"
     "`hd2_dbc` to `hd5_dbc`, `thd_noise_dbc` and `hd2_noise_dbc` to `hd5_noise_dbc` (empty where not read), since these\n"
     "frequencies are not the gated response's.",
     "text's grey, keyed \"noise\", and the readout gives it last. **Save harm.**, in the Measurements panel after Save\n"
     "norm. and shown only while the measurement picked last has them, writes `fra-N-harmonics.csv` with `frequency_hz`,\n"
     "`thd_dbc`, `hd2_dbc` to `hd5_dbc`, `thd_noise_dbc` and `hd2_noise_dbc` to `hd5_noise_dbc` (empty where not read), a\n"
     "file of its own since these frequencies are not the gated response's."),
    ("message/window line, and its own **Save CSV** (`fra-N-room.csv`, N the measurement's number in the history, Section\n"
     "30.6; one row per band).",
     "message/window line. **Save room**, in the Measurements panel after Save harm. and shown only while the\n"
     "measurement picked last has room parameters, writes `fra-N-room.csv` (N the measurement's number in the history,\n"
     "Section 30.6; one row per band)."),
    ("pressed while it is shown normalized; `#fra-hist-save` (Save) saves it as CSV; `#fra-hist-save-rel` (Save norm.),\n"
     "enabled while a reference is marked and another measurement is picked last, saves it relative to the reference.",
     "pressed while it is shown normalized; `#fra-hist-save` (Save) saves it as CSV; `#fra-hist-save-rel` (Save norm.),\n"
     "enabled while a reference is marked and another measurement is picked last, saves it relative to the reference;\n"
     "`#fra-dist-csv` (Save harm.) and `#fra-room-csv` (Save room) save a synchronised sweep's harmonics and its room\n"
     "parameters, which lie on grids of their own (1/24 octave apart; per band) and so go to files of their own (Sections\n"
     "13.3 and 13.4). The user chose the buttons together in this row, the files apart; the two are shown only while the\n"
     "measurement picked last has what they save, and they stay last in the row, so that no other button moves."),
])
