# Adds the Presets table's checks to frontend/checks/files_page_check.js (framework_plan.md, Section 86.13): the
# table's style rules now named with #pre-files, and a block after the listing checks with the rows, the JSON link, the
# Delete message, a refused Delete on the folder's line and the empty table. Run from frontend/checks.
p = "files_page_check.js"
t = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in t else "\n"
old_css = '''      /#rec-files, #snap-files \\{ table-layout: fixed; \\}/.test(css) &&
      /#rec-files col\\.f-size, #snap-files col\\.f-size \\{ width: 6\\.5em; \\}/.test(css) &&
      /#rec-files td\\.act, #snap-files td\\.act \\{ text-align: right; white-space: nowrap; \\}/.test(css) &&
      /#rec-files td:first-child, #snap-files td:first-child \\{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; \\}/
          .test(css) ? 1 : 0, 1, 0);'''.replace("\n", nl)
new_css = '''      /#rec-files, #snap-files, #pre-files \\{ table-layout: fixed; \\}/.test(css) &&
      /#rec-files col\\.f-size, #snap-files col\\.f-size, #pre-files col\\.f-size \\{ width: 6\\.5em; \\}/.test(css) &&
      /#rec-files td\\.act, #snap-files td\\.act, #pre-files td\\.act \\{ text-align: right; white-space: nowrap; \\}/.test(css) &&
      /#rec-files td:first-child, #snap-files td:first-child, #pre-files td:first-child \\{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; \\}/
          .test(css) ? 1 : 0, 1, 0);'''.replace("\n", nl)
assert t.count(old_css) == 1, "css"
t = t.replace(old_css, new_css)
old_tail = '''    sandbox.fetch = async () => ({ok: true, json: async () => LISTING});
    await run("refresh()");
    check("the listing read again: the line empty (1 = yes)", $("files-msg").textContent === "" ? 1 : 0, 1, 0);
}'''.replace("\n", nl)
new_tail = '''    sandbox.fetch = async () => ({ok: true, json: async () => LISTING});
    await run("refresh()");
    check("the listing read again: the line empty (1 = yes)", $("files-msg").textContent === "" ? 1 : 0, 1, 0);

    // ---- the presets of the data folder (framework_plan.md, Section 86.13) -------------------------------------------
    console.log("the presets");
    const PRESETS = {items: [
        {file: "presets/bench A.json", name: "bench A", note: "E2x2 <loop>", saved_utc: "2026-12-15T10:00:00Z",
         source: "preset", bytes: 2500000},
        {file: "snapshots/snap-1/preset.json", name: "snapshot snap-1", note: "", saved_utc: "2026-12-14T09:00:00Z",
         source: "snapshot", bytes: 3000}]};
    const asked = [];
    sandbox.fetch = async url => { asked.push(url); return {ok: true, json: async () => (url === "/api/presets" ? PRESETS : LISTING)}; };
    await run("refresh()");
    const pre = $("pre-files").innerHTML;
    const preRows = pre.split("<tr>").slice(2);
    check("the listing and the presets are both fetched (1 = yes)",
          asked.includes("/api/files") && asked.includes("/api/presets") ? 1 : 0, 1, 0);
    check(`one row per preset of the presets folder, the snapshot's left to its row (${preRows.length} rows) (1 = yes)`,
          preRows.length === 1 && preRows[0].startsWith("<td>bench A</td>") && !pre.includes("snap-1") ? 1 : 0, 1, 0);
    check("  its note escaped and its time, its size in a number cell (1 = yes)",
          preRows[0].includes('<td class="small">E2x2 &lt;loop&gt;, saved 2026-12-15 10:00 UTC</td>') &&
          preRows[0].includes('<td class="num">2.5 MB</td>') ? 1 : 0, 1, 0);
    check("  JSON links to the file, the space escaped, and Delete names it (1 = yes)",
          preRows[0].includes('<a href="/api/preset/file/presets/bench%20A.json" download title="Download presets/bench A.json">JSON</a>') &&
          preRows[0].includes('<button data-act="delete_preset" data-name="presets/bench A.json">Delete</button>') ? 1 : 0, 1, 0);
    check("  the same columns as the other tables (1 = yes)",
          pre.startsWith('<colgroup><col><col class="f-what"><col class="f-size"><col class="f-act"></colgroup>') ? 1 : 0, 1, 0);
    const nS = sent.length, nQ = confirms.length;
    run("onFolderClick")({target: {dataset: {act: "delete_preset", name: "presets/bench A.json"}}});
    check("Delete asks first, then sends a preset message (1 = yes)",
          confirms.length === nQ + 1 && /Delete the preset presets\\/bench A\\.json/.test(confirms[nQ]) &&
          sent.length === nS + 1 && sent[nS].type === "preset" && sent[nS].action === "delete" &&
          sent[nS].file === "presets/bench A.json" ? 1 : 0, 1, 0);
    sandbox.ScmReplies = {mine: (m, key) => key === "presets.message" && m.replies && m.replies[key] === 4, hello() {}};
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES, replies: {"presets.message": 4},
        presets: {message: "Not deleted: no preset presets/x.json in the data folder's presets.", level: "error"}})});
    check("a Delete refused shows on the folder's line in the error colour (1 = yes)",
          /^Not deleted/.test($("files-msg").textContent) && /status-error/.test($("files-msg").className) ? 1 : 0, 1, 0);
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES, replies: {"presets.message": 9},
        presets: {message: "Not deleted: no preset presets/x.json in the data folder's presets.", level: "error"}})});
    check("  another page's refusal does not (1 = empty)", $("files-msg").textContent === "" ? 1 : 0, 1, 0);
    sandbox.fetch = async url => ({ok: true, json: async () => (url === "/api/presets" ? {items: []} : LISTING)});
    await run("refresh()");
    check("no preset: the table says so (1 = yes)",
          $("pre-files").innerHTML === '<tr><td class="small">No presets in this folder.</td></tr>' ? 1 : 0, 1, 0);
}'''.replace("\n", nl)
assert t.count(old_tail) == 1, "tail"
t = t.replace(old_tail, new_tail)
old_head = "// since when the tables are old while the listing cannot be read. No browser and no gateway are used."
new_head = ("// since when the tables are old while the listing cannot be read; and the Presets table (framework_plan.md," + nl +
            "// Section 86.13): its rows, links and Delete, and a refused Delete on the folder's line. No browser and no gateway" + nl +
            "// are used.")
assert t.count(old_head) == 1, "head"
t = t.replace(old_head, new_head)
open(p, "w", encoding="utf-8", newline="").write(t)
print("ok")
