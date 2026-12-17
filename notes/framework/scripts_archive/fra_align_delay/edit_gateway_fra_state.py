"""Gateway fra.cpp: the alignment's state reset in fra_init, cleared with the results, sent to a page that adds the FRA
view, and read again when a stream reopens (fra_tick). Run from the repository's root."""
import pathlib
p = pathlib.Path("gateway/src/fra.cpp")
raw = p.read_bytes(); crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
def rep(old, new):
    global s
    n = s.count(old)
    if n != 1: raise SystemExit(f"expected one {old[:70]!r}, found {n}")
    s = s.replace(old, new)
rep('''    g_test_mode = false;
    g_test_fra = nullptr;
    g_test_imp = nullptr;
    store_default("fra_settings", "fra_settings");
}''', '''    g_test_mode = false;
    g_test_fra = nullptr;
    g_test_imp = nullptr;
    g_align_dirty = true;
    g_align_json.clear();
    g_align_streams.clear();
    g_align_frames = g_align_quality = kNaN;
    g_align_packed = g_align_at = 0.0;
    store_default("fra_settings", "fra_settings");
}''')
rep('''    g_room_json.clear();
    g_status_json.clear();
    // No FRA runs without the engine:''', '''    g_room_json.clear();
    g_status_json.clear();
    g_align_json.clear();  // the alignment was the engine's: the next engine is asked (Section 13.5)
    g_align_dirty = true;
    // No FRA runs without the engine:''')
rep('''    if (!g_status_json.empty()) emit_page(page, g_status_json);
    if (!g_result_json.empty()) emit_page(page, g_result_json);''', '''    if (!g_status_json.empty()) emit_page(page, g_status_json);
    if (!g_result_json.empty()) emit_page(page, g_result_json);
    if (!g_align_json.empty()) emit_page(page, g_align_json);''')
rep('''void fra_tick(double t) {
    if (t < g_next_poll || g_polling) return;''', '''void fra_tick(double t) {
    // a reopened stream: the engine drops the alignment it kept (Section 13.5), which the next poll reads
    const std::string streams = align_streams();
    if (streams != g_align_streams) {
        g_align_streams = streams;
        g_align_dirty = true;
    }
    if (t < g_next_poll || g_polling) return;''')
open(p, "wb").write((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok", "crlf" if crlf else "lf")
