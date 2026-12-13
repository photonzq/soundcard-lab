// Checks of the lock-in history on disk (src/lockin_disk.h; framework_plan.md, Section 53), in a temporary folder:
// the CSV rows written back from the segment files, the demodulators' mask and its empty cells, the length kept by
// whole segments, the history started again at a new rate, a new stream, Clear and a new data folder, the files of an
// earlier run removed, deletions deferred while a view is out, and nothing written while it is off. Each check prints
// value, reference, error and tolerance.
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "files_data.h"  // repr_float
#include "lockin_disk.h"

namespace fs = std::filesystem;

static int g_checks = 0, g_failed = 0;
static void check(const std::string& what, double value, double ref, double tol) {
    const double err = std::fabs(value - ref);
    const bool ok = err <= tol;
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", what.c_str(),
                value, ref, err, tol);
}
static void check_text(const std::string& what, const std::string& value, const std::string& ref) {
    ++g_checks;
    const bool ok = value == ref;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value \"%s\", reference \"%s\"\n", ok ? "ok  " : "FAIL", what.c_str(), value.c_str(), ref.c_str());
}

// The stream's frames: 16 channels, channel c of frame i holds c + i / 1000 (exact in float32 for these sizes).
static std::vector<float> frames_of(int64_t first, uint64_t n) {
    std::vector<float> v(n * 16);
    for (uint64_t i = 0; i < n; ++i)
        for (int c = 0; c < 16; ++c) v[i * 16 + c] = static_cast<float>(c + static_cast<double>(first + i) / 1000.0);
    return v;
}
static void add(LockinDisk* h, const std::string& folder, int64_t first, uint64_t n, uint32_t mask, double rate = 100.0) {
    const auto v = frames_of(first, n);
    lkd_add(h, folder, first, rate, v.data(), n, 16, mask);
}
static std::vector<std::string> rows(LockinDisk* h, const std::vector<int>& cols) {
    LockinDiskView v;
    std::vector<std::string> out;
    if (!lkd_view(h, &v)) return out;
    std::string all;
    lkd_write_rows(v, cols, [&](const std::string& s) { all += s; return true; });
    lkd_release(h);
    std::istringstream in(all);
    for (std::string line; std::getline(in, line);) out.push_back(line);
    return out;
}
static int seg_files(const std::string& dir) {
    int n = 0;
    std::error_code ec;
    for (const auto& e : fs::directory_iterator(dir, ec))
        if (e.path().extension() == ".lkh") ++n;
    return n;
}
static std::string expect_row(int64_t idx, double rate, const std::vector<int>& cols, uint32_t mask) {
    std::string s = repr_float(static_cast<double>(idx) / rate);
    for (int j : cols) {
        s += ',';
        if (mask & (1u << j)) s += repr_float(static_cast<float>(2 * j + static_cast<double>(idx) / 1000.0));
        s += ',';
        if (mask & (1u << j)) s += repr_float(static_cast<float>(2 * j + 1 + static_cast<double>(idx) / 1000.0));
    }
    return s;
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    const fs::path base = fs::temp_directory_path() / ("scm-lockin-disk-check-" + std::to_string(std::rand()));
    fs::create_directories(base);
    const std::string folder = base.string(), dir = (base / "lockin_history").string();

    std::printf("off: nothing written\n");
    LockinDisk h;
    add(&h, folder, 0, 10, 0x5);
    check("files while off", seg_files(dir), 0, 0);
    check("frames while off", static_cast<double>(lkd_frames(&h)), 0, 0);

    std::printf("rows and the demodulators' mask\n");
    h.enabled = true;
    add(&h, folder, 1000, 50, 0x5);  // demodulators 1 and 3
    add(&h, folder, 1050, 30, 0x1);  // demodulator 1 only
    check("frames kept", static_cast<double>(lkd_frames(&h)), 80, 0);
    check("bytes: two blocks of 32 + 50 x 4 x 4 and 32 + 30 x 2 x 4", static_cast<double>(lkd_bytes(&h)),
          32 + 50 * 16 + 32 + 30 * 8, 0);
    const std::vector<int> cols = {0, 2};
    auto r = rows(&h, cols);
    check("rows", static_cast<double>(r.size()), 80, 0);
    check_text("first row (index 1000, demodulators 1 and 3)", r.empty() ? "" : r[0], expect_row(1000, 100.0, cols, 0x5));
    check_text("row 50 (index 1050, demodulator 3 off: its cells empty)", r.size() > 50 ? r[50] : "",
               expect_row(1050, 100.0, cols, 0x1));
    LockinDiskView v;
    lkd_view(&h, &v);
    check("the view's mask: demodulators 1 and 3", v.mask, 0x5, 0);
    check("the view's first and last index", static_cast<double>(v.first * 10000 + v.last), 1000 * 10000 + 1079, 0);
    std::printf("Clear while a view is out: the files wait for its release\n");
    lkd_clear(&h);
    check("after Clear: frames", static_cast<double>(lkd_frames(&h)), 0, 0);
    check("after Clear, the view out: its file still there", seg_files(dir), 1, 0);
    lkd_release(&h);
    check("after the release: no file", seg_files(dir), 0, 0);

    std::printf("the length kept: 10 s at 100 frames/s, segments of 1 s\n");
    lkd_set_seconds(&h, 10.0);
    for (int64_t i = 0; i < 3000; i += 50) add(&h, folder, i, 50, 0x1);
    check("frames kept (10 s x 100)", static_cast<double>(lkd_frames(&h)), 1000, 0);
    check("segment files: the 10 s and the one being cut", seg_files(dir), 11, 1);
    r = rows(&h, {0});
    check("rows written", static_cast<double>(r.size()), 1000, 0);
    check_text("the oldest row: index 2000", r.empty() ? "" : r[0], expect_row(2000, 100.0, {0}, 0x1));

    std::printf("started again: a new rate, an index going back\n");
    add(&h, folder, 5000, 20, 0x1, 50.0);
    check("a new rate: only its frames", static_cast<double>(lkd_frames(&h)), 20, 0);
    check("  its files", seg_files(dir), 1, 0);
    add(&h, folder, 100, 20, 0x1, 50.0);
    check("an index going back (a new lock-in stream): only its frames", static_cast<double>(lkd_frames(&h)), 20, 0);

    std::printf("another data folder; the files of an earlier run\n");
    const fs::path other = base / "other";
    fs::create_directories(other / "lockin_history");
    std::ofstream(other / "lockin_history" / "seg-99.lkh") << "an earlier run";
    std::ofstream(other / "lockin_history" / "notes.txt") << "not ours";
    add(&h, other.string(), 200, 10, 0x1, 50.0);
    check("the old folder's files deleted", seg_files(dir), 0, 0);
    check("the new folder: the earlier run's file gone, one new", seg_files((other / "lockin_history").string()), 1, 0);
    check("  a file that is not a segment stays (1 = yes)",
          fs::exists(other / "lockin_history" / "notes.txt") ? 1.0 : 0.0, 1, 0);
    check("frames in the new folder", static_cast<double>(lkd_frames(&h)), 10, 0);

    std::printf("a folder that cannot be written\n");
    LockinDisk bad;
    bad.enabled = true;
    std::ofstream(base / "a_file") << "x";
    add(&bad, (base / "a_file").string(), 0, 10, 0x1);  // its "lockin_history" would lie inside a file
    check("an error is said (1 = yes)", bad.error.empty() ? 0.0 : 1.0, 1, 0);
    check("  no frames kept", static_cast<double>(lkd_frames(&bad)), 0, 0);
    std::printf("  (the error: %s)\n", bad.error.c_str());

    lkd_clear(&h);
    std::error_code ec;
    fs::remove_all(base, ec);
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed == 0 ? 0 : 1;
}
