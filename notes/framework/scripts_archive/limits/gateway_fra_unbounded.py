"""The gateway's side of the unbounded stepped sine (plan Section 57): it assembles the engine's windows into its own
table of any length, divides H1 by the 1 kHz value of the result's info, asks with the FRA status command for the
columns it lacks, and sends a large table's partial results less often. The Impedance page and the FRA page no longer
cap the points at 127. Run once from the repository's root; refuses if an anchor is missing."""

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


OLD_READ = """        g_result_number = res->number;
        FraResultInfo info = {};
        std::memcpy(&info, res->raw_header + 152, sizeof(info));
        const uint32_t nrows = res->h.channels;
        const uint32_t npts = res->h.points;
        const float* vals = res->f32();
        std::vector<std::vector<double>> rows(nrows, std::vector<double>(npts, kNaN));
        if (res->values.size() >= static_cast<size_t>(nrows) * npts * sizeof(float)) {
            for (uint32_t r = 0; r < nrows; ++r)
                for (uint32_t c = 0; c < npts; ++c) rows[r][c] = static_cast<double>(vals[r * npts + c]);
        }
        const std::vector<std::vector<double>> measured = rows;
        const bool filtered = (res->h.flags & RESF_FILTERED) != 0;
        const bool normalized = info.normalized != 0;
        // the points measured so far, while the run measures or after it was cancelled or failed (Section 13.2)
        const bool partial = (res->h.flags & RESF_PARTIAL) != 0;
"""

NEW_READ = """        g_result_number = res->number;
        FraResultInfo info = {};
        std::memcpy(&info, res->raw_header + 152, sizeof(info));
        const uint32_t nrows = res->h.channels;
        const uint32_t npts = res->h.points;
        const float* vals = res->f32();
        // The window into this run's table (Section 13.2; plan Section 57): its columns first_column .. first_column +
        // points - 1 of the `columns` the engine has so far. A window beyond the columns held leaves a gap, which the
        // next status command asks for; a result with `columns` 0 is a whole table on its own.
        const bool whole = info.columns == 0;
        if (whole || info.run_id != g_table_run || g_table.size() != nrows) {
            g_table_run = info.run_id;
            g_table.assign(nrows, {});
            g_table_have = 0;
        }
        const uint64_t first = whole ? 0 : info.first_column;
        const uint64_t columns = std::max<uint64_t>(info.columns, first + npts);
        if (first <= g_table_have && res->values.size() >= static_cast<size_t>(nrows) * npts * sizeof(float)) {
            const uint64_t end = first + npts;
            for (uint32_t r = 0; r < nrows; ++r) {
                if (g_table[r].size() < end) g_table[r].resize(end, kNaN);
                for (uint32_t c = 0; c < npts; ++c) g_table[r][first + c] = static_cast<double>(vals[r * npts + c]);
            }
            g_table_have = std::max(g_table_have, end);
        }
        const bool behind = g_table_have < columns;
        g_table_want = behind ? static_cast<int64_t>(g_table_have) + 1 : 0;
        if (behind) g_next_poll = 0.0;  // the next window at the next tick
        const bool normalized = info.normalized != 0;
        std::vector<std::vector<double>> rows(nrows);
        for (uint32_t r = 0; r < nrows; ++r)
            rows[r].assign(g_table[r].begin(), g_table[r].begin() + static_cast<std::ptrdiff_t>(g_table_have));
        // H1 travels un-normalized: divided here by the 1 kHz value in the result's info
        if (normalized && nrows >= 3) {
            for (size_t c = 0; c < rows[1].size(); ++c) {
                rows[1][c] -= info.norm_db;
                const double p = rows[2][c] - info.norm_deg;
                rows[2][c] = p - 360.0 * std::floor((p + 180.0) / 360.0);
            }
        }
        const std::vector<std::vector<double>> measured = rows;
        const bool filtered = (res->h.flags & RESF_FILTERED) != 0;
        // the points measured so far: while the run measures, after it was cancelled or failed, or while columns are
        // still missing (Section 13.2)
        const bool partial = (res->h.flags & RESF_PARTIAL) != 0 || behind;
        // A large table's partial results go out less often, about 4000 columns a second at most (a complete one
        // always): its message carries the whole table.
        const double now_s = std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
        const bool send = !partial || now_s - g_table_sent_s >= 2.5e-4 * static_cast<double>(g_table_have);
        if (send) {
        g_table_sent_s = now_s;
"""


