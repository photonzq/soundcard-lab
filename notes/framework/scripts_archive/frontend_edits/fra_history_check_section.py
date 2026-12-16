"""fra_page_check.js: the checks of Store and Compare replaced by checks of the FRA page's measurement history
(interfaces.md, Section 30.6): the list newest first, a new measurement shown and picked last, a click hiding and
showing, the colour squares, Ref and its mark, Difference and Ratio at the cursor, Save and Save norm. with their files'
names and contents, Delete (and a result sent again staying deleted), the 1k Norm mark, the note line, the state kept in
localStorage, and the old Store's response moved into the history. The old section is found by its first and last line.
Usage: python fra_history_check_section.py <repository root>
"""
import sys
from pathlib import Path

CHECK = Path(sys.argv[1]) / "frontend/checks/fra_page_check.js"
FROM = "        // Store, then the next run 1 dB higher and 5° later: difference, ratio, overlay at the cursor\n"
TO = "        checkText(\"Clear forgets the stored response\", $(\"stored-info\").textContent, \"Nothing stored\");\n"

NEW = r"""        // ---- the measurement history (interfaces.md, Section 30.6) ----
        // run 21 is in the list, shown and picked last; run 22, 1 dB higher and 5 degrees later, comes after it
        const rowsNow = () => $("history-list").children;
        const rowText = id => (rowsNow().find(b => b.dataset && b.dataset.id === String(id)) || {textContent: ""}).textContent;
        const lastRun = () => run("FraHistory.last() ? FraHistory.last().result.run : 0");
        const idOf = runNo => run(`FraHistory.list().find(e => e.result.run === ${runNo} && !e.result.stored_only).id`);
        onlyNewest();
        check("history: run 21 picked last (its run)", lastRun(), 21, 0);
        deliver(res(22, [1, 1, 1, 1, 1], [-15, -25, -35, -45, -55]));
        check("history: a new measurement is picked last (run 22)", lastRun(), 22, 0);
        check("history: and shown with the one before (count shown)", run("FraHistory.shown().length"), 2, 0);
        check("history: the list newest first (1 = run 22's row first)",
              rowsNow()[0].textContent.includes("#22 stepped") ? 1 : 0, 1, 0);
        check("history: a shown row is ticked and its square coloured (1 = yes)",
              rowsNow()[0].textContent.includes("✓") && rowsNow()[0].innerHTML.includes("var(--ch") ? 1 : 0, 1, 0);
        check("history: the row picked last is outlined (1 = yes)", rowsNow()[0].className.includes("picked") ? 1 : 0, 1, 0);
        check("history: the two shown have two colours (1 = differ)",
              run(`FraHistory.colour(${idOf(21)}) !== FraHistory.colour(${idOf(22)})`) ? 1 : 0, 1, 0);
        check("history: Save norm. off without a reference (1 = disabled)", $("hist-save-rel").disabled ? 1 : 0, 1, 0);
        check("history: Relative to Ref off without a reference (1 = disabled)", $("compare").disabled ? 1 : 0, 1, 0);
        // a click on run 21 hides it, another shows it and picks it last; Ref marks it
        const click21 = () => rowsNow().find(b => b.dataset.id === String(idOf(21))).dispatch("click");
        click21();
        check("history: a click hides a shown measurement (count shown)", run("FraHistory.shown().length"), 1, 0);
        check("history: its row loses its tick (1 = no tick)", rowText(idOf(21)).includes("✓") ? 0 : 1, 1, 0);
        click21();
        check("history: another click shows it and picks it last (run 21)", lastRun(), 21, 0);
        $("hist-ref").dispatch("click");
        check("history: Ref marks the measurement picked last (1 = run 21's row says Ref)",
              rowText(idOf(21)).endsWith("Ref") ? 1 : 0, 1, 0);
        check("history: Relative to Ref on with a reference (1 = enabled)", $("compare").disabled ? 0 : 1, 1, 0);
        check("history: Save norm. off while the reference is picked last (1 = disabled)",
              $("hist-save-rel").disabled ? 1 : 0, 1, 0);
        // run 22 picked last again: Difference and Ratio at the cursor, both shown, named by their runs
        const row22 = () => rowsNow().find(b => b.dataset.id === String(idOf(22)));
        row22().dispatch("click");
        row22().dispatch("click");
        check("history: run 22 picked last again", lastRun(), 22, 0);
        const at = (mode, id) => {
            $("compare").value = mode;
            $("compare").dispatch("change");
            run("cursor = 2; redraw()");
            return $(id + "-cursor").textContent;
        };
        const md = at("difference", "magnitude"), pd = at("difference", "phase");
        checkText("Difference: each shown measurement's magnitude re the reference", md, "1000.0 Hz, #21 0.00, #22 1.00 dB re Ref");
        checkText("Difference: the phase re the reference", pd, "1000.0 Hz, #21 0.00, #22 -5.00 ° re Ref");
        const mr = at("ratio", "magnitude");
        checkText("Ratio: 10^(1/20) = 1.12 times the reference", mr, "1000.0 Hz, #21 1.00, #22 1.12 × Ref");
        const mo = at("off", "magnitude");
        checkText("Off: each measurement as measured", mo, "1000.0 Hz, #21 0.00, #22 1.00 dB");
        // Save and Save norm.: the files' names and contents
        let blob = null;
        const made = [];
        const createElement = sandbox.document.createElement;
        sandbox.document.createElement = tag => { const e = createElement(tag); if (tag === "a") made.push(e); return e; };
        sandbox.Blob = class { constructor(parts) { this.text = parts.join(""); } };
        sandbox.URL = {createObjectURL: b => { blob = b; return "blob:fra"; }, revokeObjectURL() {}};
        $("hist-save").dispatch("click");
        checkText("Save: run 22's CSV, its name", made.at(-1)?.download || "", "fra-run-22.csv");
        checkText("Save: its header", blob ? blob.text.split("\r\n")[0] : "", "frequency_hz,gain_db,phase_deg");
        check("Save norm. on: a reference, and another measurement picked last (1 = enabled)",
              $("hist-save-rel").disabled ? 0 : 1, 1, 0);
        $("hist-save-rel").dispatch("click");
        const lines = blob ? blob.text.split("\r\n") : [];
        checkText("Save norm.: its name names both runs", made.at(-1)?.download || "", "fra-run-22-re-run-21.csv");
        checkText("Save norm.: its header", lines[0] || "", "frequency_hz,gain_db_re_ref,gain_ratio_re_ref,phase_deg_re_ref");
        checkText("Save norm.: the 1 kHz line (1 dB, 10^(1/20), -5 degrees)", lines[3] || "", `1000,1,${10 ** (1 / 20)},-5`);
        sandbox.document.createElement = createElement;
        // the note line, and the state kept in localStorage
        checkText("history: the note line counts the list", $("history-note").textContent,
                  "2 measurements, 2 shown · kept for this page only");
        check("history: the list's state kept in localStorage (1 = yes)",
              JSON.parse(store["scm-ui:/fra:history"] || "{}").ref === idOf(21) ? 1 : 0, 1, 0);
        // a measurement normalized at 1 kHz is marked 1k Norm
        deliver({...res(24, [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]), normalized: true});
        check("history: a measurement normalized at 1 kHz is marked 1k Norm (1 = yes)",
              rowsNow()[0].textContent.includes("1k Norm") ? 1 : 0, 1, 0);
        // Delete removes the one picked last for good: sent again, it is not added
        $("hist-del").dispatch("click");
        check("Delete: run 24 gone from the list (1 = gone)", rowsNow().some(b => b.textContent.includes("#24 ")) ? 0 : 1, 1, 0);
        deliver({...res(24, [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]), normalized: true});
        check("Delete: the same result sent again stays deleted (1 = not added)",
              rowsNow().some(b => b.textContent.includes("#24 ")) ? 0 : 1, 1, 0);
        // the reference deleted: Off again, Relative to Ref disabled
        rowsNow().find(b => b.dataset.id === String(idOf(21))).dispatch("click");
        rowsNow().find(b => b.dataset.id === String(idOf(21))).dispatch("click");
        $("hist-del").dispatch("click");
        check("Delete of the reference: no reference left (1 = none)", run("FraHistory.ref() === null") ? 1 : 0, 1, 0);
        check("  Relative to Ref disabled again (1 = disabled)", $("compare").disabled ? 1 : 0, 1, 0);
        $("compare").value = "off";
        $("compare").dispatch("change");
        // the response the old Store kept moves into the history once, as a measurement marked Ref
        run(`memory.set(STORED_KEY, {run: 7, method: "stepped", f: [100, 1000], db: [0, -1], deg: [0, -10]}); migrateStored(FraHistory)`);
        check("the old Store's response in the history, marked Ref (1 = yes)",
              rowsNow()[0].textContent.includes("#7 stored") && rowsNow()[0].textContent.endsWith("Ref") ? 1 : 0, 1, 0);
        check("  and taken from where Store kept it (1 = gone)", store["scm-ui:/fra:stored"] === undefined ? 1 : 0, 1, 0);
        checkText("  its result line", $("result-info").textContent,
                  "Run 7 · kept by Store before the history: gain and phase of H1 only");
        run("FraHistory.remove(FraHistory.ref().id)");
        onlyNewest();
"""


def main():
    raw = CHECK.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    assert t.count(FROM) == 1 and t.count(TO) == 1, "anchors"
    i = t.index(FROM)
    j = t.index(TO, i) + len(TO)
    t = t[:i] + NEW + t[j:]
    CHECK.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("done: the history's checks in place of Store and Compare's")


if __name__ == "__main__":
    main()
