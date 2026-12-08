"""Usability review 2.6: under the generator's diagram, only the replies that say something are shown, refusals in the
error colour and warnings (held at the level limit, bursts kept or dropped, a source that ended) in the caution colour;
plain confirmations are left out. Argument: the frontend folder."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("web/generator.js", [
    ('''    const msgs = m.sources.map((s, k) => s.message ? `Source ${k + 1}: ${s.message}.` : "").filter(x => x);
    if (m.tone.message) msgs.unshift(`Tone: ${m.tone.message}.`);
    $("diag-state").textContent = (note ? note + " " : "") +
        (playing.length ? `Playing: ${playing.join(", ")}.` : "Nothing plays.") + (msgs.length ? " " + msgs.join(" ") : "");''',
     '''    // the engine's replies that say something: a refusal in the error colour, a warning in the caution colour; plain
    // confirmations ("tone set", "source off", ...) are left out (usability review 2.6)
    const replies = [["Tone", m.tone.message], ...m.sources.map((s, k) => [`Source ${k + 1}`, s.message])]
        .map(([who, text]) => [who, text, replyKind(text)]).filter(([, , kind]) => kind);
    const line = $("diag-state");
    line.textContent = (note ? note + " " : "") + (playing.length ? `Playing: ${playing.join(", ")}.` : "Nothing plays.");
    for (const [who, text, kind] of replies) {
        const sp = document.createElement("span");
        sp.className = kind === "error" ? "status-error" : "status-warning";
        sp.textContent = ` ${who}: ${text}.`;
        line.appendChild(sp);
    }'''),
    ('''function cell(v, digits) {''',
     '''// What an engine or gateway reply about a block is: "error" (refused), "warning" (taken with a reservation, or a
// source that ended), or null (a plain confirmation, not shown).
function replyKind(text) {
    const t = text || "";
    if (!t) return null;
    if (/refused|out of range|no engine|not a number|using the output|failed|no output|full|no such/i.test(t)) return "error";
    if (/level limit|bursts kept|continuously|ended|not play/i.test(t)) return "warning";
    return null;
}

function cell(v, digits) {'''),
])
