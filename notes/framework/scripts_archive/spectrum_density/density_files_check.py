r"""files_check.cpp: the spectrum's Save CSV in the density view (framework_plan.md, Section 60), against the same CSV
without it: GET /api/trace/spectrum.csv?units=density gives the unit dBFS/sqrt(Hz), the info's enbw_hz (ENBW in bins
times the bin width, both from the power file's info), and every value the power file's less 10 log10(enbw_hz), -300
kept. Run once from the repository's root:

    python notes/framework/scripts_archive/spectrum_density/density_files_check.py"""
from pathlib import Path

p = Path.cwd() / "gateway/checks/files_check.cpp"
s = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")

func_anchor = "static Reply http(int port, const char* method, const std::string& path) {"
func = r"""// A CSV of a trace: its comment lines (# ...) and its rows of numbers (an empty cell as NaN), the header skipped.
struct CsvText {
    std::vector<std::string> comments;
    std::vector<std::vector<double>> rows;
};

static CsvText csv_parse(const std::string& text) {
    CsvText out;
    bool header = true;
    size_t at = 0;
    while (at < text.size()) {
        size_t end = text.find('\n', at);
        if (end == std::string::npos) end = text.size();
        std::string line = text.substr(at, end - at);
        at = end + 1;
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty()) continue;
        if (line[0] == '#') {
            out.comments.push_back(line);
            continue;
        }
        if (header) {  // the column names
            header = false;
            continue;
        }
        std::vector<double> row;
        size_t c = 0;
        while (c <= line.size()) {
            size_t e = line.find(',', c);
            if (e == std::string::npos) e = line.size();
            const std::string cell = line.substr(c, e - c);
            row.push_back(cell.empty() ? NAN : std::atof(cell.c_str()));
            c = e + 1;
        }
        out.rows.push_back(std::move(row));
    }
    return out;
}

// A number after "key": in a comment line (the info's JSON); NaN without one.
static double info_num(const CsvText& t, const std::string& key) {
    for (const std::string& l : t.comments) {
        const size_t at = l.find("\"" + key + "\": ");
        if (at != std::string::npos) return std::atof(l.c_str() + at + key.size() + 4);
    }
    return NAN;
}

// The spectrum's Save CSV in the density view (framework_plan.md, Section 60) against the power file.
static void check_spectrum_density(int port) {
    const Reply pw = http(port, "GET", "/api/trace/spectrum.csv");
    const Reply dn = http(port, "GET", "/api/trace/spectrum.csv?units=density");
    check_int("density view: spectrum.csv?units=density, HTTP status", dn.status, 200);
    if (pw.status != 200 || dn.status != 200) return;
    const CsvText a = csv_parse(pw.body), b = csv_parse(dn.body);
    const double enbw_bins = info_num(a, "enbw_bins"), dx = a.rows.size() > 1 ? a.rows[1][0] - a.rows[0][0] : NAN;
    const double enbw_hz = info_num(b, "enbw_hz");
    check_num("density view: the info's enbw_hz, ENBW in bins x the bin width (Hz)", enbw_hz, enbw_bins * dx,
              1e-9 * enbw_bins * dx);
    check_int("density view: the unit line (1 = dBFS/sqrt(Hz))",
              std::find(b.comments.begin(), b.comments.end(), "# unit: dBFS/sqrt(Hz)") != b.comments.end() ? 1 : 0, 1);
    check_int("density view: as many rows as the power file", static_cast<int64_t>(b.rows.size()),
              static_cast<int64_t>(a.rows.size()));
    double err = 0.0;
    int64_t kept = 0, values = 0;
    const double shift = -10.0 * std::log10(enbw_hz);
    for (size_t i = 0; i < a.rows.size() && i < b.rows.size(); ++i)
        for (size_t c = 1; c < a.rows[i].size() && c < b.rows[i].size(); ++c) {
            const double x = a.rows[i][c], y = b.rows[i][c];
            if (std::isnan(x)) continue;
            ++values;
            if (x <= -299.0) {
                kept += y == x ? 1 : 0;
                continue;
            }
            err = std::fmax(err, std::fabs(y - (x + shift)));
        }
    check_num("density view: every value the power file's less 10 log10(enbw_hz), largest error (dB)", err, 0.0, 1e-9);
    check_int("density view: values compared", values > 0 ? 1 : 0, 1);
    int64_t stand_ins = 0;
    for (const auto& r : a.rows)
        for (size_t c = 1; c < r.size(); ++c) stand_ins += r[c] <= -299.0 ? 1 : 0;
    check_int("density view: -300 kept where the power file has it", kept, stand_ins);
}

"""
if s.count(func_anchor) != 1:
    raise SystemExit("http helper not found once")
# after the http helper's closing brace: insert before the next top-level function that follows it
i = s.index(func_anchor)
j = s.index("\n}\n", i) + 3
s = s[:j] + "\n" + func + s[j:]

call_anchor = """        check_csvs(port, get(tr, "csv"), "default calibration");
"""
if s.count(call_anchor) != 1:
    raise SystemExit("call anchor not found once")
s = s.replace(call_anchor, call_anchor + """        check_spectrum_density(port);
""")
p.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("edited", p)
