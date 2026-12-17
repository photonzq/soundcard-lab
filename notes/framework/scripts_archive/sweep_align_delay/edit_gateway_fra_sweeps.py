"""Gateway fra.cpp: the delay kept is shared with the Sweeps page (framework_plan.md, Section 89.7). A page that shows
the sweep view may send align and forget; fra_align and an alignment's fra_status go to the sweep view as well as to
the FRA view, a page that adds the sweep view gets the delay kept, and the status is read while a Sweeps page is open.
The check hook's target 3 records a send to the sweep view. Run from the repository's root."""
import pathlib


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path}: expected one {old[:70]!r}, found {n}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


edit("gateway/src/fra.h", [(
    "// Record every text message the FRA part sends: target 0 = all, 1 = view V_FRA, 2 = one page.",
    "// Record every text message the FRA part sends: target 0 = all, 1 = view V_FRA, 2 = one page, 3 = view V_SWEEP (the\n"
    "// delay kept and an alignment's status, which the Sweeps page shares; framework_plan.md, Section 89.7).")])

edit("gateway/src/fra.cpp", [
    ('''void emit_page(int page, const std::string& text) {''',
     '''// The delay kept and an alignment's status: to the FRA view and to the sweep view, since the Sweeps page shares the
// delay (framework_plan.md, Section 89.7).
void emit_align_views(const std::string& text) {
    emit_view(text);
    if (g_send_hook) g_send_hook(3, 0, text);
    if (view_wanted(V_SWEEP)) send_view(V_SWEEP, text, false);
}

void emit_page(int page, const std::string& text) {'''),
    ('''    if (text != g_align_json) {
        g_align_json = text;
        emit_view(text);
    }''', '''    if (text != g_align_json) {
        g_align_json = text;
        emit_align_views(text);
    }'''),
    ('''        g_status_json = status_json;
        emit_view(g_status_json);''', '''        g_status_json = status_json;
        // an alignment's status reaches the Sweeps page too, whose Align delay may have started it (Section 89.7)
        if (run > 0 && total == 0) emit_align_views(g_status_json);
        else emit_view(g_status_json);'''),
    ('''void fra_views_added(int page, unsigned added) {
    if (!(added & (1u << V_FRA))) return;''', '''void fra_views_added(int page, unsigned added) {
    // the Sweeps page shares the delay kept (Section 89.7)
    if ((added & (1u << V_SWEEP)) && !(added & (1u << V_FRA)) && !g_align_json.empty()) emit_page(page, g_align_json);
    if (!(added & (1u << V_FRA))) return;'''),
    ('''    if (!(running || view_wanted(V_FRA) || view_wanted(V_IMPEDANCE))) return;
    if (!fra_slot_available()) return;''', '''    // a Sweeps page shows the delay kept, which the poll reads (Section 89.7)
    if (!(running || view_wanted(V_FRA) || view_wanted(V_IMPEDANCE) || view_wanted(V_SWEEP))) return;
    if (!fra_slot_available()) return;'''),
    ('''    if (m->page > 0 && !(page_views(m->page) & (1u << V_FRA))) return true;

    const std::string action = mstr(m, "action", "");''', '''    // The Sweeps page shares the delay kept: a page that shows the sweep view may align and forget (Section 89.7).
    const bool shared = (mstr_is(m, "action", "align") || mstr_is(m, "action", "forget")) && m->page > 0 &&
                        (page_views(m->page) & (1u << V_SWEEP));
    if (m->page > 0 && !(page_views(m->page) & (1u << V_FRA)) && !shared) return true;

    const std::string action = mstr(m, "action", "");'''),
])
