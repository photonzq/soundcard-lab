"""Gateway checks of the linear level axis (plan Section 96): files_check gains check_spectrum_linear (Save CSV with
?axis=linear against the dB file, the density view on the linear axis, and spectrum_csv_value one value at a time,
the signed cross row included); preset_check gains the spectrum view's two level axes. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{rel}: expected once: {old[:80]!r} (found {s.count(old)})")
        s = s.replace(old, new)
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


LINEAR = r'''

// The spectrum's Save CSV on the linear level axis (framework_plan.md, Section 96) against the dB file: every level L
// written as the rms amplitude 10^(L/20) / sqrt(2) FS, -300 as 0; the density view likewise in FS rms/sqrt(Hz); and the
// conversion of one value, the signed cross row (cross form 5) included.
static void check_spectrum_linear(int port) {
    const Reply pw = http(port, "GET", "/api/trace/spectrum.csv");
    const Reply ln = http(port, "GET", "/api/trace/spectrum.csv?axis=linear");
    const Reply dl = http(port, "GET", "/api/trace/spectrum.csv?units=density&axis=linear");
    const Reply dn = http(port, "GET", "/api/trace/spectrum.csv?units=density");
    check_int("linear axis: spectrum.csv?axis=linear, HTTP status", ln.status, 200);
    check_int("linear axis, density view: HTTP status", dl.status, 200);
    if (pw.status == 200 && ln.status == 200 && dl.status == 200 && dn.status == 200) {
        const CsvText a = csv_parse(pw.body), b = csv_parse(ln.body), c = csv_parse(dl.body), e = csv_parse(dn.body);
        const auto has = [](const CsvText& t, const char* line) {
            return std::find(t.comments.begin(), t.comments.end(), std::string(line)) != t.comments.end() ? 1 : 0;
        };
        check_int("linear axis: the unit line (1 = FS rms)", has(b, "# unit: FS rms"), 1);
        check_int("linear axis, density view: the unit line (1 = FS rms/sqrt(Hz))", has(c, "# unit: FS rms/sqrt(Hz)"), 1);
        check_int("linear axis: as many rows as the dB file", static_cast<int64_t>(b.rows.size()),
                  static_cast<int64_t>(a.rows.size()));
        // the largest relative error of the amplitudes against the dB files' levels, and the zeros for -300
        const auto compare = [](const CsvText& db, const CsvText& lin, int64_t* zeros, int64_t* stand_ins) {
            double err = 0.0;
            for (size_t i = 0; i < db.rows.size() && i < lin.rows.size(); ++i)
                for (size_t k = 1; k < db.rows[i].size() && k < lin.rows[i].size(); ++k) {
                    const double x = db.rows[i][k], y = lin.rows[i][k];
                    if (std::isnan(x)) continue;
                    if (x <= -299.0) {
                        ++*stand_ins;
                        *zeros += y == 0.0 ? 1 : 0;
                        continue;
                    }
                    const double want = std::pow(10.0, x / 20.0) / std::sqrt(2.0);
                    err = std::fmax(err, std::fabs(y - want) / want);
                }
            return err;
        };
        int64_t zeros = 0, stand_ins = 0;
        check_num("linear axis: every value 10^(L/20)/sqrt(2) of the dB file's level, largest relative error",
                  compare(a, b, &zeros, &stand_ins), 0.0, 1e-9);
        check_int("linear axis: 0 where the dB file has -300", zeros, stand_ins);
        zeros = stand_ins = 0;
        check_num("linear axis, density view: every value from the density file's level, largest relative error",
                  compare(e, c, &zeros, &stand_ins), 0.0, 1e-9);
    }
    const double pi = 3.14159265358979323846, x = 0.25 * 0.25 * std::cos(pi / 4.0);  // 2 Re G for core_checks' pair
    check_num("one value: 0 dBFS on the linear axis (FS rms, 1/sqrt(2))", spectrum_csv_value(0.0, 0.0, true, false),
              1.0 / std::sqrt(2.0), 1e-15);
    check_num("one value: -20 dBFS less a density shift of 10 dB, linear", spectrum_csv_value(-20.0, -10.0, true, false),
              std::pow(10.0, -1.5) / std::sqrt(2.0), 1e-15);
    check_num("one value: -300 on the linear axis", spectrum_csv_value(-300.0, 0.0, true, false), 0.0, 0.0);
    check_num("one value: -300 in dB, kept with a density shift", spectrum_csv_value(-300.0, -10.0, false, false), -300.0,
              0.0);
    check_num("signed row: 2 Re G = -0.0442 FS^2 on the linear axis, -sqrt(|x|/2)",
              spectrum_csv_value(-x, 0.0, true, true), -std::sqrt(x / 2.0), 1e-15);
    check_num("signed row: the same positive, in dB (10 log10 x)", spectrum_csv_value(x, 0.0, false, true),
              10.0 * std::log10(x), 1e-12);
    check_num("signed row: negative, in dB (-300)", spectrum_csv_value(-x, 0.0, false, true), -300.0, 0.0);
    check_num("signed row: a density shift of -10 dB scales x by 0.1 before the root",
              spectrum_csv_value(0.02, -10.0, true, true), std::sqrt(0.002 / 2.0), 1e-15);
}
'''

edit("gateway/checks/files_check.cpp", [
    ("""    check_int("density view: -300 kept where the power file has it", kept, stand_ins);
}
""",
     """    check_int("density view: -300 kept where the power file has it", kept, stand_ins);
}""" + LINEAR),
    ("""        check_spectrum_density(port);
""",
     """        check_spectrum_density(port);
        check_spectrum_linear(port);
"""),
])

edit("gateway/checks/preset_check.cpp", [
    ("""    check_text("  another view added, the first kept", field("/spectrum_view"),
               R"({"units":"density","band_power":{"on":true,"lo_hz":10,"hi_hz":100},"octave_bands":{"on":true,"bands":6}})");
""",
     """    check_text("  another view added, the first kept", field("/spectrum_view"),
               R"({"units":"density","band_power":{"on":true,"lo_hz":10,"hi_hz":100},"octave_bands":{"on":true,"bands":6}})");
    send(R"({"type":"spectrum_view","level_axis":"linear","sg_level_axis":"db"})");
    check_text("  the two level axes kept beside them (plan Section 96)", field("/spectrum_view"),
               R"({"units":"density","band_power":{"on":true,"lo_hz":10,"hi_hz":100},"octave_bands":{"on":true,"bands":6},"level_axis":"linear","sg_level_axis":"db"})");
"""),
])
