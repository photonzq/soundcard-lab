"""One-off edit of the Files page for plan Section 97: two tables under Presets, Calibrations (the Calibration page's
files) and Impedance fixture sets, each row with its note, size, a JSON download from its page's own route and
Delete, which sends the owning page's own request after a question; their refusals on the folder's line; the lists from
GET /api/calibrations with the page's other lists; and the Your files text naming the JSON kinds the upload places.

Argument: the repository root.
"""
import os
import sys

ROOT = sys.argv[1]


def edit(rel, pairs):
    p = os.path.join(ROOT, rel)
    t = open(p, encoding="utf-8", newline="").read()
    crlf = "\r\n" in t
    t = t.replace("\r\n", "\n")
    for old, new in pairs:
        if t.count(old) != 1:
            sys.exit(f"{rel}: expected one of {old[:70]!r}, found {t.count(old)}")
        t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    open(p, "w", encoding="utf-8", newline="").write(t)
    print("edited", rel)


INFO = '<button type="button" class="info" id="{id}-about-i" data-info="{id}-about" aria-label="Information">&#xE946;</button><span id="{id}-about" class="info-pop" popover="manual">{text}</span>'
CAL_TEXT = ("The Calibration page's saved calibrations, the data folder's calibration folder, by name. Note gives the "
            "file's note, in force for the calibration the gateway holds now, and when the file was last saved. JSON "
            "downloads the file; Delete removes it from the disk after a question, as the Calibration page's Delete "
            "does: a calibration in force stays in force, marked not saved, until another is loaded. Upload under Your "
            "files takes a calibration file saved on another computer into this folder whatever the Folder field says; "
            "Load on the Calibration page puts it in force.")
SET_TEXT = ("The Impedance page's fixture calibration sets, the data folder's impedance_sets folder, by name. Note gives "
            "each set's comment, the steps it holds and when it was saved. JSON downloads the set; Delete removes it "
            "from the disk after a question, as the Impedance page's Delete does. Upload under Your files takes a set "
            "saved on another computer into this folder whatever the Folder field says; Load on the Impedance page "
            "applies it.")

edit("frontend/web/files.html", [
    ('                <table class="counters" id="pre-files"></table>\n',
     '                <table class="counters" id="pre-files"></table>\n'
     '                <h2 style="margin-top: 16px">Calibrations' + INFO.format(id="cal-files", text=CAL_TEXT) + '</h2>\n'
     '                <table class="counters" id="cal-files"></table>\n'
     '                <h2 style="margin-top: 16px">Impedance fixture sets' + INFO.format(id="set-files", text=SET_TEXT) +
     '</h2>\n'
     '                <table class="counters" id="set-files"></table>\n'),
    ("It takes WAV, RF64, CSV and text files; a preset (a .json file whose format is soundcard-preset) goes into the "
     "presets folder instead and appears under Presets.",
     "It takes WAV, RF64, CSV and text files. A .json file goes by its format into a folder of the program's instead, "
     "whatever the Folder field says: a preset (soundcard-preset) into presets, under Presets; a calibration file "
     "(scm-calibration-1) into calibration, under Calibrations, when the Calibration page can load it; a fixture "
     "calibration set (soundcard-impedance-calibration) into impedance_sets, under Impedance fixture sets, when the "
     "Impedance page can load it."),
])

