"""Adds to gateway/checks/files_check.cpp the checks of the Impedance page's Save spot CSV from the lock-in history on
disk (plan Section 57): with no frames of demodulator 7 the route answers 404 (HEAD and GET); with 50 frames of it at
100 Sa/s, among which 10 without a value and with another demodulator beside it, HEAD answers 200 and GET gives a
header and 40 rows, the time as the index over the rate, the spot frequency set now, and Z and |Z| as imp_correct
computes them for the ratio with the defaults (series, R 100 ohm, line input, no calibration steps). Run once from the
repository's root."""

from pathlib import Path

p = Path("gateway/checks/files_check.cpp")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")

inc_a = '#include "gw.h"\n'
inc_b = '#include "gw.h"\n#include "impedance_calc.h"\n'
assert s.count(inc_a) == 1
s = s.replace(inc_a, inc_b)

fn_anchor = "// ---- 7. the Meters trend's log on disk (meters_log.h; plan Section 55) -----------------------------------------------\n"
assert s.count(fn_anchor) == 1
fn = r'''// ---- 6b. the Impedance page's Save spot CSV from the history on disk (plan Section 57) --------------------------------

// The route /impedance/spot.csv reads demodulator 7's ratio U2/U1 (channels 12 and 13 of the lock-in stream) from the
// history on disk and writes Z and Eq. (27)'s quantities, corrected as the Impedance page's settings say (here its
// defaults: series, R 100 ohm, line input, no calibration steps, the spot frequency 1000 Hz).
static void check_spot_csv(int port) {
    gw_lock();
    files_lockin_history_clear();
    files_lockin_disk_enable(true);
    files_lockin_history_record(true);
    files_lockin_history_seconds(36000.0);
    std::vector<float> other(20 * 16, NAN);  // demodulator 2 only: no spot readings
    for (int k = 0; k < 20; ++k) other[static_cast<size_t>(k) * 16 + 2] = 0.1f, other[static_cast<size_t>(k) * 16 + 3] = 0.2f;
    files_lockin_history_add(1000, 1, 100.0, 0.0, other.data(), 20, 16);
    gw_unlock();
    check_int("spot CSV with no frames of demodulator 7: HEAD status", http(port, "HEAD", "/impedance/spot.csv").status, 404);
    check_int("spot CSV with no frames of demodulator 7: GET status", http(port, "GET", "/impedance/spot.csv").status, 404);

    // 50 frames at 100 Sa/s from index 2000: demodulator 7 a ratio of 0.5 + 0.1 j, without a value at frames 20 to 29;
    // demodulator 2 beside it
    std::vector<float> frames(50 * 16, NAN);
    for (int k = 0; k < 50; ++k) {
        frames[static_cast<size_t>(k) * 16 + 2] = 0.3f;
        frames[static_cast<size_t>(k) * 16 + 3] = 0.4f;
        if (k >= 20 && k < 30) continue;
        frames[static_cast<size_t>(k) * 16 + 12] = 0.5f;
        frames[static_cast<size_t>(k) * 16 + 13] = 0.1f;
    }
    gw_lock();
    files_lockin_history_clear();
    files_lockin_history_record(true);
    files_lockin_history_add(2000, 1, 100.0, 0.0, frames.data(), 50, 16);
    gw_unlock();
    check_int("spot CSV from disk: HEAD status", http(port, "HEAD", "/impedance/spot.csv").status, 200);
    const Reply r = http(port, "GET", "/impedance/spot.csv");
    check_int("spot CSV from disk: GET status", r.status, 200);
    check_int("spot CSV from disk: file name",
              r.attachment.starts_with("attachment; filename=\"impedance-spot-") && r.attachment.ends_with(".csv\"") ? 1 : 0, 1);
    check_int("spot CSV from disk: says where it comes from (1 = yes)",
              r.body.find("from the lock-in history on disk") != std::string::npos ? 1 : 0, 1);
    const std::vector<std::string> rows = csv_rows(r.body);
    check_int("spot CSV from disk: header and 40 rows (10 frames without a value left out)",
              static_cast<int64_t>(rows.size()), 41);
    if (rows.size() == 41) {
        check_text("spot CSV from disk: columns", rows[0],
                   "time_s,frequency_hz,z_re,z_im,abs,phase_deg,rs,xs,cs,ls,gp,bp,cp,lp,rp,q,d");
        // the reference: imp_correct and imp_representations for the same ratio with the defaults
        const ImpStep* none[IMP_STEPS] = {};
        const ImpElement r100{100.0, "none", 0.0, 0.0};
        const ImpResult ref = imp_correct(true, RVec{1000.0}, CVec{cx(0.5f, 0.1f)}, none, r100, r100, "line", false);
        const ImpRep rep = imp_representations(RVec{1000.0}, ref.z);
        const auto field = [](const std::string& row, int k) {
            size_t at = 0;
            for (int i = 0; i < k; ++i) at = row.find(',', at) + 1;
            return std::atof(row.substr(at, row.find(',', at) - at).c_str());
        };
        check_num("spot CSV from disk: first row's time (s), index 2000 at 100 Sa/s", field(rows[1], 0), 20.0, 1e-9);
        check_num("spot CSV from disk: the row after the gap, index 2030 (s)", field(rows[21], 0), 20.3, 1e-9);
        check_num("spot CSV from disk: the spot frequency set now (Hz)", field(rows[1], 1), 1000.0, 0.0);
        check_num("spot CSV from disk: Re Z (ohm) as imp_correct gives it", field(rows[1], 2), ref.z[0].re,
                  1e-9 * std::fabs(ref.z[0].re));
        check_num("spot CSV from disk: Im Z (ohm)", field(rows[1], 3), ref.z[0].im, 1e-9 * std::fabs(ref.z[0].im));
        check_num("spot CSV from disk: |Z| (ohm), Eq. (27)", field(rows[40], 4), rep.v[0][0], 1e-9 * rep.v[0][0]);
    } else {
        std::printf("  the download began: %s\n", r.body.substr(0, 400).c_str());
    }
    gw_lock();
    files_lockin_history_clear();
    files_lockin_history_record(false);
    files_lockin_disk_enable(false);
    gw_unlock();
}

'''
s = s.replace(fn_anchor, fn + fn_anchor)
call_a = "    check_disk_csv(port, data);\n"
assert s.count(call_a) == 1
s = s.replace(call_a, call_a + "    check_spot_csv(port);\n")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("patched", p)
