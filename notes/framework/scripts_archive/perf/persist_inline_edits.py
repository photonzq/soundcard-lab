r"""The smaller edits of the persistence work, run inline while it was built, collected here in the order they were made
(each an exact replacement; an edit whose new text is already there is skipped):

1. gateway/src/server.cpp, server.h, gw_core.cpp: a frame of a view that shows only its newest takes the place of a
   frame of the same view still waiting in a page's queue (send_view_latest, send_page_latest; OutMsg.latest).
2. gateway/src/main_page.cpp: the includes in order (<algorithm> for std::min, "zero_runs.h" last).
3. frontend/web/app.js: a scope frame alone does not redraw the scope while a picture is shown; persistOver without a
   closure per pixel.
4. frontend/checks/page_logic_check.js: the colour map's reference from the page's selected map; a check's name; the
   scope's drawing calls read through getContext.
5. frontend/tools/persist_measure.py: the page's state counts dropped (the engine's own counts are read), the
   options --page-timing (with its key renamed from "t" to "pt") and --hidden.
6. notes/framework/interfaces.md: the coded sizes as measured, $C$ defined, the compositing in $c_1, \alpha_1, c_2,
   \alpha_2$ (the byte is $b$ there), $N$ defined, the compositing formula on one line.

    python persist_inline_edits.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
EDITS = []


def edit(path, old, new):
    EDITS.append((path, old, new))


# 1. the queue
edit("gateway/src/server.cpp", """struct OutMsg {
    std::string data;
    bool binary;
};""", """struct OutMsg {
    std::string data;
    bool binary;
    int latest;  // the view whose newest frame this is (a newer one takes its place in the queue), or -1
};""")
edit("gateway/src/server.cpp", """    bool closing;
    unsigned dropped;
""", """    bool closing;
    unsigned dropped;   // messages not queued because the queue was full
    unsigned replaced;  // frames replaced in the queue by a newer frame of their view before they went out
""")
edit("gateway/src/server.cpp", """static void put(Page* p, const std::string& data, bool binary) {
    std::lock_guard<std::mutex> lock(p->mu);
    if (p->closing) return;
    if (p->queue.size() >= kSendQueue) {
        ++p->dropped;
        return;
    }
    p->queue.push_back(OutMsg{data, binary});
    p->cv.notify_one();
}""", """// A frame of a view that shows only its newest (`latest` >= 0) takes the place of one of the same view still waiting
// in the page's queue, so that a slow connection gets the newest trace or picture next rather than a backlog of old
// ones; every other message waits its turn.
static void put(Page* p, const std::string& data, bool binary, int latest = -1) {
    std::lock_guard<std::mutex> lock(p->mu);
    if (p->closing) return;
    if (latest >= 0) {
        for (OutMsg& m : p->queue) {
            if (m.latest == latest) {
                m.data = data;
                ++p->replaced;
                return;
            }
        }
    }
    if (p->queue.size() >= kSendQueue) {
        ++p->dropped;
        return;
    }
    p->queue.push_back(OutMsg{data, binary, latest});
    p->cv.notify_one();
}""")
edit("gateway/src/server.cpp", """void send_page(int page, const std::string& data, bool binary) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages)
        if (p->id == page) put(p, data, binary);
}""", """void send_page(int page, const std::string& data, bool binary) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages)
        if (p->id == page) put(p, data, binary);
}

void send_view_latest(int view, const std::string& data) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages)
        if (p->views >> view & 1u) put(p, data, true, view);
}

void send_page_latest(int page, int view, const std::string& data) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages)
        if (p->id == page) put(p, data, true, view);
}""")
edit("gateway/src/server.cpp", """    p->dropped = 0;
""", """    p->dropped = 0;
    p->replaced = 0;
