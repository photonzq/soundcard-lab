"""The zoom window's two fixes as the user chose them (plan Sections 99.19 and 99.20):

- the Centre follows the chosen demodulator: when the Demodulator changes (list, address or state) and once at the
  window's first state, a demodulator that is on gives the Centre (Hz) box its centre (an oscillator's frequency times
  the harmonic); one on a generator tone or a PLL is named in the emptied, disabled box ("PLL 2") and Start keeps that
  reference (frontend/web/zoomspectrum.js, the bubble in zoomspectrum.html);
- case F1, the zoom gives back what it switched on: the window's lock-in messages carry by "zoom"; a set so marked that
  switches an off demodulator on makes it the zoom's, any other message for it makes it the user's, and the zoom's
  Set (moving away), Off and a Single's end switch the zoom's demodulators off again, their settings kept
  (gateway/src/lockin.cpp, lockin.h, zoom.cpp);
- their checks: frontend/checks/zoomspectrum_page_check.js and gateway/checks/zoom_check.cpp.

Each edit replaces a text found exactly once in HEAD's version of its file (git show HEAD:<path>), so that the result
is HEAD's text plus these hunks alone; written to the working file with the line endings it has there. It writes only
over a working file that holds HEAD's text or this text already, never over another session's uncommitted edits. Every
new line is at most 120 characters, the pages' markup (one line per bubble) apart.

Usage, from anywhere:
    python edit_centre_and_release.py <repository root> [--check]
--check writes nothing and says, for each file, whether the working file already holds HEAD's text with the edits.
commit_centre_and_release.py imports expected() to rebuild the same texts.
"""
import subprocess
import sys
from pathlib import Path

JS = "frontend/web/zoomspectrum.js"
HTML = "frontend/web/zoomspectrum.html"
LOCKIN = "gateway/src/lockin.cpp"
LOCKIN_H = "gateway/src/lockin.h"
ZOOM = "gateway/src/zoom.cpp"
PAGE_CHECK = "frontend/checks/zoomspectrum_page_check.js"
GW_CHECK = "gateway/checks/zoom_check.cpp"

