"""The Impedance page's Save spot CSV from the lock-in history on disk (plan Section 57, the user's choices): the
gateway reads demodulator 7's ratio U2/U1 frame by frame from the lock-in's recording (lkd_each_frame), corrects it
with the calibration in force and at the spot frequency now set, outside the gateway's lock, and writes the rows as it
reads them (route /impedance/spot.csv; HEAD answers whether there are frames of it). The page gets a Start saving /
Stop saving button driving the lock-in's recording, and saves its own readings of the last hour when the recording
holds none. Run once from the repository's root; refuses if an anchor is missing."""

import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")


def patch(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(a)} times: {a[:70]!r}")
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("patched", rel)


patch("gateway/src/lockin_disk.h", [
    ("""bool lkd_write_rows(const LockinDiskView& v, const std::vector<int>& columns, const std::vector<LockinDiskCal>& cal,""",
     """// Each frame within the length kept at which demodulator `demod` (0-based) has a value, in order: its index and its X
// and Y. fn returns false to stop. False if a file could not be read or fn stopped (plan Section 57: the Impedance
// spot CSV).
bool lkd_each_frame(const LockinDiskView& v, int demod, const std::function<bool(int64_t, float, float)>& fn);
bool lkd_write_rows(const LockinDiskView& v, const std::vector<int>& columns, const std::vector<LockinDiskCal>& cal,"""),
])

patch("gateway/src/lockin_disk.cpp", [
    ("""bool lkd_write_rows(const LockinDiskView& v, const std::vector<int>& columns, const std::vector<LockinDiskCal>& cal,
                    bool f32, const std::function<bool(const std::string&)>& sink) {""",
     """bool lkd_each_frame(const LockinDiskView& v, int demod, const std::function<bool(int64_t, float, float)>& fn) {
    if (demod < 0 || demod >= kLockinDiskDemods) return false;
    const uint32_t bit = 1u << demod;
    return each_block(v, [&](const BlockHeader& hd, const float* vals) {
        if (!(hd.mask & bit)) return true;  // a block without values for it
        const uint32_t at = 2 * bits(hd.mask & (bit - 1));
        for (uint32_t i = 0; i < hd.frames; ++i) {
            const int64_t idx = hd.first + static_cast<int64_t>(i) * hd.step;
            if (idx < v.cutoff) continue;
            const float* fr = vals + static_cast<size_t>(i) * hd.per_frame;
            if (!std::isfinite(fr[at]) || !std::isfinite(fr[at + 1])) continue;
            if (!fn(idx, fr[at], fr[at + 1])) return false;
        }
        return true;
    });
}

bool lkd_write_rows(const LockinDiskView& v, const std::vector<int>& columns, const std::vector<LockinDiskCal>& cal,
                    bool f32, const std::function<bool(const std::string&)>& sink) {"""),
])

patch("gateway/src/files.h", [
    ("""void files_lockin_history_record(bool on);""",
     """void files_lockin_history_record(bool on);
// The lock-in history on disk for another export (plan Section 57, the Impedance spot CSV): a view of its files, false
// when it holds none; seconds gets the length kept. Both with the gateway's lock held; release the view when done.
struct LockinDiskView;
bool files_lockin_disk_view(LockinDiskView* v, double* seconds);
void files_lockin_disk_release();"""),
])

patch("gateway/src/files.cpp", [
    ("""void files_lockin_history_record(bool on) { lkd_set_recording(&g_lockin_disk, on); }""",
     """void files_lockin_history_record(bool on) { lkd_set_recording(&g_lockin_disk, on); }

bool files_lockin_disk_view(LockinDiskView* v, double* seconds) {
    if (!lkd_view(&g_lockin_disk, v)) return false;
    if (seconds != nullptr) *seconds = g_lockin_disk.seconds;
    return true;
}

void files_lockin_disk_release() { lkd_release(&g_lockin_disk); }"""),
])

