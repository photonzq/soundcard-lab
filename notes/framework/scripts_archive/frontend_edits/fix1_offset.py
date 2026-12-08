"""Usability review 1.1: the main page sends the offset only when the user edits it, and shows the gateway's offset
(shared with the lock-in) with its source. Argument: the frontend folder."""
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


patch("web/app.js", [
    ('''gen_phase_deg: num("tgphase", 0), delta: num("tdelta", 0),''',
     '''gen_phase_deg: num("tgphase", 0),'''),
    ('''        $("tdelta").value = m.scope.delta;
        triggerFields();''',
     '''        triggerFields();'''),
    ('''    if (!synced) {
        $("span").value = String(m.scope.span);''',
     '''    showOffset(m);
    if (!synced) {
        $("span").value = String(m.scope.span);'''),
    ('''function sendScope(action) {''',
     '''// The output-to-input offset is the gateway's one offset, shared with the lock-in (interfaces.md, Section 8): the
// field shows it whenever it is not being edited, and an edit is sent on its own, so that the scope's other messages
// never put an old value back over one measured on the Lock-in page.
function showOffset(m) {
    const d = m.delta, f = $("tdelta");
    if (document.activeElement !== f) f.value = d ? d.frames : m.scope.delta;
    if (!d) return;
    const how = d.source === "measured" ? "measured" : d.source === "hand" ? "set by hand" : "not set";
    f.title = `The offset shared with the Lock-in page: ${how}` + (d.stale ? ", for streams since reopened (stale)" : "");
}

function sendScope(action) {'''),
    ('''"tpcond", "tpmin", "tpmax", "tgtone", "tgphase", "tdelta"].forEach(id => $(id).addEventListener("change", () => {''',
     '''"tpcond", "tpmin", "tpmax", "tgtone", "tgphase"].forEach(id => $(id).addEventListener("change", () => {'''),
    ('''$("ttype").addEventListener("change", triggerFields);''',
     '''$("ttype").addEventListener("change", triggerFields);
$("tdelta").addEventListener("change", () => send({type: "scope", delta: num("tdelta", 0)}));  // the edit alone'''),
])

patch("web/index.html", [
    ('''                <label for="tdelta" data-trig="generator">Output-to-input offset (frames)</label>''',
     '''                <label for="tdelta" data-trig="generator" title="The offset shared with the Lock-in page, where it can be measured">Output-to-input offset (frames)</label>'''),
])

patch("checks/page_logic_check.js", [
    ('''elements.tdelta.value = "123";
fire("tdelta");
scm = sent.filter(m => m.type === "scope").pop();
check("generator trigger: offset sent (frames)", scm.delta, 123, 0);''',
     '''elements.tdelta.value = "123";
fire("tdelta");
scm = sent.filter(m => m.type === "scope").pop();
check("generator trigger: offset sent (frames)", scm.delta, 123, 0);
check("the offset edit goes alone (no other scope settings in it)", Object.keys(scm).length, 2, 0);
fire("tlevel");
check("other scope messages carry no offset (1 = none)", "delta" in sent.filter(m => m.type === "scope").pop() ? 0 : 1, 1, 0);'''),
])