def main():
    p = ROOT / "gateway/src/fra.cpp"
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    if s.count(OLD_READ) != 1:
        raise SystemExit("fra.cpp: the result reader not found once")
    start = s.index(OLD_READ)
    # the rest of the result block, up to the Impedance hand-over's end, goes inside `if (send) {`
    tail_anchor = """            impedance_on_fra_result(static_cast<int64_t>(info.run_id), rows, info.reference_channel,
                                    static_cast<int64_t>(info.response_channel));
    }
"""
    if s.count(tail_anchor) != 1:
        raise SystemExit("fra.cpp: the Impedance hand-over not found once")
    body_start = start + len(OLD_READ)
    body_end = s.index(tail_anchor) + len(tail_anchor) - len("    }\n")
    body = s[body_start:body_end]
    body = "".join(("    " + line if line.strip() else line) for line in body.splitlines(True))
    s = s[:start] + NEW_READ + body + "        }\n" + s[body_end:]
    pairs = [
        ("""    CmdResult reply = gw_cmd(CMD_FRA_STATUS);""",
         """    // with the first column of the stepped table this gateway lacks, + 1 (0: none; Section 13.2)
    CmdResult reply = gw_cmd(CMD_FRA_STATUS, 0, {}, {g_table_want});"""),
        ("""uint64_t g_result_number = 0;
std::string g_result_json;""",
         """uint64_t g_result_number = 0;
std::string g_result_json;
// The stepped table assembled from the engine's windows (plan Section 57): its run, kFraRows rows, the columns held
// from the first on, the status command's request (1 + the first column lacking, 0 for none) and when a partial
// result was last sent.
uint64_t g_table_run = 0;
std::vector<std::vector<double>> g_table;
uint64_t g_table_have = 0;
int64_t g_table_want = 0;
double g_table_sent_s = -1e300;

void fra_table_clear() {
    g_table_run = 0;
    g_table.clear();
    g_table_have = 0;
    g_table_want = 0;
    g_table_sent_s = -1e300;
}"""),
        ("""    g_status_json.clear();
    g_result_number = 0;
    g_result_json.clear();""",
         """    g_status_json.clear();
    g_result_number = 0;
    g_result_json.clear();
    fra_table_clear();"""),
        ("""void fra_results_closed() {
    g_result_number = 0;
    g_result_json.clear();""",
         """void fra_results_closed() {
    g_result_number = 0;
    g_result_json.clear();
    fra_table_clear();"""),
        ("""#include <cmath>
#include <cstdint>
#include <cstring>""",
         """#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>"""),
    ]
    for a, b in pairs:
        if s.count(a) != 1:
            raise SystemExit(f"fra.cpp: anchor found {s.count(a)} times: {a[:70]!r}")
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("patched gateway/src/fra.cpp")

    patch("gateway/src/impedance.cpp", [
        ("""    c.points = std::min<int64_t>(std::max<int64_t>(c.points, 2), 127);""",
         """    c.points = std::max<int64_t>(c.points, 2);  // any number above (plan Section 57)"""),
    ])
    patch("frontend/web/fra.html", [
        ("""<input id="fra-points" type="number" min="2" max="127" value="20" data-fra-step required>""",
         """<input id="fra-points" type="number" min="2" value="20" data-fra-step required>"""),
    ])
    patch("frontend/web/impedance.html", [
        ("""<input id="imp-points" type="number" min="2" max="127" value="31">""",
         """<input id="imp-points" type="number" min="2" value="31">"""),
    ])


if __name__ == "__main__":
    main()