patch("gateway/src/impedance.cpp", [
    ("""#include "civetweb.h"
#include "gw.h"
#include "impedance_calc.h\"""",
     """#include "civetweb.h"
#include "files.h"
#include "gw.h"
#include "impedance_calc.h"
#include "lockin_disk.h\""""),
    ("""static int r_csv(mg_connection* c, void*) { return r_result(c, true); }""",
     """// Save spot CSV from the lock-in history on disk (framework_plan.md, Section 57; the user's choices): demodulator 7's
// ratio U2/U1 frame by frame, corrected with the calibration in force and at the spot frequency now set, outside the
// gateway's lock, written as it is read. HEAD answers 200 or 404 only; 404 when the recording holds no frames of it,
// and the page then saves its own readings of the last hour.
static int r_spot_csv(mg_connection* c, void*) {
    const mg_request_info* ri = mg_get_request_info(c);
    const bool head_only = ri != nullptr && ri->request_method != nullptr && std::strcmp(ri->request_method, "HEAD") == 0;
    LockinDiskView view;
    double kept_s = 0.0;
    ImpStep st[IMP_STEPS];
    bool use[IMP_STEPS] = {};
    bool series = true, pchip = false;
    ImpElement r_spec, std_spec;
    std::string input_type, mode, set_name, used_text;
    double f = 0.0;
    gw_lock();
    const bool have = files_lockin_disk_view(&view, &kept_s);
    if (have) {  // the correction's inputs, copied: the rows are computed without the lock
        const std::vector<std::string> used = used_steps();
        for (int s = 0; s < IMP_STEPS; ++s)
            if (std::find(used.begin(), used.end(), kImpSteps[s]) != used.end()) {
                st[s].f = g_steps[s].f;
                st[s].h = g_steps[s].h;
                use[s] = true;
            }
        for (const std::string& u : used) used_text += (used_text.empty() ? "" : " ") + u;
        series = is_series();
        pchip = g_cfg.interp == "pchip";
        r_spec = g_cfg.r;
        std_spec = g_cfg.std_;
        input_type = g_cfg.input_type;
        mode = g_cfg.mode;
        set_name = g_cfg.set_name;
        f = g_cfg.spot_hz;
    }
    gw_unlock();
    const auto release = [] {
        gw_lock();
        files_lockin_disk_release();
        gw_unlock();
    };
    if (!have) {
        http_send(c, 404, "text/plain; charset=utf-8", "No lock-in history on disk.");
        return 404;
    }
    LockinDiskScan scan;
    if (!lkd_scan(view, &scan) || !scan.has[kSpotDemods[0]] || !(f > 0.0)) {
        release();
        http_send(c, 404, "text/plain; charset=utf-8", "No spot readings in the lock-in history.");
        return 404;
    }
    const std::string stamp = local_time(now_s(), "%Y%m%d-%H%M%S");
    mg_printf(c, "HTTP/1.1 200 OK\\r\\nContent-Type: text/csv; charset=utf-8\\r\\nContent-Disposition: attachment; "
                 "filename=\\"impedance-spot-%s.csv\\"\\r\\nConnection: close\\r\\n\\r\\n", stamp.c_str());
    if (head_only) {
        release();
        return 200;
    }
    const auto g = [](double x) {
        if (!std::isfinite(x)) return std::string();
        char b[32];
        std::snprintf(b, sizeof(b), "%.10g", x);
        return std::string(b);
    };
    std::string out = "# impedance spot readings from the lock-in history on disk (framework_plan.md, Section 57): "
                      "demodulator 7's ratio U2/U1, frame by frame, corrected with the calibration in force at the "
                      "download\\r\\n# mode " + mode + "; R " + g(r_spec.ohm) + " ohm; steps used: " +
                      (used_text.empty() ? "none" : used_text) + "; calibration set: " +
                      (set_name.empty() ? "(not saved)" : set_name) + "; frequency: the spot frequency set now, " +
                      g(f) + " Hz; the history keeps " + g(kept_s) + " s; the time is the history's (time_s)\\r\\n" +
                      "# no settled, overload, mean or flags columns: the recording holds the ratio only\\r\\n" +
                      "time_s,frequency_hz,z_re,z_im";
    for (int k = 0; k < IMP_REP_COUNT; ++k) out += std::string(",") + kImpRepNames[k];
    out += "\\r\\n";
    const ImpStep* steps[IMP_STEPS];
    for (int s = 0; s < IMP_STEPS; ++s) steps[s] = use[s] ? &st[s] : nullptr;
    std::vector<int64_t> idx;
    CVec h;
    bool sent = true;
    // corrected and written 8192 frames at a time
    const auto flush_rows = [&]() {
        if (idx.empty()) return sent;
        const RVec fv(idx.size(), f);
        const ImpResult res = imp_correct(series, fv, h, steps, r_spec, std_spec, input_type, pchip);
        const ImpRep rep = imp_representations(fv, res.z);
        for (size_t i = 0; i < idx.size(); ++i) {
            out += g(static_cast<double>(idx[i]) / view.per_s) + "," + g(f) + "," + g(res.z[i].re) + "," +
                   g(res.z[i].im);
            for (int k = 0; k < IMP_REP_COUNT; ++k) out += "," + g(rep.v[k][i]);
            out += "\\r\\n";
        }
        idx.clear();
        h.clear();
        sent = mg_write(c, out.data(), out.size()) == static_cast<int>(out.size());  // false: the client went away
        out.clear();
        return sent;
    };
    lkd_each_frame(view, kSpotDemods[0], [&](int64_t i, float x, float y) {
        idx.push_back(i);
        h.push_back(cx(static_cast<double>(x), static_cast<double>(y)));
        return idx.size() < 8192 || flush_rows();
    });
    flush_rows();
    release();
    return 200;
}

static int r_csv(mg_connection* c, void*) { return r_result(c, true); }"""),
    ("""    server_route("/impedance/ts.csv$", r_ts_csv);""",
     """    server_route("/impedance/ts.csv$", r_ts_csv);
    server_route("/impedance/spot.csv$", r_spot_csv);  // Save spot CSV from the lock-in history (plan Section 57)"""),
])

