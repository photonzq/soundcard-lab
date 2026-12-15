r"""Main page (frontend/web/app.js): its part of the X-Y window's colour grading, computed in the engine
(framework_plan.md, Section 76.7; interfaces.md, Section 33.5).

The window's grading settings come with each of its hellos ({grade}, null when off); a change is passed on to the
gateway as the message xy_persist, off when the window goes, and the view xy_persist is asked for while they are on.
Pictures of kind 9 are parsed as those of kind 7, inflated by the same code (inflatePicture, which inflatePersist now
uses) and posted to the window with their bytes. While the window is open the page asks for the scope's view even
with its tab hidden, so that the window keeps getting traces when the main page is minimised. Each anchor must occur
exactly once. Run from the repository root.

    python edit_main_page_xy_grade.py"""
from pathlib import Path

p = Path("frontend/web/app.js")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def sub(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {old[:90]!r}")
    s = s.replace(old, new)


sub("""const KIND_SCOPE = 1, KIND_SPECTRUM = 2, KIND_SPECTROGRAM = 3, KIND_PERSIST = 7, FLAG_CROSS = 2;""",
    """const KIND_SCOPE = 1, KIND_SPECTRUM = 2, KIND_SPECTROGRAM = 3, KIND_PERSIST = 7, FLAG_CROSS = 2;
const KIND_XY_PERSIST = 9;  // the X-Y window's picture, the layout of kind 7 (interfaces.md, Section 33.5)""")
sub("""    if (f.kind === KIND_PERSIST) {  // then width, height, generation, flags, traces counted, the page's number""",
    """    // then width, height, generation, flags, traces (or frames) counted, the page's number
    if (f.kind === KIND_PERSIST || f.kind === KIND_XY_PERSIST) {""")
sub("""let persistTicket = 0;  // the number of the newest picture that arrived
function inflatePersist(f, ticket) {
    const stream = new Blob([f.deflated]).stream().pipeThrough(new DecompressionStream("deflate"));
    return new Response(stream).arrayBuffer().then(buf => {
        if (ticket !== persistTicket) return;
        delete f.deflated;
        persistBody(f, new Uint8Array(buf));
        takePersist(f);
    }, err => console.warn("persistence picture: inflating failed", err));
}""",
    """let persistTicket = 0;  // the number of the newest picture that arrived
// A picture of either kind: current() says whether it is still the newest when it is inflated, take(f) takes it then.
function inflatePicture(f, current, take) {
    const stream = new Blob([f.deflated]).stream().pipeThrough(new DecompressionStream("deflate"));
    return new Response(stream).arrayBuffer().then(buf => {
        if (!current()) return;
        delete f.deflated;
        persistBody(f, new Uint8Array(buf));
        take(f);
    }, err => console.warn("persistence picture: inflating failed", err));
}
function inflatePersist(f, ticket) {
    return inflatePicture(f, () => ticket === persistTicket, takePersist);
}""")
sub("""function sendViews() {
    const shown = !document.hidden;
    send({type: "views", scope: shown && $("show-scope").checked, spectrum: shown && $("show-spectrum").checked,
          spectrogram: $("show-spectrogram").checked, persist: shown && $("show-scope").checked, readout: true});
}""",
    """// While the X-Y window is open the scope's traces are asked for with the tab hidden too, since the window draws
// them, and its picture (xy_persist) while its grading is on (Section 33).
function sendViews() {
    const shown = !document.hidden;
    send({type: "views", scope: (shown && $("show-scope").checked) || xyOpen(), spectrum: shown && $("show-spectrum").checked,
          spectrogram: $("show-spectrogram").checked, persist: shown && $("show-scope").checked, readout: true,
          xy_persist: xyGrade !== null});
}""")
sub("""function xyCheck() {  // the window opened or went: the points asked for change with it
    const open = xyOpen();
    if (open === xyWasOpen) return;
    xyWasOpen = open;
    if (synced) sendScope();
}""",
    """function xyCheck() {  // the window opened or went: the points asked for and the views change with it
    const open = xyOpen();
    if (open === xyWasOpen) return;
    xyWasOpen = open;
    if (!open) xyGradeTake(null);  // its grading goes with it
    if (synced) { sendScope(); sendViews(); }
}
// The window's colour grading, computed in the engine (interfaces.md, Section 33.5): its settings come with each hello
// ({grade}, null while off); a change goes to the gateway as the message xy_persist, off when the window goes or
// stops it, and while they are on the page asks for the view xy_persist and posts each picture on to the window.
let xyGrade = null;        // the settings the gateway was sent last, as JSON text; null: none on
let xyPictureTicket = 0;   // the number of the newest X-Y picture that arrived
function xyGradeTake(grade) {
    const g = grade && typeof grade === "object" && grade.on ? grade : null;
    const text = g ? JSON.stringify(g) : null;
    if (text === xyGrade) return;
    const wasOn = xyGrade !== null;
    xyGrade = text;
    if (g) send(Object.assign({}, g, {type: "xy_persist", on: true}));
    else if (wasOn) send({type: "xy_persist", on: false});
    if ((g !== null) !== wasOn && synced) sendViews();
}
function postXYPicture(f) {
    if (!xyOpen() || xyGrade === null) return;
    let bytes;
    try {
        bytes = f.bytes.slice();  // decoded here (zero-run coding), a copy the message hands over
    } catch (err) {
        console.warn("X-Y picture: damaged coding", err);
        return;
    }
    try {
        xyWin.postMessage({type: "scm-xy-picture", w: f.w, h: f.h, bytes, fade: f.fade, rate: f.rate,
                           rowFirst: f.rowFirst, rowEnd: f.rowEnd, generation: f.generation, records: f.records,
                           seq: f.seq, x0: f.x0, dx: f.dx}, location.origin, [bytes.buffer]);
    } catch (_) {
        xyHelloAt = -Infinity;  // the window is gone
    }
}""")
sub("""        if (ev.data.type === "scm-xy-hello") {
            const first = !xyOpen();
            xyWin = ev.source;
            xyHelloAt = performance.now();
            xyCheck();
            if (first) forwardXY(scopeFrame);  // the newest trace at once, not only with the next one
        } else if (ev.data.type === "scm-xy-bye" && ev.source === xyWin) {
            xyHelloAt = -Infinity;
            xyCheck();
        }""",
    """        if (ev.data.type === "scm-xy-hello") {
            const first = !xyOpen();
            xyWin = ev.source;
            xyHelloAt = performance.now();
            xyCheck();
            xyGradeTake(ev.data.grade);
            if (first) forwardXY(scopeFrame);  // the newest trace at once, not only with the next one
        } else if (ev.data.type === "scm-xy-bye" && ev.source === xyWin) {
            xyHelloAt = -Infinity;
            xyCheck();
        }""")
sub("""            else if (f.kind === KIND_PERSIST) {
                const ticket = ++persistTicket;
                if (f.deflated) inflatePersist(f, ticket);
                else takePersist(f);
            }""",
    """            else if (f.kind === KIND_PERSIST) {
                const ticket = ++persistTicket;
                if (f.deflated) inflatePersist(f, ticket);
                else takePersist(f);
            }
            else if (f.kind === KIND_XY_PERSIST) {  // the X-Y window's picture, posted on (Section 33.5)
                const ticket = ++xyPictureTicket;
                if (f.deflated) inflatePicture(f, () => ticket === xyPictureTicket, postXYPicture);
                else postXYPicture(f);
            }""")
sub("""    ws.onopen = () => { synced = false; notSentShown = false; };""",
    """    ws.onopen = () => { synced = false; notSentShown = false; xyGrade = null; };  // the grading is sent again at a hello""")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(f"patched {p}")