""")
edit("gateway/src/server.h", """void send_page(int page, const std::string& data, bool binary);
""", """void send_page(int page, const std::string& data, bool binary);
// The newest binary frame of a view that shows only its newest (scope, spectrum, persistence, output trace and
// spectrum): it takes the place of a frame of the same view still waiting in a page's queue (interfaces.md, Section 8).
void send_view_latest(int view, const std::string& data);
void send_page_latest(int page, int view, const std::string& data);
""")
edit("gateway/src/gw_core.cpp", """    if (view_wanted(view)) send_view(view, data, true);
}""", """    if (view_wanted(view)) send_view_latest(view, data);
}""")
edit("gateway/src/gw_core.cpp", """            if ((added >> v & 1u) && v != V_SPECTROGRAM && gw_cached(v) != nullptr)
                send_page(m->page, *gw_cached(v), true);""", """            if ((added >> v & 1u) && v != V_SPECTROGRAM && gw_cached(v) != nullptr)
                send_page_latest(m->page, v, *gw_cached(v));""")

# 2. the includes
edit("gateway/src/main_page.cpp", '#include "persistence.h"\n#include "zero_runs.h"\n', '#include "persistence.h"\n')
edit("gateway/src/main_page.cpp", '#include "trigger.h"\n\nstatic const double kNaN',
     '#include "trigger.h"\n#include "zero_runs.h"\n\nstatic const double kNaN')
edit("gateway/src/main_page.cpp", '#include <cmath>\n#include <cstring>\n#include <limits>\n',
     '#include <algorithm>\n#include <cmath>\n#include <cstring>\n#include <limits>\n')

# 3. the page
edit("frontend/web/app.js", """            if (f.kind === KIND_SCOPE) { scopeFrame = f; requestDraw("scope"); }""",
     """            // While a persistence picture is shown it replaces the trace, so a new trace alone does not redraw the
            // scope; the pictures do (at most 10 a second), and they bring the newest trace's axis and cursor along.
            if (f.kind === KIND_SCOPE) { scopeFrame = f; if (!persistShown()) requestDraw("scope"); }""")
edit("frontend/web/app.js", """    const at = (top >>> 24) / 255, ab = (below >>> 24) / 255, wb = ab * (1 - at), a = at + wb;
    if (a <= 0) return 0;
    const mix = sh => Math.round((((top >>> sh) & 255) * at + ((below >>> sh) & 255) * wb) / a);
    return (mix(0) | (mix(8) << 8) | (mix(16) << 16) | (Math.round(255 * a) << 24)) >>> 0;
}""", """    const at = (top >>> 24) / 255, ab = (below >>> 24) / 255, wb = ab * (1 - at), a = at + wb;
    if (a <= 0) return 0;
    const r = Math.round(((top & 255) * at + (below & 255) * wb) / a);
    const g = Math.round((((top >>> 8) & 255) * at + ((below >>> 8) & 255) * wb) / a);
    const b = Math.round((((top >>> 16) & 255) * at + ((below >>> 16) & 255) * wb) / a);
    return (r | (g << 8) | (b << 16) | (Math.round(255 * a) << 24)) >>> 0;
}""")

# 4. the page check (applied between persist_page_check.py and persist_page_check_one_canvas.py)
edit("frontend/checks/page_logic_check.js", """    const map = run("COLORMAPS.viridis"), q = new Uint8ClampedArray(4);""",
     """    const map = run(`COLORMAPS[$("sg-cmap").value]`), q = new Uint8ClampedArray(4);  // the map the page has selected""")
edit("frontend/checks/page_logic_check.js", """    check("a coded picture: flagged (flags & 256) and smaller than its bytes (1 = yes)",""",
     """    check("a coded picture: flagged (flags & 256), its points W H (1 = yes)",""")
edit("frontend/checks/page_logic_check.js", """    elements.scope.ctx.calls.drawImage = 0;""",
     """    elements.scope.getContext("2d").calls.drawImage = 0;""")

# 5. the measuring tool (the options' code as it stands in frontend/tools/persist_measure.py)
edit("frontend/tools/persist_measure.py", '''        st = await cdp.js("({rate: state.input.rate, mapping: state.results_mapping || null})")
        fs = float(st["rate"])''', '''        fs = float(await cdp.js("state.input.rate"))''')

# 6. the contract's corrections
edit("notes/framework/interfaces.md",
     "everywhere). In the live measurements the pictures were 4 to 11 % lit and their coding 8 to 13 times smaller\r\n"
     "(performance_review.md, The persistence after its fixes).",
     "everywhere). In the live measurements a picture of 511 584 bytes coded to 32 to 84 kB with a tone and 32 traces\r\n"
     "(6 to 16 times smaller), 53 to 180 kB with infinite persistence and 9 to 25 kB with the input's noise alone\r\n"
     "(performance_review.md, The persistence after its fixes).")
edit("notes/framework/interfaces.md", "literal bytes, until the $C\\,W\\,H$ bytes are filled;",
     "literal bytes, until the picture's $C\\,W\\,H$ bytes ($C$ = `channels`) are filled;")
edit("notes/framework/interfaces.md",
     "later channel's colour goes over the earlier one's (source-over without premultiplying: $\\alpha = \\alpha_t + \\alpha_b\r\n"
     "(1 - \\alpha_t)$, each component $(c_t \\alpha_t + c_b \\alpha_b (1 - \\alpha_t))/\\alpha$, rounded), as one channel's\r\n"
     "layer drawn over the other's.",
     "later channel's colour goes over the earlier one's (source-over without premultiplying, with $c_1$, $\\alpha_1$ the\r\n"
     "earlier channel's colour component and opacity and $c_2$, $\\alpha_2$ the later one's:\r\n"
     "$\\alpha = \\alpha_2 + \\alpha_1 (1 - \\alpha_2)$ and each component $(c_2 \\alpha_2 + c_1 \\alpha_1 (1 - \\alpha_2))/\\alpha$, rounded), as one channel's\r\n"
     "layer drawn over the other's.")
edit("notes/framework/interfaces.md",
     "two channels (a tone's band, noise lit everywhere, which codes to $N + 4$ bytes, and an\r\nall-dark picture, 4 bytes)",
     "two channels (a tone's band; noise lit everywhere, which codes to $N + 4$ bytes for the $N$ bytes of the picture; and\r\nan all-dark picture, 4 bytes)")


def main():
    for path, old, new in EDITS:  # compared with the line ends made LF, written back with the file's own
        p = ROOT / path
        raw = p.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        s, old, new = (t.replace("\r\n", "\n") for t in (raw, old, new))
        if new in s:
            print(f"skip (done): {path}")
            continue
        assert s.count(old) == 1, f"{path}: the old text is not there once"
        s = s.replace(old, new)
        p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
        print(f"edited: {path}")


if __name__ == "__main__":
    main()