# ---- the page -----------------------------------------------------------------------------------------------------
patch("frontend/web/impedance.html", [
    ("""                <button id="imp-spot-csv" type="button" title="Every spot reading kept (up to the last hour) with every quantity, against time">Save spot CSV</button>""",
     """                <button id="imp-spot-rec" type="button" disabled aria-pressed="false" title="Saves the lock-in's frames to the data folder, the same recording as the Lock-in page's Start saving; off when the gateway starts">Start saving</button>
                <button id="imp-spot-csv" type="button" title="From the lock-in's recording when it holds spot readings: every frame, the latest values, the calibration in force now. Otherwise every reading of the last hour kept on this page, with every quantity">Save spot CSV</button>"""),
])

patch("frontend/web/impedance.css", [
    ("""#imp-spot-table, #imp-cursor-table { font-family: var(--mono); }""",
     """#imp-spot-rec { min-width: 8em; }  /* one width for Start saving and Stop saving (plan Section 57) */
#imp-spot-table, #imp-cursor-table { font-family: var(--mono); }"""),
])

patch("frontend/web/impedance.js", [
    ("""function showState() {
    const ins = deviceState?.input, outs = deviceState?.output;""",
     """// The lock-in's recording, driven from here too (plan Section 57): the button follows the state's
// lockin.history_recording, and stays disabled with a gateway that keeps no history on disk.
let spotRecShown = null;
function showSpotRecording() {
    const rec = deviceState?.lockin?.history_recording;
    const b = $("spot-rec");
    if (b.disabled !== (rec === undefined)) b.disabled = rec === undefined;
    if (spotRecShown !== rec) {
        spotRecShown = rec;
        b.textContent = rec ? "Stop saving" : "Start saving";
        b.setAttribute("aria-pressed", rec ? "true" : "false");
    }
}

function showState() {
    showSpotRecording();
    const ins = deviceState?.input, outs = deviceState?.output;"""),
    ("""// The spot readings kept, as CSV: the time, the frequency, the state, every quantity of Eq. (27) from the latest ratio
// and from its mean over the statistics window, the spread of |Z| and the flags.
$("spot-csv").addEventListener("click", () => {
    if (!strip.length) return;""",
     """$("spot-rec").addEventListener("click", () => {  // Start saving / Stop saving: the lock-in's recording (plan Section 57)
    const rec = deviceState?.lockin?.history_recording;
    if (rec === undefined) return;
    send({type: "lockin", history_record: !rec});
});
// Save spot CSV: from the lock-in's recording when it holds spot readings (the gateway reads, corrects and writes it as
// it goes, plan Section 57); otherwise the readings this page kept, as below.
$("spot-csv").addEventListener("click", async () => {
    if (deviceState?.lockin?.history_kept) {
        let ok = false;
        try {
            ok = (await fetch("/impedance/spot.csv", {method: "HEAD"})).ok;
        } catch (e) {
            ok = false;
        }
        if (ok) {
            const a = document.createElement("a");
            a.href = "/impedance/spot.csv";
            a.download = "";
            a.click();
            return;
        }
    }
    saveStripCsv();
});
// The spot readings this page kept, as CSV: the time, the frequency, the state, every quantity of Eq. (27) from the
// latest ratio and from its mean over the statistics window, the spread of |Z| and the flags.
function saveStripCsv() {
    if (!strip.length) return;"""),
    ("""    a.download = "impedance-spot-" + new Date(strip[0][0] * 1000).toISOString().replace(/[:.]/g, "-").slice(0, 19) + ".csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
});""",
     """    a.download = "impedance-spot-" + new Date(strip[0][0] * 1000).toISOString().replace(/[:.]/g, "-").slice(0, 19) + ".csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}"""),
])
