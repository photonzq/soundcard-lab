"""The FRA page with partial results (interfaces.md, Section 13.2): the result bar says that the curve is the result so
far while the run measures, and that it is incomplete once the run ended early; a stepped single-channel curve not yet
normalized says when it will be (or that it was not, its 1 kHz point not measured); after a cancelled or failed run
the status line says what was kept (the points measured, or the average of the periods measured); the result bar
follows the run's phase; and Save CSV names a partial result's file "-partial".

Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def patch(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        if s.count(old) != 1:
            sys.exit(f"{rel}: not found once: {old[:90]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", rel)


patch("frontend/web/fra.js", [
    ("""function showStatus(next) {
    if (next.run < status.run) return;
    status = next;""",
     """function showStatus(next) {
    if (next.run < status.run) return;
    const phaseChanged = next.run !== status.run || next.phase !== status.phase;
    status = next;"""),
    ("""    else message.textContent = [said, missing ? missing + " points had insufficient signal." : ""].filter(Boolean).join(" ");""",
     """    else {
        // a run cut short keeps what it measured (the user's choice; interfaces.md, Section 13.2)
        const kept = result?.partial && result.run === next.run && (next.phase === "cancelled" || next.phase === "failed")
            ? (result.method === "impulse" ? "The average of the " + result.periods + " periods measured is kept." :
               "The " + result.rows[0].length + " points measured are kept.") : "";
        message.textContent = [said, kept, missing ? missing + " points had insufficient signal." : ""]
            .filter(Boolean).join(" ");
    }"""),
    ("""    message.title = message.textContent;
    showState();
}

function showResult(data) {""",
     """    message.title = message.textContent;
    showState();
    // the result bar says "measuring" or "incomplete" for a partial result of this run
    if (phaseChanged && result?.partial && result.run === next.run) displayResult();
}

function showResult(data) {"""),
    ("""    if (data) {
        const input = data.reference >= 0 ? "Input " + (data.response + 1) + " / Input " + (data.reference + 1) :
            "Input " + (data.response + 1) + (data.normalized ? " · normalized at 1 kHz" : " / stimulus");""",
     """    if (data) {
        // a result so far (interfaces.md, Section 13.2): while its run measures, or after it ended early
        const ended = data.partial && !(status.run === data.run && measuring());
        const partialNote = !data.partial ? "" :
            ended ? " · incomplete: what was measured before the run ended" : " · measuring: the result so far";
        // a stepped single-channel curve is normalized only once its 1 kHz point is measured (the user's choice)
        const pendingNorm = !swept && data.partial && !data.normalized && data.reference < 0 && el("normalize").checked;
        const input = data.reference >= 0 ? "Input " + (data.response + 1) + " / Input " + (data.reference + 1) :
            "Input " + (data.response + 1) + (data.normalized ? " · normalized at 1 kHz" : " / stimulus" +
                (!pendingNorm ? "" : ended ? ", not normalized: its 1 kHz point was not measured" :
                    ", normalized at 1 kHz once that point is measured"));"""),
    ("""            " at " + level + " · ") + duration + averaged + gainNote(gainScale(data));""",
     """            " at " + level + " · ") + duration + averaged + partialNote + gainNote(gainScale(data));"""),
    ("""    downloadFile(url, "fra-run-" + result.run + (swept ? "-gated.csv" : ".csv"));""",
     """    downloadFile(url, "fra-run-" + result.run + (result.partial ? "-partial" : "") + (swept ? "-gated.csv" : ".csv"));"""),
])

# one point or one period in the singular
patch("frontend/web/fra.js", [
    ("""            ? (result.method === "impulse" ? "The average of the " + result.periods + " periods measured is kept." :
               "The " + result.rows[0].length + " points measured are kept.") : "";""",
     """            ? (result.method === "impulse" ? (result.periods === 1 ? "The period measured is kept." :
                   "The average of the " + result.periods + " periods measured is kept.") :
               result.rows[0].length === 1 ? "The point measured is kept." :
               "The " + result.rows[0].length + " points measured are kept.") : "";"""),
])
