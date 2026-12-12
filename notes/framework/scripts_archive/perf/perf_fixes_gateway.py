"""The gateway's part of the first five fixes of the performance review (notes/framework/performance_review.md):

1. the main loop's pace: each pass starts one period after the last deadline, waiting on a high-resolution waitable
   timer on Windows (a sleep there ended on the 15.625 ms tick: 21 passes a second instead of 30);
2. the state: the record folder scan marks it changed only when the running or finished recordings changed (free space
   alone waits for the state of the next second), and the calibration files are listed from a cache kept while the
   folder's .json files keep their names, sizes and times;
3. the readout as a view of its own, "readout", on by default so that a connection that never says otherwise keeps it;
   built only while a connection wants it and sent only to those;
4. the spectrogram's waiting rows trimmed 500 at a time instead of one per row (each trim moved the whole backlog);
5. the output preview's readout given the spectrum's peak as each channel's frequency hint (it fell back to a
   131,072-point FFT per channel five times a second), and CivetWeb's tcp_nodelay.

Each edit is an exact text replacement in the file's own line endings. Run from the repository root:

    python notes/framework/scripts_archive/perf/perf_fixes_gateway.py
"""
import sys

PACER = r'''// ---- the loop's pace ---------------------------------------------------------------------------------------------------
// Each pass starts one period after the last deadline, so that the passes keep their rate whatever each takes; a pass
// late by more than a period starts the schedule again from now instead of catching up in a burst. On Windows a sleep
// ends on the system timer's tick, 15.625 ms unless a program asks for less, which made the period of 1/30 s last
// 46.9 ms (21 passes a second): the wait there is a high-resolution waitable timer, as the engine's WASAPI thread uses
// (performance_review.md, "The gateway runs at 21 passes a second on Windows").
#if defined(_WIN32) && !defined(CREATE_WAITABLE_TIMER_HIGH_RESOLUTION)
#define CREATE_WAITABLE_TIMER_HIGH_RESOLUTION 0x00000002  // Windows 10 1803 and later; older systems refuse it
#endif
class Pacer {
public:
    explicit Pacer(double period) : period_(period), next_(mono_seconds()) {
#ifdef _WIN32
        timer_ = CreateWaitableTimerExW(nullptr, nullptr, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS);
        if (timer_ == nullptr) timer_ = CreateWaitableTimerExW(nullptr, nullptr, 0, TIMER_ALL_ACCESS);
#endif
    }
    ~Pacer() {
#ifdef _WIN32
        if (timer_ != nullptr) CloseHandle(timer_);
#endif
    }
    Pacer(const Pacer&) = delete;
    Pacer& operator=(const Pacer&) = delete;
    void wait() {
        next_ += period_;
        const double now = mono_seconds();
        if (next_ < now - period_) next_ = now;
        const double left = next_ - now;
        if (left <= 0) return;
#ifdef _WIN32
        if (timer_ != nullptr) {
            LARGE_INTEGER due;
            due.QuadPart = -static_cast<LONGLONG>(left * 1e7);  // relative, in units of 100 ns
            if (SetWaitableTimer(timer_, &due, 0, nullptr, nullptr, FALSE) &&
                WaitForSingleObject(timer_, INFINITE) == WAIT_OBJECT_0)
                return;
        }
#endif
        std::this_thread::sleep_for(std::chrono::duration<double>(left));
    }

private:
    double period_, next_;
#ifdef _WIN32
    HANDLE timer_ = nullptr;
#endif
};

'''