EDITS = {
    JS: [
        (r"""    say("zs-demod-info", `${d.on ? "On" : "Off"}: ${input}, harmonic ${d.harmonic || 1}, ${ref}`);
}
""",
         r"""    say("zs-demod-info", `${d.on ? "On" : "Off"}: ${input}, harmonic ${d.harmonic || 1}, ${ref}`);
}

// The Centre from the chosen demodulator (framework_plan.md, Sections 99.19 and 99.20, as the user chose): a
// demodulator that is on (the "(on)" of the Lock-in page's list) gives the box its centre when the Demodulator changes,
// by the list, the address or the state, and once at the window's first state: an oscillator's frequency times the
// harmonic. A generator tone or a PLL has no fixed frequency: the box is emptied and disabled and names it ("PLL 2")
// while the demodulator is on with it, and Start keeps that reference. A demodulator that is off leaves the box as it
// was, for Start to set it on at that centre; nothing is changed while the box has the focus.
let centreFollowed = false;  // the first state's centre taken
let ownCentre = null;        // the box's own value while it names a tone or a PLL, given back when it is free again
const refName = d => (!d || !d.on ? "" : d.ref === "generator" ? `Tone ${(d.ref_index || 0) + 1}` :
    d.ref === "pll" ? `PLL ${(d.ref_index || 0) + 1}` : "");
// the box naming the chosen demodulator's tone or PLL, at every state, or free again
function showCentreRef() {
    const box = $("zs-centre"), name = refName(demodCfg(demodNow()));
    if (name) {
        if (!box.disabled) {
            ownCentre = box.value;
            box.value = "";
            box.disabled = true;
        }
        if (box.placeholder !== name) box.placeholder = name;
    } else if (box.disabled) {
        box.disabled = false;
        box.placeholder = "";
        if (ownCentre !== null) box.value = ownCentre;
        ownCentre = null;
    }
}
// the chosen demodulator's centre in the box when it is on with an oscillator; false before the first state
function followDemod() {
    if (!state) return false;
    showCentreRef();
    const d = demodCfg(demodNow()), box = $("zs-centre");
    if (d && d.on && d.ref === "oscillator" && d.freq_hz > 0 && document.activeElement !== box)
        box.value = String(Number((d.freq_hz * (d.harmonic > 0 ? d.harmonic : 1)).toPrecision(12)));
    return true;
}
"""),
        (r"""    const j = demodNow(), d = demodCfg(j), h = d && d.harmonic > 0 ? d.harmonic : 1;
    const from = $("zs-from").value;
""",
         r"""    const j = demodNow(), d = demodCfg(j), h = d && d.harmonic > 0 ? d.harmonic : 1;
    // a tone or a PLL that the box names (showCentreRef, Section 99.20): the demodulator's own reference, kept
    const own = $("zs-from").value === "typed" && $("zs-centre").disabled && !!refName(d);
    const from = own ? (d.ref === "pll" ? "pll" : "tone") : $("zs-from").value;
"""),
        (r"""        const t = parseInt($("zs-tone").value, 10) || 0, tone = toneOf(t);
""",
         r"""        const t = own ? d.ref_index || 0 : parseInt($("zs-tone").value, 10) || 0, tone = toneOf(t);
"""),
        (r"""        const p = parseInt($("zs-pll").value, 10) || 0, pc = pllCfg(p);
""",
         r"""        const p = own ? d.ref_index || 0 : parseInt($("zs-pll").value, 10) || 0, pc = pllCfg(p);
"""),
        (r"""    if (!send(lockin)) return false;
""",
         r"""    // marked as the zoom's, so that a demodulator it switches on goes off when the zoom leaves it (Section 99.20)
    if (!send(Object.assign(lockin, {by: "zoom"}))) return false;
"""),
        (r"""    const z = m.zoom || {};
    if (z.on) {
        follow("zs-demod", z.demod);
""",
         r"""    const z = m.zoom || {};
    const demodBefore = $("zs-demod").value;
    if (z.on) {
        follow("zs-demod", z.demod);
"""),
        (r"""    showDemod();
    showFrom();
    showRate();
""",
         r"""    // the Centre from the chosen demodulator: at the first state, and when the state moved the Demodulator
    if (!centreFollowed || $("zs-demod").value !== demodBefore) centreFollowed = followDemod();
    else showCentreRef();
    showDemod();
    showFrom();
    showRate();
"""),
        (r"""    $(id).addEventListener("change", () => {
        showFrom();
        showDemod();
        if (id !== "zs-from" && zoomOn() && performance.now() - sentAt > 300) start();
""",
         r"""    $(id).addEventListener("change", () => {
        if (id === "zs-demod") followDemod();  // the new demodulator's centre in the box (Section 99.20)
        showFrom();
        showDemod();
        if (id !== "zs-from" && zoomOn() && performance.now() - sentAt > 300) start();
"""),
    ],
    HTML: [
        (r"""and one that is off is switched on with the settings kept for it.</span>""",
         r"""and one that is off is switched on with the settings kept for it, and switched off again when the zoom leaves it (Off, a Single's end, another demodulator) unless the Lock-in page set it meanwhile.</span>"""),
        (r"""<span class="info-item">• Spectrum cursor: the frequency under the main page's spectrum cursor when the mouse last hovered over it.</span>""",
         r"""<span class="info-item">• Spectrum cursor: the frequency under the main page's spectrum cursor when the mouse last hovered over it.</span><span class="info-item">• When the Demodulator changes, and when the window opens, a demodulator that is on gives Centre (Hz) its centre, its oscillator's frequency times the harmonic; one on a generator tone or a PLL is named there instead ("PLL 2"), the box greyed, and Start keeps that reference.</span>"""),
    ],
    LOCKIN: [
        (r"""static ApWait g_ap[kLockinDemods] = {};
static bool g_ap_asking = false;
""",
         r"""static ApWait g_ap[kLockinDemods] = {};
static bool g_ap_asking = false;

// The demodulators the zoom switched on (framework_plan.md, Section 99.20, the user's case F1): a `set` marked
// `by: "zoom"` that turns an off demodulator on makes it the zoom's, and any other message for it makes it the user's.
// lockin_zoom_release switches the zoom's off again, their settings kept as an Off keeps them, when the zoom leaves
// them. Not kept across a restart of the gateway.
static bool g_zoom_owned[kLockinDemods] = {};
"""),
        (r"""    const int j = (j64 >= -1000000 && j64 <= 1000000) ? static_cast<int>(j64) : -1;
    yyjson_val* st = mget(m, "settings");
""",
         r"""    const int j = (j64 >= -1000000 && j64 <= 1000000) ? static_cast<int>(j64) : -1;
    yyjson_val* st = mget(m, "settings");
    // whom a demodulator is on for (Section 99.20): a message for it from elsewhere than the zoom makes it the user's
    const bool by_zoom = mstr_is(m, "by", "zoom");
    const bool for_demod = j >= 0 && j < kLockinDemods &&
                           (act == "set" || act == "off" || act == "autophase" || act == "reset" || act == "retune" ||
                            act == "phase");
    const bool was_on = for_demod && jbool(cfg_rec("demods", j), "on", false);
    if (for_demod && !by_zoom) g_zoom_owned[j] = false;
"""),
        (r"""                yyjson_mut_val* d = store_replace("demods", j, nd);
                jset_bool(G->store.doc, d, "on", true);
""",
         r"""                yyjson_mut_val* d = store_replace("demods", j, nd);
                jset_bool(G->store.doc, d, "on", true);
                if (by_zoom && !was_on) g_zoom_owned[j] = true;  // switched on by the zoom: the zoom's
"""),
        (r"""bool lockin_demod_on(int j) {
    yyjson_mut_val* d = j >= 0 && j < kLockinDemods ? cfg_rec("demods", j) : nullptr;
    return jbool(d, "on", false);
}
""",
         r"""bool lockin_demod_on(int j) {
    yyjson_mut_val* d = j >= 0 && j < kLockinDemods ? cfg_rec("demods", j) : nullptr;
    return jbool(d, "on", false);
}

// The demodulators the zoom switched on and taps no more switched off, their settings kept as an Off keeps them
// (framework_plan.md, Section 99.20): every one of the zoom's but `keep` (-1 for all), as the zoom moves to another
// demodulator or goes off. One already off, or switched off meanwhile, is only forgotten.
void lockin_zoom_release(int keep) {
    for (int j = 0; j < kLockinDemods; ++j) {
        if (!g_zoom_owned[j] || j == keep) continue;
        g_zoom_owned[j] = false;
        if (!jbool(cfg_rec("demods", j), "on", false)) continue;
        if (G->engine != nullptr) {
            CmdResult r = send(CMD_LOCKIN_OFF, j, nullptr);
            if (!cmd_ok(&r)) {
                say("demod", panel_text("demodulator", j, gw_said(r)));
                continue;
            }
        }
        g_ap[j].on = false;  // as an Off cancels a wait for Auto phase
        yyjson_mut_val* d = cfg_rec("demods", j);  // found again: the store may have changed while the command waited
        if (d != nullptr) jset_bool(G->store.doc, d, "on", false);
        say("demod", panel_text("demodulator", j, "off: the zoom that switched it on has left it"));
    }
}
"""),
    ],
    LOCKIN_H: [
        (r"""bool lockin_demod_on(int j);
""",
         r"""bool lockin_demod_on(int j);
// The demodulators the zoom switched on (a `set` marked by "zoom" that turned one on) switched off again, all but
// `keep` (-1 for all), when the zoom moves to another demodulator or goes off (framework_plan.md, Section 99.20).
void lockin_zoom_release(int keep);
"""),
    ],
    ZOOM: [
        (r"""#include "gw.h"
#include "modules.h"
#include "processing.h"  // kWindowNames, window_code
""",
         r"""#include "gw.h"
#include "lockin.h"  // lockin_zoom_release
#include "modules.h"
#include "processing.h"  // kWindowNames, window_code
"""),
        (r"""        jset_int(d, next, "generation", static_cast<int64_t>(r.results[0]));
        yyjson_mut_obj_put(G->store.root, yyjson_mut_strcpy(d, "zoom"), next);
""",
         r"""        jset_int(d, next, "generation", static_cast<int64_t>(r.results[0]));
        yyjson_mut_obj_put(G->store.root, yyjson_mut_strcpy(d, "zoom"), next);
        // a demodulator the zoom switched on and has moved away from goes off again (Section 99.20, case F1)
        lockin_zoom_release(static_cast<int>(jint(next, "demod", 0)));
"""),
        (r"""            say("zoom off", "ok");
        }
        forget_rows();
""",
         r"""            say("zoom off", "ok");
        }
        lockin_zoom_release(-1);  // the demodulators it switched on, off again (Section 99.20, case F1)
        forget_rows();
"""),
        (r"""        say(cmd_ok(&r) ? "single acquisition done: " + std::to_string(n) + (n == 1 ? " record" : " records")
                       : gw_said(r), cmd_ok(&r) ? "ok" : "error");
        G->state_dirty = true;
""",
         r"""        say(cmd_ok(&r) ? "single acquisition done: " + std::to_string(n) + (n == 1 ? " record" : " records")
                       : gw_said(r), cmd_ok(&r) ? "ok" : "error");
        lockin_zoom_release(-1);  // the demodulators it switched on, off again (Section 99.20, case F1)
        G->state_dirty = true;
"""),
    ],
    PAGE_CHECK: [
        (r"""deliverText(baseState());
console.log("the header's status line");
""",
         r"""elements["zs-centre"].value = "4321";  // a centre the window kept from before
deliverText(baseState());
checkText("the first state: demodulator 1 is on at 1000 Hz, so the box takes its centre (plan 99.20)",
          elements["zs-centre"].value, "1000");
console.log("the header's status line");
"""),
        (r"""console.log(failed.length ? `FAILED: ${failed.length} check(s): ${failed.join("; ")}` : "all checks passed");
""",
         r"""console.log("the Centre from the chosen demodulator, and Start's mark (plan Section 99.20)");
{
    // demodulator 3 on an oscillator at 1250 Hz, harmonic 2; 4 on PLL 2; 5 on tone 3; 6 off
    const ds = demods();
    Object.assign(ds[2], {on: true, freq_hz: 1250, harmonic: 2});
    Object.assign(ds[3], {on: true, ref: "pll", ref_index: 1});
    Object.assign(ds[4], {on: true, ref: "generator", ref_index: 2});
    const st = zoom => Object.assign(baseState(zoom), {lockin: {demods: ds, plls: [{on: false}, {on: true}]}});
    clock.t += 4000;
    deliverText(st());
    setSel("zs-from", "typed");
    elements["zs-centre"].value = "777";
    setSel("zs-demod", 2);
    checkText("demodulator 3 on an oscillator at 1250 Hz, harmonic 2: the box takes 2500",
              elements["zs-centre"].value, "2500");
    check("  the box free (1 = yes)", yes(!elements["zs-centre"].disabled), 1, 0);
    let n1 = ws.sent.length;
    elements["zs-on"].click(); flush();
    let s1 = sentSince(n1);
    checkText("  Start: the lock-in message marked as the zoom's", s1[0] ? `${s1[0].type} ${s1[0].by}` : "",
              "lockin zoom");
    setSel("zs-demod", 3);
    checkText("demodulator 4 on PLL 2: the box names it", elements["zs-centre"].placeholder, "PLL 2");
    check("  emptied and disabled (1 = yes)", yes(elements["zs-centre"].disabled && elements["zs-centre"].value === ""),
          1, 0);
    n1 = ws.sent.length;
    elements["zs-on"].click(); flush();
    s1 = sentSince(n1);
    checkText("  Start with Typed keeps its PLL, marked as the zoom's",
              s1[0] && s1[0].settings ? `${s1[0].settings.ref} ${s1[0].settings.ref_index} ${s1[0].by}` : "",
              "pll 1 zoom");
    setSel("zs-demod", 4);
    checkText("demodulator 5 on tone 3: the box names it", elements["zs-centre"].placeholder, "Tone 3");
    n1 = ws.sent.length;
    elements["zs-on"].click(); flush();
    s1 = sentSince(n1);
    checkText("  Start with Typed keeps its tone",
              s1[0] && s1[0].settings ? `${s1[0].settings.ref} ${s1[0].settings.ref_index}` : "", "generator 2");
    setSel("zs-demod", 5);
    check("demodulator 6 off: the box free again (1 = yes)",
          yes(!elements["zs-centre"].disabled && elements["zs-centre"].placeholder === ""), 1, 0);
    checkText("  with the value it had before it named a reference", elements["zs-centre"].value, "2500");
    clock.t += 4000;
    elements["zs-centre"].value = "111";
    deliverText(st({on: true, demod: 2}));
    checkText("the zoom's state moves the Demodulator to 3: the box takes its centre", elements["zs-centre"].value,
              "2500");
    elements["zs-centre"].value = "3000";
    deliverText(st({on: true, demod: 2}));
    checkText("  a later state leaves a typed centre as it is", elements["zs-centre"].value, "3000");
}

console.log(failed.length ? `FAILED: ${failed.length} check(s): ${failed.join("; ")}` : "all checks passed");
"""),
    ],
    GW_CHECK: [
        (r"""//   - plan Section 50.11: the single acquisition going for the page that asked, and for the REST front end's wait,
//     not for another page and no more once it ended; its end's reply tagged with the page that asked.
""",
         r"""//   - plan Section 50.11: the single acquisition going for the page that asked, and for the REST front end's wait,
//     not for another page and no more once it ended; its end's reply tagged with the page that asked;
//   - plan Section 99.20 (case F1): a demodulator that a lock-in set marked by "zoom" switched on is switched off
//     (code 51, its settings kept) when the zoom moves to another demodulator and at Off; one that was on before, or
//     that a lock-in message from elsewhere set meanwhile, stays on.
"""),
        (r"""int main() {
    json_store_init(&G->store);
""",
         r"""// A lock-in message as a page sends it, and demodulator j's `on` and `freq_hz` in the state's "lockin".
static void handle_lockin(const std::string& json) {
    Msg m;
    if (!msg_parse(json.data(), json.size(), &m)) {
        report(false, "message parsed: " + json, "no", "yes", 1, 0);
        return;
    }
    m.page = 1;
    gw_lock();
    gw_handle("lockin", &m);
    gw_unlock();
    msg_free(&m);
}
static double demod_field(int j, const char* k) {
    zoom_state_now();  // the state read again
    yyjson_val* lk = g_state ? yyjson_obj_get(yyjson_doc_get_root(g_state), "lockin") : nullptr;
    yyjson_val* ds = lk ? yyjson_obj_get(lk, "demods") : nullptr;
    return znum(ds ? yyjson_arr_get(ds, static_cast<size_t>(j)) : nullptr, k);
}
static size_t offs_for(uint32_t j) {  // code 51 (a demodulator's Off) sent for demodulator j
    std::lock_guard<std::mutex> g(g_mu);
    size_t n = 0;
    for (const Sent& s : g_sent) n += s.code == CMD_LOCKIN_OFF && s.target == j;
    return n;
}

// Plan Section 99.20, case F1: the zoom gives back the demodulators it switched on.
static void check_release() {
    std::printf("the demodulators the zoom switched on (plan Section 99.20)\n");
    handle_lockin(R"({"type":"lockin","action":"set","index":1,"settings":{"ref":"oscillator","freq_hz":1500},)"
                  R"("by":"zoom"})");
    handle(R"({"type":"zoom","action":"set","demod":1})");
    check_num("the zoom's set switched demodulator 2 on", demod_field(1, "on"), 1, 0);
    handle_lockin(R"({"type":"lockin","action":"set","index":0,"settings":{"ref":"oscillator","freq_hz":1000}})");
    handle_lockin(R"({"type":"lockin","action":"retune","index":0,"freq_hz":1200,"by":"zoom"})");
    handle(R"({"type":"zoom","action":"set","demod":0})");
    check_num("the zoom moved to demodulator 1: demodulator 2, which it switched on, off again", demod_field(1, "on"),
              0, 0);
    check_num("  code 51 sent once for demodulator 2", offs_for(1), 1, 0);
    check_num("  its settings kept: 1500 Hz", demod_field(1, "freq_hz"), 1500, 0);
    check_num("  demodulator 1, on before, stays on", demod_field(0, "on"), 1, 0);
    handle(R"({"type":"zoom","action":"off"})");
    check_num("Off: demodulator 1, the user's, stays on", demod_field(0, "on"), 1, 0);
    check_num("  and no code 51 for it", offs_for(0), 0, 0);
    handle_lockin(R"({"type":"lockin","action":"set","index":2,"settings":{"ref":"oscillator","freq_hz":700},)"
                  R"("by":"zoom"})");
    handle(R"({"type":"zoom","action":"set","demod":2})");
    handle_lockin(R"({"type":"lockin","action":"set","index":2,"settings":{"tau":0.2}})");
    handle(R"({"type":"zoom","action":"off"})");
    check_num("demodulator 3 switched on by the zoom, then set from elsewhere: the user's, on after Off",
              demod_field(2, "on"), 1, 0);
    handle_lockin(R"({"type":"lockin","action":"set","index":3,"settings":{"ref":"oscillator","freq_hz":900},)"
                  R"("by":"zoom"})");
    handle(R"({"type":"zoom","action":"set","demod":3})");
    handle(R"({"type":"zoom","action":"off"})");
    check_num("Off: demodulator 4, which the zoom switched on, off again", demod_field(3, "on"), 0, 0);
    check_num("  code 51 sent once for it", offs_for(3), 1, 0);
}

int main() {
    json_store_init(&G->store);
"""),
        (r"""    G->running = true;
    zoom_init();
""",
         r"""    G->running = true;
    lockin_init();  // the lock-in's settings, for the demodulators the zoom switches (Section 99.20)
    zoom_init();
"""),
        (r"""    if (G->results) results_close(G->results);
    G->results = nullptr;
    shm_close(&rm);
""",
         r"""    check_release();
    if (G->results) results_close(G->results);
    G->results = nullptr;
    shm_close(&rm);
"""),
    ],
}