edit("frontend/web/files.js", [
    # the state that brings the owning pages' replies
    ("let pmsg = null;  // the state message that brought the presets' reply (a Delete of the Presets table refused)\n",
     "let pmsg = null;  // the state message that brought the presets' reply (a Delete of the Presets table refused)\n"
     "// the state message that brought the Calibration and Impedance pages' replies (a Delete of the Calibrations or the\n"
     "// Impedance fixture sets table refused; framework_plan.md, Section 97)\n"
     "let cimsg = null;\n"),
    # the refusals on the folder's line
    ("    if (t && f.folder_level === \"error\" && t !== folderDismissed) return t;\n"
     "    return pt && pt !== folderDismissed ? pt : \"\";\n",
     "    // a calibration's or a fixture set's Delete refused, as the owning page answers it (calibration.cpp: \"refused:\n"
     "    // ...\", shown as \"Calibration not deleted: ...\"; impedance.cpp: \"The set was not deleted: ...\")\n"
     "    const cf = cimsg?.calibration?.messages?.file;\n"
     "    const ct = cf && cf.level === \"error\" && ScmReplies.mine(cimsg, \"calibration.messages.file.text\") ?\n"
     "        \"Calibration not deleted: \" + String(cf.text || \"\").replace(/^refused: /, \"\") : \"\";\n"
     "    const im = cimsg?.impedance;\n"
     "    const it = im && im.levels?.sets === \"error\" && /^The set was not deleted/.test(im.messages?.sets || \"\") &&\n"
     "        ScmReplies.mine(cimsg, \"impedance.messages.sets\") ? im.messages.sets : \"\";\n"
     "    if (t && f.folder_level === \"error\" && t !== folderDismissed) return t;\n"
     "    for (const x of [pt, ct, it]) if (x && x !== folderDismissed) return x;\n"
     "    return \"\";\n"),
    # the two tables
    ("// Your files: the files of the data folder's subfolders that are not the program's own (framework_plan.md, Section\n",
     "// The Calibration page's files and the Impedance page's fixture calibration sets (framework_plan.md, Section 97;\n"
     "// GET /api/calibrations), by name, each with its note, its size, a JSON download from its page's own route and\n"
     "// Delete, which sends that page's own request.\n"
     "let calList = null, setList = null;\n"
     "const fileWhen = t => Number.isFinite(t) && t > 0 ? new Date(t * 1000).toLocaleString() : \"\";\n"
     "function showCalFiles() {\n"
     "    if (calList) {\n"
     "        const rows = calList.map(c => {\n"
     "            const what = [c.in_force ? \"in force\" : \"\", c.note, fileWhen(c.mtime) && \"saved \" + fileWhen(c.mtime)]\n"
     "                .filter(Boolean).join(\", \");\n"
     "            return `<tr><td title=\"${esc(c.file)}\">${esc(c.name)}</td><td class=\"small\">${esc(what)}</td>` +\n"
     "                   `<td class=\"num\">${size(c.bytes || 0)}</td>` +\n"
     "                   `<td class=\"act\">${link(\"/calibration/file/\" + encodeURIComponent(c.name) + \".json\", \"JSON\",\n"
     "                                           \"Download \" + c.file)} ` +\n"
     "                   `<button data-act=\"delete_cal\" data-name=\"${esc(c.name)}\"` +\n"
     "                   `${c.in_force ? \" data-force=\\\"1\\\"\" : \"\"}>Delete</button></td></tr>`;\n"
     "        });\n"
     "        rebuild($(\"cal-files\"), rows.length ? \"<colgroup><col><col class=\\\"f-what\\\"><col class=\\\"f-size\\\"><col \" +\n"
     "            \"class=\\\"f-act\\\"></colgroup><tr><th>Calibration</th><th>Note</th><th class=\\\"num\\\">Size</th><th></th></tr>\" +\n"
     "            rows.join(\"\") : \"<tr><td class=\\\"small\\\">No calibrations in this folder.</td></tr>\");\n"
     "    }\n"
     "    if (setList) {\n"
     "        const rows = setList.map(s => {\n"
     "            const steps = (s.steps || []).join(\" \");\n"
     "            const what = [s.comment, steps && \"steps \" + steps, fileWhen(s.saved_at) && \"saved \" + fileWhen(s.saved_at)]\n"
     "                .filter(Boolean).join(\", \");\n"
     "            return `<tr><td title=\"${esc(s.file)}\">${esc(s.name)}</td><td class=\"small\">${esc(what)}</td>` +\n"
     "                   `<td class=\"num\">${size(s.bytes || 0)}</td>` +\n"
     "                   `<td class=\"act\">${link(\"/impedance/sets/\" + encodeURIComponent(s.name) + \".json\", \"JSON\",\n"
     "                                           \"Download \" + s.file)} ` +\n"
     "                   `<button data-act=\"delete_set\" data-name=\"${esc(s.name)}\">Delete</button></td></tr>`;\n"
     "        });\n"
     "        rebuild($(\"set-files\"), rows.length ? \"<colgroup><col><col class=\\\"f-what\\\"><col class=\\\"f-size\\\"><col \" +\n"
     "            \"class=\\\"f-act\\\"></colgroup><tr><th>Set</th><th>Note</th><th class=\\\"num\\\">Size</th><th></th></tr>\" +\n"
     "            rows.join(\"\") : \"<tr><td class=\\\"small\\\">No fixture calibration sets in this folder.</td></tr>\");\n"
     "    }\n"
     "}\n"
     "\n"
     "// Your files: the files of the data folder's subfolders that are not the program's own (framework_plan.md, Section\n"),
    # the lists fetched with the others
    ("        const [r, rp, rd] = await Promise.all([fetch(\"/api/files\", {cache: \"no-store\"}),\n"
     "                                               fetch(\"/api/presets\", {cache: \"no-store\"}),\n"
     "                                               fetch(\"/api/data/files\", {cache: \"no-store\"})]);\n",
     "        const [r, rp, rd, rc] = await Promise.all([fetch(\"/api/files\", {cache: \"no-store\"}),\n"
     "                                                   fetch(\"/api/presets\", {cache: \"no-store\"}),\n"
     "                                                   fetch(\"/api/data/files\", {cache: \"no-store\"}),\n"
     "                                                   fetch(\"/api/calibrations\", {cache: \"no-store\"})]);\n"
     "        if (rc.ok) {\n"
     "            const c = await rc.json();\n"
     "            calList = c.calibrations || [];\n"
     "            setList = c.fixture_sets || [];\n"
     "            showCalFiles();\n"
     "        }\n"),
    # Delete through the owning page's request
    ("    if (b.dataset.act === \"delete_file\") {\n",
     "    if (b.dataset.act === \"delete_cal\") {\n"
     "        const force = b.dataset.force === \"1\" ?\n"
     "            \" It is the calibration in force: it stays in force, marked not saved, until another is loaded.\" : \"\";\n"
     "        if (!confirm(`Delete the calibration ${b.dataset.name} from the disk? This cannot be undone.${force}`)) return;\n"
     "        folderDismissed = null;\n"
     "        if (send({type: \"calibration\", action: \"file\", op: \"delete\", name: b.dataset.name}, \"folder\"))\n"
     "            setTimeout(refresh, 300);\n"
     "        return;\n"
     "    }\n"
     "    if (b.dataset.act === \"delete_set\") {\n"
     "        if (!confirm(`Delete the fixture calibration set ${b.dataset.name} from the disk? This cannot be undone.`))\n"
     "            return;\n"
     "        folderDismissed = null;\n"
     "        if (send({type: \"impedance\", action: \"set_delete\", name: b.dataset.name}, \"folder\")) setTimeout(refresh, 300);\n"
     "        return;\n"
     "    }\n"
     "    if (b.dataset.act === \"delete_file\") {\n"),
    # the owning pages' replies kept
    ("        if (m.presets) {  // a preset's Delete refused shows on the folder's line\n"
     "            pmsg = m;\n"
     "            showFolderLine();\n"
     "        }\n",
     "        if (m.presets) {  // a preset's Delete refused shows on the folder's line\n"
     "            pmsg = m;\n"
     "            showFolderLine();\n"
     "        }\n"
     "        if (m.calibration || m.impedance) {  // so does a calibration's or a fixture set's\n"
     "            cimsg = m;\n"
     "            showFolderLine();\n"
     "        }\n"),
    ("$(\"pre-files\").addEventListener(\"click\", onFolderClick);\n",
     "$(\"pre-files\").addEventListener(\"click\", onFolderClick);\n"
     "$(\"cal-files\").addEventListener(\"click\", onFolderClick);\n"
     "$(\"set-files\").addEventListener(\"click\", onFolderClick);\n"),
])