EDITS = {
    "gateway/src/gw_core.cpp": [
        ("// ---- the main loop ----------------------------------------------------------------------------------------------------\n"
         "\n"
         "static void pump() {\n"
         "    double t_retry = 0, t_state = 0, t_readout = 0, t_check = 0, t_sources = 0;\n",
         PACER +
         "// ---- the main loop ----------------------------------------------------------------------------------------------------\n"
         "\n"
         "static void pump() {\n"
         "    double t_retry = 0, t_state = 0, t_readout = 0, t_check = 0, t_sources = 0;\n"
         "    Pacer pacer(G->period);\n"),
        ("                    if (page_count() > 0 && t >= t_readout) {\n"
         "                        t_readout = t + 0.2;\n"
         "                        send_all(main_readout(), false);\n"
         "                    }\n",
         "                    // the readout only to the connections that show it (the view \"readout\", on unless a page\n"
         "                    // says otherwise), and built only while one does (performance_review.md)\n"
         "                    if (view_wanted(V_READOUT) && t >= t_readout) {\n"
         "                        t_readout = t + 0.2;\n"
         "                        send_view(V_READOUT, main_readout(), false);\n"
         "                    }\n"),
        ("        gw_unlock();\n"
         "        double left = G->period - (mono_seconds() - t);\n"
         "        if (left > 0) std::this_thread::sleep_for(std::chrono::duration<double>(left));\n"
         "    }\n",
         "        gw_unlock();\n"
         "        pacer.wait();\n"
         "    }\n"),
    ],
    "gateway/src/server.h": [
        ("// The views a page can show (gateway.py, VIEWS), as bits of a mask.\n"
         "enum View {\n"
         "    V_SCOPE = 0, V_SPECTRUM, V_SPECTROGRAM, V_OUT_SCOPE, V_OUT_SPECTRUM, V_LOCKIN, V_FRA, V_METERS, V_IMPEDANCE,\n"
         "    V_FILTER, V_CALIBRATION, V_PERSIST, V_SWEEP, V_COUNT\n"
         "};\n"
         "extern const char* const kViewNames[V_COUNT];\n"
         "constexpr unsigned kDefaultViews = (1u << V_SCOPE) | (1u << V_SPECTROGRAM) | (1u << V_SPECTRUM);\n"
         .replace("(1u << V_SPECTROGRAM) | (1u << V_SPECTRUM)", "(1u << V_SPECTRUM) | (1u << V_SPECTROGRAM)"),
         "// The views a page can show (gateway.py, VIEWS), as bits of a mask. V_READOUT is the main page's measurements every\n"
         "// 0.2 s (the message readout): on by default, so that a connection that never says otherwise keeps it, and asked\n"
         "// off by the pages that do not show it (performance_review.md).\n"
         "enum View {\n"
         "    V_SCOPE = 0, V_SPECTRUM, V_SPECTROGRAM, V_OUT_SCOPE, V_OUT_SPECTRUM, V_LOCKIN, V_FRA, V_METERS, V_IMPEDANCE,\n"
         "    V_FILTER, V_CALIBRATION, V_PERSIST, V_SWEEP, V_READOUT, V_COUNT\n"
         "};\n"
         "extern const char* const kViewNames[V_COUNT];\n"
         "constexpr unsigned kDefaultViews = (1u << V_SCOPE) | (1u << V_SPECTRUM) | (1u << V_SPECTROGRAM) | (1u << V_READOUT);\n"),
    ],
    "gateway/src/server.cpp": [
        ('                                         "calibration", "persist", "sweep"};\n',
         '                                         "calibration", "persist", "sweep", "readout"};\n'),
        ('                             "request_timeout_ms",\n'
         '                             "30000",\n'
         '                             nullptr};\n',
         '                             "request_timeout_ms",\n'
         '                             "30000",\n'
         '                             "tcp_nodelay",  // a small message is sent at once, not after the last one\'s ACK\n'
         '                             "1",\n'
         '                             nullptr};\n'),
    ],
    "gateway/src/record.cpp": [
        ("#include <cstring>\n", "#include <cstdlib>\n#include <cstring>\n"),
        ("void record_tick(double t) {\n",
         "// Whether two listings are the same document (both absent counts as the same).\n"
         "static bool same_json(const Json& a, const Json& b) {\n"
         "    if (!a || !b) return !a && !b;\n"
         "    size_t la = 0, lb = 0;\n"
         "    char* sa = yyjson_write(a.get(), 0, &la);\n"
         "    char* sb = yyjson_write(b.get(), 0, &lb);\n"
         "    const bool same = sa != nullptr && sb != nullptr && la == lb && std::memcmp(sa, sb, la) == 0;\n"
         "    std::free(sa);\n"
         "    std::free(sb);\n"
         "    return same;\n"
         "}\n"
         "\n"
         "void record_tick(double t) {\n"),
        ("        gw_lock();\n"
         "        g_running = std::move(active);\n"
         "        if (folder == g_settings.dir) {\n",
         "        gw_lock();\n"
         "        // the state is sent again at once only when the recordings changed; the free space alone goes with the\n"
         "        // state of the next second (performance_review.md: the scan marked it changed twice a second)\n"
         "        bool changed = !due.empty() || !same_json(g_running, active);\n"
         "        if (folder == g_settings.dir)\n"
         "            changed = changed || g_listed_folder != folder || !same_json(g_finished, done);\n"
         "        g_running = std::move(active);\n"
         "        if (folder == g_settings.dir) {\n"),
        ("        g_scanning = false;\n"
         "        G->state_dirty = true;\n"
         "    });\n",
         "        g_scanning = false;\n"
         "        if (changed) G->state_dirty = true;\n"
         "    });\n"),
    ],
    "gateway/src/calibration.cpp": [
        ("#include <cstring>\n", "#include <cstring>\n#include <mutex>\n"),
        ("std::vector<std::string> list_cal_files() {\n"
         "    std::vector<std::string> out;\n"
         "    std::error_code ec;\n"
         "    const fs::path dir = cal_folder();\n"
         "    if (!fs::exists(dir, ec)) return out;\n"
         "    std::vector<fs::path> paths;\n"
         "    for (const auto& ent : fs::directory_iterator(dir, ec)) {\n"
         "        std::string ext = ent.path().extension().string();\n"
         "        for (char& ch : ext) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));\n"
         "        if (ent.is_regular_file(ec) && ext == \".json\") paths.push_back(ent.path());\n"
         "    }\n",
         "// The calibration files' names, read from a cache while the folder's .json files keep their names, sizes and\n"
         "// times: the state lists them on every send, and reading and parsing each file then cost a millisecond or so per\n"
         "// file under the gateway's lock (performance_review.md). A file written, added, removed or renamed is read again.\n"
         "std::vector<std::string> list_cal_files() {\n"
         "    static std::mutex cache_mu;\n"
         "    static std::string cache_key;\n"
         "    static std::vector<std::string> cache_names;\n"
         "    std::vector<std::string> out;\n"
         "    std::error_code ec;\n"
         "    const fs::path dir = cal_folder();\n"
         "    if (!fs::exists(dir, ec)) return out;\n"
         "    std::vector<fs::path> paths;\n"
         "    std::string key = dir.string();\n"
         "    for (const auto& ent : fs::directory_iterator(dir, ec)) {\n"
         "        std::string ext = ent.path().extension().string();\n"
         "        for (char& ch : ext) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));\n"
         "        if (ent.is_regular_file(ec) && ext == \".json\") {\n"
         "            paths.push_back(ent.path());\n"
         "            std::error_code e2;\n"
         "            key += \"\\n\" + ent.path().filename().string() + \"|\" + std::to_string(ent.file_size(e2)) + \"|\" +\n"
         "                   std::to_string(static_cast<long long>(ent.last_write_time(e2).time_since_epoch().count()));\n"
         "        }\n"
         "    }\n"
         "    {\n"
         "        std::lock_guard<std::mutex> lk(cache_mu);\n"
         "        if (key == cache_key) return cache_names;\n"
         "    }\n"),
        ("        yyjson_doc_free(doc);\n"
         "    }\n"
         "    return out;\n"
         "}\n"
         "\n"
         "void load_current_file() {\n",
         "        yyjson_doc_free(doc);\n"
         "    }\n"
         "    std::lock_guard<std::mutex> lk(cache_mu);\n"
         "    cache_key = key;\n"
         "    cache_names = out;\n"
         "    return out;\n"
         "}\n"
         "\n"
         "void load_current_file() {\n"),
    ],
    "gateway/src/processing.h": [
        ("constexpr int kSgramPendingMax = 2000;\n",
         "constexpr int kSgramPendingMax = 2000;\n"
         "// Rows beyond kSgramPendingMax wait until there are this many more, then the oldest go in one move: dropping one\n"
         "// row per new row moved the whole backlog 93.75 times a second (performance_review.md).\n"
         "constexpr int kSgramPendingSlack = kSgramPendingMax / 4;\n"),
    ],
    "gateway/src/processing.cpp": [
        ("        if (g->flags.size() > static_cast<size_t>(kSgramPendingMax)) {\n"
         "            g->rows.erase(g->rows.begin(), g->rows.begin() + B);\n"
         "            g->flags.erase(g->flags.begin());\n"
         "            g->times.erase(g->times.begin());\n"
         "        }\n",
         "        if (g->flags.size() > static_cast<size_t>(kSgramPendingMax + kSgramPendingSlack)) {\n"
         "            const size_t drop = g->flags.size() - static_cast<size_t>(kSgramPendingMax);\n"
         "            g->rows.erase(g->rows.begin(), g->rows.begin() + static_cast<std::ptrdiff_t>(drop * B));\n"
         "            g->flags.erase(g->flags.begin(), g->flags.begin() + static_cast<std::ptrdiff_t>(drop));\n"
         "            g->times.erase(g->times.begin(), g->times.begin() + static_cast<std::ptrdiff_t>(drop));\n"
         "        }\n"),
    ],
    "gateway/src/preview.cpp": [
        ("    std::vector<MeasWaveform> w;\n"
         "    if (n >= 2) {\n"
         "        uint64_t got = 0;\n"
         "        const float* x = history_newest(&h, n, &got);\n"
         "        w = meas_waveform(x, got, mon->channels, mon->rate, nullptr, 0);\n"
         "    }\n"
         "    std::vector<double> p;\n"
         "    const bool have_p = spectrum_power(&mon->spectrum, &p);\n",
         "    std::vector<double> p;\n"
         "    const bool have_p = spectrum_power(&mon->spectrum, &p);\n"
         "    // each channel's spectral peak as the frequency hint of its crossings, as the main page's readout has: without\n"
         "    // one, the frequency fell back to a 131,072-point FFT per channel five times a second (performance_review.md)\n"
         "    std::vector<double> hints(mon->channels, kNaN);\n"
         "    for (uint32_t c = 0; c < mon->channels && have_p; ++c) {\n"
         "        double f = kNaN, level = kNaN;\n"
         "        if (spectrum_peak(&mon->spectrum, p, c, 10.0, &f, &level)) hints[c] = f;\n"
         "    }\n"
         "    std::vector<MeasWaveform> w;\n"
         "    if (n >= 2) {\n"
         "        uint64_t got = 0;\n"
         "        const float* x = history_newest(&h, n, &got);\n"
         "        w = meas_waveform(x, got, mon->channels, mon->rate, hints.data(), static_cast<uint32_t>(hints.size()));\n"
         "    }\n"),
    ],
}


def main():
    texts = {}
    for path, edits in EDITS.items():
        t = open(path, encoding="utf-8", newline="").read()
        eol = "\r\n" if "\r\n" in t else "\n"
        for old, new in edits:
            old, new = old.replace("\n", eol), new.replace("\n", eol)
            if t.count(old) != 1:
                sys.exit(f"{path}: {t.count(old)} matches of {old[:80]!r}; nothing written")
            t = t.replace(old, new)
        texts[path] = t
    for path, t in texts.items():
        open(path, "w", encoding="utf-8", newline="").write(t)
        print(f"{path}: {len(EDITS[path])} edits")


if __name__ == "__main__":
    main()
