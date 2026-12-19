"""One-off edit for plan Section 97: frontend/web/files.css gives the Calibrations and Impedance fixture sets tables the
layout of the other four (fixed, the same columns, the name cut with an ellipsis, the actions at the right), and
frontend/checks/files_page_check.js checks that layout and the two tables: both lists fetched, the rows, the links to
each page's own route, Delete asking first and sending each page's own request, the calibration in force named in the
question, the refusals of this page on the folder's line and another page's not, and the empty tables.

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


IDS = ["rec-files", "snap-files", "pre-files", "data-files"]
NEW = ["rec-files", "snap-files", "pre-files", "cal-files", "set-files", "data-files"]


def sel(ids, suffix=""):
    return ", ".join(f"#{i}{suffix}" for i in ids)


css_pairs = []
for suffix, rule in (("", "{ table-layout: fixed; }"), (" col.f-what", "{ width: 50%; }"),
                     (" col.f-size", "{ width: 6.5em; }"), (" col.f-act", "{ width: 9em; }"),
                     (" td:first-child", "{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }"),
                     (" td.num", "{ white-space: nowrap; overflow: hidden; }"),
                     (" td.act", "{ text-align: right; white-space: nowrap; }")):
    css_pairs.append((f"{sel(IDS, suffix)} {rule}\n", f"{sel(NEW, suffix)} {rule}\n"))
edit("frontend/web/files.css", css_pairs)

CHECK_OLD = r'''      /#rec-files, #snap-files, #pre-files, #data-files \{ table-layout: fixed; \}/.test(css) &&
      /#rec-files col\.f-size, #snap-files col\.f-size, #pre-files col\.f-size, #data-files col\.f-size \{ width: 6\.5em; \}/.test(css) &&
      /#rec-files td\.act, #snap-files td\.act, #pre-files td\.act, #data-files td\.act \{ text-align: right; white-space: nowrap; \}/.test(css) &&
      /#rec-files td:first-child, #snap-files td:first-child, #pre-files td:first-child, #data-files td:first-child \{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; \}/
          .test(css) ? 1 : 0, 1, 0);'''
CHECK_NEW = r'''      // the six tables of the data folder, the Calibrations and Impedance fixture sets among them (plan Section 97)
      cssRule("", "{ table-layout: fixed; }") && cssRule(" col.f-size", "{ width: 6.5em; }") &&
      cssRule(" td.act", "{ text-align: right; white-space: nowrap; }") &&
      cssRule(" td:first-child", "{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }") ? 1 : 0, 1, 0);'''
CSS_HELPER_ANCHOR = '''const css = fs.readFileSync(path.join(WEB, "files.css"), "utf8");
'''
CSS_HELPER = '''const css = fs.readFileSync(path.join(WEB, "files.css"), "utf8");
// a rule of files.css for the six tables of the data folder, the selector list in the page's order
const TABLES = ["rec-files", "snap-files", "pre-files", "cal-files", "set-files", "data-files"];
const cssRule = (suffix, body) => css.includes(TABLES.map(t => "#" + t + suffix).join(", ") + " " + body);
'''

CAL_CHECKS = r'''
    await calFilesChecks();
    await dataFilesChecks();
}

// ---- the calibration files and the fixture calibration sets (framework_plan.md, Section 97) ------------------------------
async function calFilesChecks() {
    console.log("the calibrations and the impedance fixture sets");
    const CALS = {calibrations: [
        {file: "bench A.json", name: "bench A", note: "E2x2 <line>", created: "2026-12-10 09:00:00", instruments: "DMM",
         bytes: 12000, mtime: 1766000000, in_force: true},
        {file: "old.json", name: "old", note: "", created: "", instruments: "", bytes: 800, mtime: 0, in_force: false}],
        fixture_sets: [{file: "fix 1.json", name: "fix 1", comment: "10 ohm", saved_at: 1766000000,
                        steps: ["thru", "open", "short"], bytes: 40000, mtime: 1766000000}]};
    const asked = [];
    sandbox.fetch = async url => { asked.push(url); return {ok: true, json: async () => (url === "/api/calibrations" ? CALS : url === "/api/presets" ? {items: []} : LISTING)}; };
    await run("refresh()");
    check("the calibrations are fetched with the other lists (1 = yes)", asked.includes("/api/calibrations") ? 1 : 0, 1, 0);
    const cal = $("cal-files").innerHTML, calRows = cal.split("<tr>").slice(2);
    const local = new Date(1766000000 * 1000).toLocaleString();
    check(`one row per calibration file (${calRows.length} rows), the name with the file in its title (1 = yes)`,
          calRows.length === 2 && calRows[0].startsWith('<td title="bench A.json">bench A</td>') ? 1 : 0, 1, 0);
    check("  in force, the note escaped and the time saved; the size in a number cell (1 = yes)",
          calRows[0].includes(`<td class="small">in force, E2x2 &lt;line&gt;, saved ${local}</td>`) &&
          calRows[0].includes('<td class="num">0.0 MB</td>') ? 1 : 0, 1, 0);
    check("  a file without a note or time: an empty note cell (1 = yes)",
          calRows[1].includes('<td class="small"></td>') ? 1 : 0, 1, 0);
    check("  JSON links to the Calibration page's own route, the space escaped, and Delete names it (1 = yes)",
          calRows[0].includes('<a href="/calibration/file/bench%20A.json" download title="Download bench A.json">JSON</a>') &&
          calRows[0].includes('<button data-act="delete_cal" data-name="bench A" data-force="1">Delete</button>') &&
          calRows[1].includes('<button data-act="delete_cal" data-name="old">Delete</button>') ? 1 : 0, 1, 0);
    check("  the same columns as the other tables (1 = yes)",
          cal.startsWith('<colgroup><col><col class="f-what"><col class="f-size"><col class="f-act"></colgroup>' +
                         "<tr><th>Calibration</th><th>Note</th>") ? 1 : 0, 1, 0);
    const set = $("set-files").innerHTML, setRows = set.split("<tr>").slice(2);
    check(`one row per fixture set (${setRows.length} rows): its comment, steps and time saved (1 = yes)`,
          setRows.length === 1 && setRows[0].startsWith('<td title="fix 1.json">fix 1</td>') &&
          setRows[0].includes(`<td class="small">10 ohm, steps thru open short, saved ${local}</td>`) ? 1 : 0, 1, 0);
    check("  JSON links to the Impedance page's own route, and Delete names it (1 = yes)",
          setRows[0].includes('<a href="/impedance/sets/fix%201.json" download title="Download fix 1.json">JSON</a>') &&
          setRows[0].includes('<button data-act="delete_set" data-name="fix 1">Delete</button>') ? 1 : 0, 1, 0);
    let nS = sent.length, nQ = confirms.length;
    run("onFolderClick")({target: {dataset: {act: "delete_cal", name: "bench A", force: "1"}}});
    check("Delete of the calibration in force asks first, saying it stays in force, then sends the Calibration page's " +
          "own request (1 = yes)",
          confirms.length === nQ + 1 && /^Delete the calibration bench A from the disk\? This cannot be undone\. It is the calibration in force: it stays in force, marked not saved, until another is loaded\.$/.test(confirms[nQ]) &&
          sent.length === nS + 1 && sent[nS].type === "calibration" && sent[nS].action === "file" &&
          sent[nS].op === "delete" && sent[nS].name === "bench A" ? 1 : 0, 1, 0);
    nS = sent.length; nQ = confirms.length;
    run("onFolderClick")({target: {dataset: {act: "delete_cal", name: "old"}}});
    check("  another calibration's question does not say so (1 = yes)",
          /^Delete the calibration old from the disk\? This cannot be undone\.$/.test(confirms[nQ]) &&
          sent.length === nS + 1 ? 1 : 0, 1, 0);
    nS = sent.length; nQ = confirms.length;
    run("onFolderClick")({target: {dataset: {act: "delete_set", name: "fix 1"}}});
    check("Delete of a fixture set asks first, then sends the Impedance page's own request (1 = yes)",
          confirms.length === nQ + 1 && /^Delete the fixture calibration set fix 1 from the disk\?/.test(confirms[nQ]) &&
          sent.length === nS + 1 && sent[nS].type === "impedance" && sent[nS].action === "set_delete" &&
          sent[nS].name === "fix 1" ? 1 : 0, 1, 0);
    const keepReplies = sandbox.ScmReplies;
    sandbox.ScmReplies = {mine: (m, key) => m.replies && m.replies[key] === 4, hello() {}};
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES, replies: {"calibration.messages.file.text": 4},
        calibration: {messages: {file: {text: "refused: could not delete bench A", level: "error", channel: null}}}})});
    check(`a calibration's Delete refused shows on the folder's line ("${$("files-msg").textContent}") (1 = yes)`,
          $("files-msg").textContent === "Calibration not deleted: could not delete bench A" &&
          /status-error/.test($("files-msg").className) ? 1 : 0, 1, 0);
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES, replies: {"calibration.messages.file.text": 9},
        calibration: {messages: {file: {text: "refused: could not delete bench A", level: "error", channel: null}}}})});
    check("  another page's refusal does not (1 = empty)", $("files-msg").textContent === "" ? 1 : 0, 1, 0);
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES, replies: {"calibration.messages.file.text": 4},
        calibration: {messages: {file: {text: "deleted bench A", level: "ok", channel: null}}}})});
    check("  a Delete done is not shown (1 = empty)", $("files-msg").textContent === "" ? 1 : 0, 1, 0);
    const NOT = "The set was not deleted: there is no saved set fix 1";
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES, replies: {"impedance.messages.sets": 4},
        impedance: {messages: {sets: NOT}, levels: {sets: "error"}}})});
    check("a fixture set's Delete refused shows on the folder's line (1 = yes)",
          $("files-msg").textContent === NOT && /status-error/.test($("files-msg").className) ? 1 : 0, 1, 0);
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES, replies: {"impedance.messages.sets": 4},
        impedance: {messages: {sets: "The set was not loaded: the file is not JSON"}, levels: {sets: "error"}}})});
    check("  another refusal of the sets' panel does not (1 = empty)", $("files-msg").textContent === "" ? 1 : 0, 1, 0);
    sandbox.ScmReplies = keepReplies;
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES})});
    sandbox.fetch = async url => ({ok: true, json: async () => (url === "/api/calibrations" ? {calibrations: [], fixture_sets: []} : url === "/api/presets" ? {items: []} : LISTING)});
    await run("refresh()");
    check("no calibration and no set: each table says so (1 = yes)",
          $("cal-files").innerHTML === '<tr><td class="small">No calibrations in this folder.</td></tr>' &&
          $("set-files").innerHTML === '<tr><td class="small">No fixture calibration sets in this folder.</td></tr>'
          ? 1 : 0, 1, 0);
}
'''

edit("frontend/checks/files_page_check.js", [
    (CSS_HELPER_ANCHOR, CSS_HELPER),
    (CHECK_OLD, CHECK_NEW),
    ('''
    await dataFilesChecks();
}
''', CAL_CHECKS),
])