def head_bytes(root, path):
    return subprocess.run(["git", "--no-optional-locks", "-C", str(root), "show", "HEAD:" + path],
                          capture_output=True, check=True).stdout


def apply(text, path):
    for old, new in EDITS[path]:
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"{path}: the text to replace occurs {count} times: {old[:70]!r}")
        if not path.endswith(".html"):
            long = [line for line in new.split("\n") if len(line) > 120]
            if long:
                raise SystemExit(f"{path}: new lines over 120 characters: {long}")
        text = text.replace(old, new)
    return text


def expected(root):
    """HEAD's text of each changed file with these edits (LF), by path."""
    return {path: apply(head_bytes(root, path).decode("utf-8"), path) for path in EDITS}


def on_disk(text, target):
    """The text with the line endings the working file has (CRLF where it holds any)."""
    crlf = target.exists() and b"\r\n" in target.read_bytes()
    return (text.replace("\n", "\r\n") if crlf else text).encode("utf-8")


def main():
    root = Path(sys.argv[1])
    check = "--check" in sys.argv[2:]
    texts = expected(root)
    if not check:
        for path, text in texts.items():  # never over another session's uncommitted edits
            working = (root / path).read_bytes().replace(b"\r\n", b"\n")
            if working not in (head_bytes(root, path), text.encode("utf-8")):
                raise SystemExit(f"{path}: the working file holds changes that are not HEAD's; nothing written")
    for path, text in texts.items():
        target = root / path
        data = on_disk(text, target)
        if check:
            same = target.read_bytes() == data
            print(f"{path}: {'holds the edits' if same else 'DIFFERS from HEAD with the edits'}")
        else:
            target.write_bytes(data)
            lines = data.count(b"\n")
            print(f"{path}: written, {lines} lines")


if __name__ == "__main__":
    main()
