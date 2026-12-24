// Checks of the lock-in history on disk (src/lockin_disk.h; framework_plan.md, Section 54), in a temporary folder:
// the CSV rows written back from the segment files, a demodulator without values as empty cells, the blocks gathered
// and written, the length kept by whole segments (both ends of the length included, as the memory history's
// download), a fall of the output rate by capture index kept as in the memory history, the history started again by
// an index going back, another index rate, another rate by the lock-in frame's index, Clear and a new data folder, the
// files of an earlier run removed, deletions deferred while a view is out, nothing written while it is off, and two
// instances in one data folder, each with its own files (Section 148). Each check prints value, reference, error and
// tolerance.
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "calexport.h"
#include "files_data.h"  // repr_float, Trace, trace_csv
#include "instance.h"    // gw_set_instance: two instances in one data folder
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

// The stream's frames: 16 channels; channel c of the frame at index idx holds c + idx / 1e5 for the demodulators in
// `on` (bit j: channels 2j, 2j + 1), NaN for the others, as the engine sends a demodulator that is off.
static float value_of(int c, int64_t idx) { return static_cast<float>(c + static_cast<double>(idx) / 1e5); }
static std::vector<float> frames_of(int64_t first, int64_t step, uint64_t n, uint32_t on) {
    std::vector<float> v(n * 16);
    for (uint64_t i = 0; i < n; ++i)
        for (int c = 0; c < 16; ++c)
            v[i * 16 + c] = (on & (1u << (c / 2))) ? value_of(c, first + static_cast<int64_t>(i) * step) : NAN;
    return v;
}
static void add(LockinDisk* h, const std::string& folder, int64_t first, uint64_t n, uint32_t on, double rate = 100.0,
                int64_t step = 1, double index_rate = 0.0) {
    const auto v = frames_of(first, step, n, on);
    lkd_add(h, folder, first, step, rate, index_rate, v.data(), n, 16);
}
static std::vector<std::string> rows(LockinDisk* h, const std::vector<int>& cols, LockinDiskScan* scan = nullptr) {
    LockinDiskView v;
    std::vector<std::string> out;
    if (!lkd_view(h, &v)) return out;
    if (scan != nullptr) lkd_scan(v, scan);
    std::string all;
    lkd_write_rows(v, cols, {}, {}, true, [&](const std::string& s) { all += s; return true; });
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
static std::string expect_row(int64_t idx, double per_s, const std::vector<int>& cols, uint32_t on) {
    std::string s = repr_float(static_cast<double>(idx) / per_s);
    for (int j : cols) {
        s += ',';
        if (on & (1u << j)) s += repr_float32(value_of(2 * j, idx));
        s += ',';
        if (on & (1u << j)) s += repr_float32(value_of(2 * j + 1, idx));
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
    LockinDiskView v;
    check("a view while off (1 = taken)", lkd_view(&h, &v) ? 1 : 0, 0, 0);
    check("files while off", seg_files(dir), 0, 0);
    check("frames while off", static_cast<double>(lkd_frames(&h)), 0, 0);

    std::printf("saving off at the start: the disk on, nothing written until Start saving (plan Section 56)\n");
    h.enabled = true;
    add(&h, folder, 0, 10, 0x5);
    check("frames while not saving", static_cast<double>(lkd_frames(&h)), 0, 0);
    check("  files while not saving", seg_files(dir), 0, 0);
    lkd_set_recording(&h, true);

    std::printf("rows, and a demodulator without values\n");
    add(&h, folder, 1000, 50, 0x5);  // demodulators 1 and 3
    add(&h, folder, 1050, 30, 0x1);  // demodulator 1 only: the same block, NaN for demodulator 3
    check("frames kept, gathered and not yet written", static_cast<double>(lkd_frames(&h)), 80, 0);
    check("  files before a view", seg_files(dir), 0, 0);
    const std::vector<int> cols = {0, 2};
    LockinDiskScan scan;
    auto r = rows(&h, cols, &scan);
    check("bytes after the view wrote the block: 48 + 80 x 4 x 4", static_cast<double>(lkd_bytes(&h)), 48 + 80 * 16, 0);
    check("rows", static_cast<double>(r.size()), 80, 0);
    check_text("first row (index 1000, demodulators 1 and 3)", r.empty() ? "" : r[0], expect_row(1000, 100.0, cols, 0x5));
    check_text("row 50 (index 1050, demodulator 3 without values: its cells empty)", r.size() > 50 ? r[50] : "",
               expect_row(1050, 100.0, cols, 0x1));
    check("the scan: frames", static_cast<double>(scan.frames), 80, 0);
    check("the scan: first and last index", static_cast<double>(scan.first * 10000 + scan.last), 1000 * 10000 + 1079, 0);
    check("the scan: demodulators with values, 1 and 3 (bits)",
          (scan.has[0] ? 1 : 0) + (scan.has[1] ? 2 : 0) + (scan.has[2] ? 4 : 0), 5, 0);
    check("the scan: demodulator 3 from index 1000 to 1049", static_cast<double>(scan.first_at[2] * 10000 + scan.last_at[2]),
          1000 * 10000 + 1049, 0);
    add(&h, folder, 1080, 20, 0x3);  // demodulator 2 too: not in the block being gathered, so a block of its own
    r = rows(&h, {0, 1});
    check("a new demodulator: bytes of the second block, 48 + 20 x 4 x 4", static_cast<double>(lkd_bytes(&h)),
          48 + 80 * 16 + 48 + 20 * 16, 0);
    check_text("  row 80 (index 1080, demodulators 1 and 2)", r.size() > 80 ? r[80] : "",
               expect_row(1080, 100.0, {0, 1}, 0x3));
    check_text("  row 79 (index 1079, demodulator 2 empty)", r.size() > 79 ? r[79] : "",
               expect_row(1079, 100.0, {0, 1}, 0x1));

    std::printf("the rows from disk are the memory trace's rows, without and with a calibration factor\n");
    for (int calibrated = 0; calibrated < 2; ++calibrated) {
        // the memory trace of the same 100 frames (index 1000.., demodulators 1 and 3), annotated as files_traces does
        Trace t = trace_new(TRACE_TIME);
        t.has_x = true;
        t.float32 = true;
        t.columns = {"X1", "Y1", "X3", "Y3"};
        t.values.assign(4, {});
        for (int i = 0; i < 100; ++i) {
            const int64_t idx = 1000 + i;
            t.x.push_back(static_cast<double>(idx) / 100.0);
            const uint32_t on = i < 50 ? 0x5 : 0x1;
            for (int c = 0; c < 4; ++c) {
                const int ch = c < 2 ? c : c + 2;  // X1 Y1 X3 Y3 are channels 0, 1, 4, 5
                t.values[c].push_back((on & (1u << (ch / 2))) ? static_cast<double>(value_of(ch, idx)) : NAN);
            }
        }
        CalExportSource cal{};
        cal.f_cal_hz = 1000.0;
        cal.demods.assign(8, CalExportFactor{false, 0.0, 0.0});
        if (calibrated) {
            cal.inputs.push_back({0, 1.5, NAN});  // a calibrated input, without which nothing is converted
            cal.demods[0] = {true, 2.5, -0.75};   // demodulator 1 only
        }
        calexport_annotate(cal, "lockin_stream", &t);
        std::string mem, error;
        trace_csv(t, &mem, &error);
        std::vector<std::string> mem_rows;
        {
            std::istringstream in(mem);
            bool header = false;
            for (std::string line; std::getline(in, line);) {
                if (line.empty() || line[0] == '#') continue;
                if (!header) { header = true; continue; }
                mem_rows.push_back(line);
            }
        }
        std::vector<LockinDiskCal> factors(2);
        if (calibrated) factors[0] = {true, 2.5, -0.75};
        LockinDiskView vw;
        std::vector<std::string> disk_rows;
        if (lkd_view(&h, &vw)) {
            std::string all;
            lkd_write_rows(vw, {0, 2}, {}, factors, t.float32, [&](const std::string& s) { all += s; return true; });
            lkd_release(&h);
            std::istringstream in(all);
            for (std::string line; std::getline(in, line);) disk_rows.push_back(line);
        }
        const std::string what = calibrated ? "with demodulator 1's factor" : "without a calibration";
        check(what + ": the trace stays 32-bit (1 = yes)", t.float32 ? 1 : 0, calibrated ? 0 : 1, 0);
        check(what + ": rows", static_cast<double>(disk_rows.size()), static_cast<double>(mem_rows.size()), 0);
        disk_rows.resize(std::min(disk_rows.size(), mem_rows.size()));
        mem_rows.resize(disk_rows.size());
        check(what + ": every row equal (1 = yes)", disk_rows == mem_rows && !disk_rows.empty() ? 1 : 0, 1, 0);
        if (!disk_rows.empty()) check_text(what + ": row 0", disk_rows[0], mem_rows[0]);
        if (disk_rows.size() > 60) check_text(what + ": row 60 (demodulator 3 off)", disk_rows[60], mem_rows[60]);
    }

    std::printf("Clear while a view is out: the files wait for its release\n");
    lkd_view(&h, &v);
    lkd_clear(&h);
    check("after Clear: frames", static_cast<double>(lkd_frames(&h)), 0, 0);
    check("after Clear, the view out: its file still there", seg_files(dir), 1, 0);
    lkd_release(&h);
    check("after the release: no file", seg_files(dir), 0, 0);

    std::printf("the length kept: 10 s at 100 frames/s, blocks and segments of 1 s\n");
    lkd_set_seconds(&h, 10.0);
    for (int64_t i = 0; i < 3000; i += 50) add(&h, folder, i, 50, 0x1);
    // a block is written once it spans 1 s: three batches of 50, 150 frames, each in a segment of its own since the
    // next block begins 1.5 s after the segment; the newest is index 2999, the length reaches back to 1999, and the
    // segments of indices 150k to 150k + 149 that end before it (k up to 12) are gone: k = 13 to 19 stay
    check("frames kept: 10 s x 100 and the frame at either end", static_cast<double>(lkd_frames(&h)), 1001, 0);
    check("segment files: k = 13 to 19", seg_files(dir), 7, 0);
    r = rows(&h, {0});
    check("rows written", static_cast<double>(r.size()), 1001, 0);
    check_text("the oldest row: index 1999", r.empty() ? "" : r[0], expect_row(1999, 100.0, {0}, 0x1));

    std::printf("by capture index: the output rate rises and falls, the history goes on\n");
    lkd_clear(&h);
    lkd_set_seconds(&h, 36000.0);
    add(&h, folder, 0, 200, 0x1, 100.0, 480, 48000.0);
    add(&h, folder, 200 * 480, 100, 0x1, 200.0, 240, 48000.0);
    add(&h, folder, 200 * 480 + 100 * 240, 10, 0x1, 100.0, 480, 48000.0);
    check("frames kept across both changes", static_cast<double>(lkd_frames(&h)), 310, 0);
    r = rows(&h, {0}, &scan);
    check("rows", static_cast<double>(r.size()), 310, 0);
    check_text("row 200, the first at 200 Sa/s: 2.0 s", r.size() > 200 ? r[200] : "", expect_row(96000, 48000.0, {0}, 0x1));
    check_text("row 300, the first at 100 Sa/s again: 2.5 s", r.size() > 300 ? r[300] : "",
               expect_row(120000, 48000.0, {0}, 0x1));
    check("the scan: the last index, 120000 + 9 x 480", static_cast<double>(scan.last), 120000 + 9 * 480, 0);

    std::printf("started again: an index going back, another index rate, another rate by the frame's index\n");
    add(&h, folder, 1000, 20, 0x1, 100.0, 480, 48000.0);
    check("an index below the end (a new capture): only its frames", static_cast<double>(lkd_frames(&h)), 20, 0);
    add(&h, folder, 1000000, 5, 0x1, 100.0, 441, 44100.0);
    check("another index rate: only its frames", static_cast<double>(lkd_frames(&h)), 5, 0);
    add(&h, folder, 0, 30, 0x1, 100.0);
    check("by the frame's index after capture time: only its frames", static_cast<double>(lkd_frames(&h)), 30, 0);
    add(&h, folder, 30, 20, 0x1, 50.0);
    check("by the frame's index, another rate: only its frames", static_cast<double>(lkd_frames(&h)), 20, 0);
    rows(&h, {0});
    check("  its files", seg_files(dir), 1, 0);

    std::printf("Stop saving keeps the recording; Start saving continues it, with a gap\n");
    lkd_clear(&h);
    lkd_set_seconds(&h, 36000.0);
    add(&h, folder, 0, 100, 0x1);
    lkd_set_recording(&h, false);
    check("after Stop saving: the block gathered is written (files)", seg_files(dir), 1, 0);
    check("  the frames kept for Save CSV", static_cast<double>(lkd_frames(&h)), 100, 0);
    add(&h, folder, 100, 100, 0x1);
    check("  frames that come while not saving are not written", static_cast<double>(lkd_frames(&h)), 100, 0);
    lkd_set_recording(&h, true);
    add(&h, folder, 200, 100, 0x1);
    check("after Start saving: appended to the recording", static_cast<double>(lkd_frames(&h)), 200, 0);
    r = rows(&h, {0});
    check_text("  the last row before the gap: index 99", r.size() > 99 ? r[99] : "", expect_row(99, 100.0, {0}, 0x1));
    check_text("  the first row after it: index 200, a gap of 1 s", r.size() > 100 ? r[100] : "",
               expect_row(200, 100.0, {0}, 0x1));

    std::printf("another data folder; the files of an earlier run\n");
    const fs::path other = base / "other";
    fs::create_directories(other / "lockin_history");
    std::ofstream(other / "lockin_history" / "seg-99.lkh") << "an earlier run";
    std::ofstream(other / "lockin_history" / "notes.txt") << "not ours";
    add(&h, other.string(), 200, 10, 0x1, 50.0);
    check("the old folder's files deleted", seg_files(dir), 0, 0);
    rows(&h, {0});
    check("the new folder: the earlier run's file gone, one new", seg_files((other / "lockin_history").string()), 1, 0);
    check("  a file that is not a segment stays (1 = yes)",
          fs::exists(other / "lockin_history" / "notes.txt") ? 1.0 : 0.0, 1, 0);
    check("frames in the new folder", static_cast<double>(lkd_frames(&h)), 10, 0);

    std::printf("a folder that cannot be written\n");
    LockinDisk bad;
    bad.enabled = true;
    bad.recording = true;
    std::ofstream(base / "a_file") << "x";
    add(&bad, (base / "a_file").string(), 0, 10, 0x1);  // its "lockin_history" would lie inside a file
    check("a view when the block cannot be written (1 = taken)", lkd_view(&bad, &v) ? 1 : 0, 0, 0);
    check("an error is said (1 = yes)", bad.error.empty() ? 0.0 : 1.0, 1, 0);
    check("  no frames kept", static_cast<double>(lkd_frames(&bad)), 0, 0);
    std::printf("  (the error: %s)\n", bad.error.c_str());

    // The PLLs' columns (framework_plan.md, Section 92): 24-channel frames as the engine writes them, demodulator 1 on,
    // PLL 1 on (its frequency 12 kHz plus a drift, as two 32-bit parts, locked, a phase error of 0.002 rad) and PLL 2
    // off (NaN). The block holds 2 + 4 values a frame; the row gives X1, Y1, then the frequency as the sum of its two
    // parts in full, the lock and the phase error.
    std::printf("the PLLs' columns: the frequency in full from its two parts, the lock, the phase error\n");
    {
        const std::string pfolder = (base / "pll").string(), pdir = (base / "pll" / "lockin_history").string();
        LockinDisk p;
        p.enabled = true;
        lkd_set_recording(&p, true);
        const uint64_t n = 20;
        const int64_t first = 7000;
        std::vector<float> pf(n * 24, NAN);
        std::vector<double> f(n);
        for (uint64_t i = 0; i < n; ++i) {
            const int64_t idx = first + static_cast<int64_t>(i);
            pf[i * 24] = value_of(0, idx);
            pf[i * 24 + 1] = value_of(1, idx);
            f[i] = 12000.0001234 + 1e-6 * static_cast<double>(i);
            const float hi = static_cast<float>(f[i]);
            pf[i * 24 + 16] = hi;
            pf[i * 24 + 17] = static_cast<float>(f[i] - static_cast<double>(hi));
            pf[i * 24 + 18] = 1.0f;
            pf[i * 24 + 19] = 0.002f;
        }
        lkd_add(&p, pfolder, first, 1, 100.0, 0.0, pf.data(), n, 24);
        LockinDiskView pv;
        LockinDiskScan ps;
        check("a view (1 = taken)", lkd_view(&p, &pv) ? 1 : 0, 1, 0);
        lkd_scan(pv, &ps);
        check("  PLL 1 has values (1 = yes)", ps.pll_has[0] ? 1 : 0, 1, 0);
        check("  PLL 2, off, has none (0 = none)", ps.pll_has[1] ? 1 : 0, 0, 0);
        check("  PLL 1's first index", static_cast<double>(ps.pll_first_at[0]), static_cast<double>(first), 0);
        check("  the file's bytes: one header and 20 frames of 2 + 4 values", static_cast<double>(pv.bytes[0]),
              48 + 20 * 6 * 4, 0);
        std::string all;
        lkd_write_rows(pv, {0}, {0, 1}, {}, true, [&](const std::string& s) { all += s; return true; });
        lkd_release(&p);
        std::istringstream in(all);
        std::vector<std::string> lines;
        for (std::string line; std::getline(in, line);) lines.push_back(line);
        check("  rows", static_cast<double>(lines.size()), static_cast<double>(n), 0);
        if (lines.size() == n) {
            const float hi = static_cast<float>(f[5]);
            const double sum = static_cast<double>(hi) + static_cast<double>(static_cast<float>(f[5] - hi));
            const std::string want = repr_float(static_cast<double>(first + 5) / 100.0) + "," +
                                     repr_float32(value_of(0, first + 5)) + "," + repr_float32(value_of(1, first + 5)) +
                                     "," + repr_float(sum) + ",1.0,0.002,,,";
            check_text("  the sixth row: X1, Y1, PLL 1's frequency in full, lock, phase error, PLL 2 empty", lines[5], want);
            const size_t c3 = lines[5].find(',', lines[5].find(',', lines[5].find(',') + 1) + 1);
            const double read = std::stod(lines[5].substr(c3 + 1));
            check("  the frequency read back against the true one (Hz), within 1e-9", read, f[5], 1e-9);
            std::printf("  (one 32-bit float alone: %.9f Hz, off by %.3g Hz)\n", static_cast<double>(hi),
                        static_cast<double>(hi) - f[5]);
        }
        lkd_clear(&p);
        (void)pdir;
    }

    std::printf("two instances in one data folder (framework_plan.md, Section 148): the second keeps "
                "lockin_history/2\n");
    {
        const fs::path shared = base / "shared";
        LockinDisk one, two;
        one.enabled = two.enabled = true;
        lkd_set_recording(&one, true);
        lkd_set_recording(&two, true);
        gw_set_instance(1);
        add(&one, shared.string(), 0, 10, 0x1);
        rows(&one, {0});
        const int first = seg_files((shared / "lockin_history").string());
        gw_set_instance(2);
        add(&two, shared.string(), 0, 10, 0x1);
        rows(&two, {0});
        check("instance 1 wrote one segment file", first, 1, 0);
        check("  still there after instance 2's first write", seg_files((shared / "lockin_history").string()), first,
              0);
        check("  instance 2's in lockin_history/2", seg_files((shared / "lockin_history" / "2").string()), 1, 0);
        check("  instance 1's frames", static_cast<double>(lkd_frames(&one)), 10, 0);
        check("  instance 2's frames", static_cast<double>(lkd_frames(&two)), 10, 0);
        lkd_clear(&one);
        lkd_clear(&two);
        gw_set_instance(1);
    }

    lkd_clear(&h);
    std::error_code ec;
    fs::remove_all(base, ec);
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed == 0 ? 0 : 1;
}
