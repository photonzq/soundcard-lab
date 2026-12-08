"""Usability review 3.2: the folded Feedback box's summary says what the engine does, from the snapshot (each fast
demodulator valid or settling; the controller acting, held, at a limit, without a tone, not started, or off), in the
status colours, and warns when the gateway's settings and the engine disagree (after an engine restart). Argument: the
frontend folder."""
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


patch("web/lockin.js", [
    ('''    const on = cfg.fast.map((f, j) => f.on ? j + 1 : null).filter(x => x);
    $("li-fb-sum").textContent = `Feedback: fast demodulators ${on.length ? on.join(", ") : "off"}; controller ` +
        (cfg.ctl.on ? `holds ${cfg.ctl.quantity === "phase" ? "θ" : cfg.ctl.quantity.toUpperCase()} by the tone's ` +
         cfg.ctl.actuator : "off");''',
     '''    feedbackSummary();'''),
    ('''function showFeedbackSnapshot(m) {''',
     '''// The folded box's summary from what the engine reports (the snapshot), so that it never claims a controller acts
// that is held, without a tone, or not running at all (usability review 3.2); a disagreement between the gateway's
// settings and the engine (after an engine restart) is said in the caution colour.
function feedbackSummary() {
    const sum = $("li-fb-sum");
    sum.textContent = "";
    const add = (text, cls) => {
        const sp = document.createElement("span");
        sp.textContent = text;
        if (cls) sp.className = cls;
        sum.append(sp);
    };
    add("Feedback: ");
    if (!snap || !snap.fast || !snap.ctl) {
        add("no engine report yet");
        return;
    }
    const fast = snap.fast.map((f, j) => f.enabled ? `${j + 1} ${f.valid ? "valid" : "settling"}` : null).filter(x => x);
    add(`fast demodulators ${fast.length ? fast.join(", ") : "off"}; controller `);
    const c = snap.ctl;
    if (!c.on) add("off");
    else {
        const what = `holds ${c.quantity === "phase" ? "θ" : c.quantity.toUpperCase()} by the tone's ${c.actuator}: `;
        const [txt, cls] = c.outside ? ["not started (present value outside the limits)", "status-error"] :
            c.no_tone ? ["no tone to act on", "status-error"] : c.held ? ["held", "status-warning"] :
            c.limited ? ["at a limit", "status-warning"] : ["acting", "status-ok"];
        add(what);
        add(txt, cls);
    }
    const gone = (cfg.ctl.on && !c.on) || cfg.fast.some((f, j) => f.on && !snap.fast[j].enabled);
    if (gone) add("; set on in the gateway but not running in the engine (restarted?): Set again", "status-warning");
}

function showFeedbackSnapshot(m) {
    if (cfg && cfg.fast) feedbackSummary();'''),
])
