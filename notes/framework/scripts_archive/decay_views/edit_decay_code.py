"""The decay views' edits of files shared with other work (framework_plan.md, Section 122.8; interfaces.md, Section
13.10): the gateway's FRA action "decay" (gateway/src/fra.cpp), the Room acoustics panel's Decay… button and the two
scripts (frontend/web/fra.html), the pop-up's mount and its calls (frontend/web/fra.js), the pop-up's layout
(frontend/web/fra.css), and the page check's script list (frontend/checks/fra_page_check.js). Each edit is anchored on
text that must be there once; the files keep their line endings. The new files (decay_views.h/.cpp, the check program,
fra_decay.js, the render check) are not touched here.

Usage: python edit_decay_code.py <repository root>"""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("frontend/checks/fra_page_check.js", [(
    '"refine_ui.js", "polezero.js", "fra_fit.js", "fra_export.js", "fra.js"])',
    '"refine_ui.js", "polezero.js", "fra_fit.js", "fra_export.js", "wf3d.js", "fra_decay.js", "fra.js"])')])

edit("frontend/web/fra.css", [(
    ".fra-history-buttons { flex-wrap: wrap; }\n",
    ".fra-history-buttons { flex-wrap: wrap; }\n"
    "\n"
    "/* The decay views' pop-up (fra_decay.js; interfaces.md, Section 13.10): its settings in two pairs of columns, the 3D\n"
    "   plot of the slices under them. */\n"
    "dialog.fra-decay-dialog { width: 720px; }\n"
    "dialog.fra-decay-dialog .fra-decay-form { grid-template-columns: auto 1fr auto 1fr; column-gap: 12px; }\n"
    ".fra-decay-plot { display: block; width: 100%; height: 380px; }\n")])

edit("frontend/web/fra.html", [
    ('<select id="fra-room-band" aria-label="Band of the energy decay (Schroeder) curve"></select></label>\n',
     '<select id="fra-room-band" aria-label="Band of the energy decay (Schroeder) curve"></select></label>\n'
     '                <button id="fra-room-decay-open" type="button" title="Opens the decay views of the band picked: '
     'how the response dies away, frequency by frequency">Decay\u2026</button>\n'),
    ('<script src="/static/fra_fit.js"></script>\n',
     '<script src="/static/fra_fit.js"></script>\n<script src="/static/wf3d.js"></script>\n'
     '<script src="/static/fra_decay.js"></script>\n'),
])

edit("frontend/web/fra.js", [
    ("// The curve fit of poles and zeros (fra_fit.js; framework_plan.md, Section 111.15; interfaces.md, Section 13.8): a\n",
     "// The decay views, a pop-up of the Room acoustics panel (fra_decay.js; interfaces.md, Section 13.10).\n"
     "const decayUi = FraDecay.mount({\n"
     "    send: m => {\n"
     "        if (socket?.readyState !== WebSocket.OPEN) return false;\n"
     "        socket.send(JSON.stringify(m));\n"
     "        return true;\n"
     "    },\n"
     "    impulse: () => (impulse && impulseMode() ? impulse : null),\n"
     "    band: () => roomBandSelected(roomShown()),\n"
     "    fileStem: run => fileStem(\"impulse\", run),\n"
     "    panel: el(\"room-panel\"),\n"
     "    button: el(\"room-decay-open\"),\n"
     "});\n"
     "// The curve fit of poles and zeros (fra_fit.js; framework_plan.md, Section 111.15; interfaces.md, Section 13.8): a\n"),
    ('    el("room-panel").hidden = !r;\n    if (!r) {\n',
     '    el("room-panel").hidden = !r;\n    if (!r) {\n        decayUi.close();  // a pop-up of the panel goes with it\n'),
    ('            el("room-band").value = b.label;\n            roomCursor = null;\n            showRoom();\n',
     '            el("room-band").value = b.label;\n            roomCursor = null;\n            showRoom();\n'
     '            decayUi.onBand();\n'),
    ("    impulseSamples = samples;\n",
     "    impulseSamples = samples;\n"
     "    decayUi.onImpulse();  // the pop-up, when open, asks for the new impulse's slices\n"),
    ("            roomResult = m;\n            displayResult();\n        }\n",
     "            roomResult = m;\n            displayResult();\n            decayUi.onBand();  // a new run's bands\n"
     "        }\n        else if (m.type === \"fra_decay\") decayUi.onMessage(m);\n"),
    ('el("room-band").addEventListener("change", () => { roomCursor = null; showRoom(); });',
     'el("room-band").addEventListener("change", () => { roomCursor = null; showRoom(); decayUi.onBand(); });'),
])

DECAY_CPP = """    // The decay views of the impulse kept (interfaces.md, Section 13.10): computed from a copy with the lock released,
    // as the gate is, and sent to the page that asked.
    if (action == "decay") {
        yyjson_val* rev = mget(m, "revision");
        int64_t req_run = -1;
        const bool have_run = parse_int_arg(mget(m, "run"), &req_run);
        DecayRequest rq;
        DecayResult res;
        bool whole = true;
        auto whole_of = [&](const char* key, int def) {
            const double v = mnum(m, key, def);
            if (!std::isfinite(v) || v != std::floor(v) || std::fabs(v) > 1e6) {
                whole = false;
                return def;
            }
            return static_cast<int>(v);
        };
        rq.low_hz = mnum(m, "low_hz", rq.low_hz);
        rq.high_hz = mnum(m, "high_hz", rq.high_hz);
        rq.rise_ms = mnum(m, "rise_ms", rq.rise_ms);
        rq.window_ms = mnum(m, "window_ms", rq.window_ms);
        rq.range_ms = mnum(m, "range_ms", rq.range_ms);
        rq.periods = mnum(m, "periods", rq.periods);
        rq.slices = whole_of("slices", rq.slices);
        rq.ppo = whole_of("ppo", rq.ppo);
        rq.smoothing = whole_of("smoothing", rq.smoothing);
        rq.bandwidth = whole_of("bandwidth", rq.bandwidth);
        if (!decay_view_of(mstr(m, "view", "window"), &rq.view)) res.error = "Choose the view: window, csd or burst.";
        else if (!whole)
            res.error = "Enter whole numbers for the slices, the points per octave, the smoothing and the band.";
        else if (!g_has_impulse || !have_run || static_cast<uint64_t>(req_run) != g_impulse.run)
            res.error = "The impulse response is no longer available.";
        if (res.error.empty()) {
            const FraImpulse imp_copy = g_impulse;
            gw_unlock();
            res = decay_compute(imp_copy, rq);
            gw_lock();
        }
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* o = decay_json(d, res, rq, have_run && req_run >= 0 ? static_cast<uint64_t>(req_run) : 0, rev);
        emit_page(m->page, json_text(d, o));
        yyjson_mut_doc_free(d);
        return true;
    }

"""
edit("gateway/src/fra.cpp", [
    ('#include "civetweb.h"\n#include "defaults.h"\n', '#include "civetweb.h"\n#include "decay_views.h"\n#include "defaults.h"\n'),
    ("    CmdResult reply = {};\n    std::string warning;\n    if (action == \"cancel\") {\n",
     DECAY_CPP + "    CmdResult reply = {};\n    std::string warning;\n    if (action == \"cancel\") {\n"),
])
