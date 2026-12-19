"""engine/diagnostics/fft_checks.cpp: the wisdom checks for the rule of framework_plan.md, Section 98 (only fft_wisdom
measures): a reused plan of a length the wisdom lacks is estimated at once, measures nothing and writes no file;
fft_measure_lengths measures it into the file; a second call measures nothing, in under a tenth of the time; a reused
plan of the length is then planned from the wisdom, at once; with the wisdom in memory dropped (a program that read the
file before fft_wisdom measured), a reused plan reads the file again and is planned from it; a length still missing
leaves the file as it was; a damaged file is reported. Without FFTW nothing is measured and no file is written. The
function between check_wisdom's head and check_threads' is replaced. Run from the repository's root."""
import pathlib

NEW = r'''static void check_wisdom() {
    const bool fftw = std::strncmp(fft_backend_text(), "FFTW", 4) == 0;
    std::printf("the wisdom file: measured by fft_measure_lengths only, read by reused plans\n");
    namespace fs = std::filesystem;
    std::error_code ec;
    const fs::path dir = fs::temp_directory_path(ec) / ("scm_fft_checks_" + std::to_string(std::chrono::steady_clock::now()
                                                                                             .time_since_epoch().count()));
    const fs::path file = dir / "sub" / "fftw-wisdom.txt";  // the folder is made when missing
    const std::string path = file.string();
    auto contents = [&file]() {
        std::ifstream in(file, std::ios::binary);
        return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
    };
    char err[1400] = "";
    const bool read = fft_planning_configure(true, path.c_str(), err, sizeof(err));
    check("no wisdom file yet: configured without complaint (1 = yes)", read ? 1 : 0, 1, 0);
    std::printf("    (%s)\n", fft_backend_text());
    const uint32_t n = 2048;
    const std::vector<double> x = noise(n, 11);
    const std::vector<double> ref = forward(n, x);  // estimated (fft_reald_create)
    std::vector<double> out(2 * (n / 2 + 1)), work(n);

    // While a program runs nothing is measured: a length the wisdom lacks is estimated, and no file is written.
    FftRealD* f = fft_reald_create_reused(n);
    fft_reald_forward(f, x.data(), out.data(), work.data());
    check("a reused plan of a length the wisdom lacks: its spectrum against the estimated one's (error over sum |x_n|)",
          rel_diff(out, ref, x), 0.0, 1e-14);
    check("  not planned from the wisdom (1 = estimated)", fft_reald_planned_from_wisdom(f) ? 0 : 1, 1, 0);
    check("  no wisdom file written while the program runs (1 = none)", fs::exists(file, ec) ? 0 : 1, 1, 0);
    fft_reald_destroy(f);

    // fft_wisdom's step: the length measured into the file.
    auto t0 = std::chrono::steady_clock::now();
    const unsigned measured = fft_measure_lengths(&n, 1);
    const double first = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    if (!fftw) {
        check("without FFTW: fft_measure_lengths measures nothing (count)", measured, 0, 0);
        check("without FFTW: no wisdom file written (1 = none)", fs::exists(file, ec) ? 0 : 1, 1, 0);
    } else {
        check("fft_measure_lengths: the length measured (count)", measured, 1, 0);
        const std::string text = contents();
        check("the wisdom file written after it (1 = it holds FFTW's wisdom)",
              text.find("fftw_wisdom") != std::string::npos ? 1 : 0, 1, 0);
        check("no file left half written beside it (1 = none)", fs::exists(path + ".tmp", ec) ? 0 : 1, 1, 0);
        t0 = std::chrono::steady_clock::now();
        const unsigned again = fft_measure_lengths(&n, 1);
        const double second = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        check("fft_measure_lengths again: nothing to measure (count)", again, 0, 0);
        std::printf("    (measuring %u points took %.3f s; finding it measured %.4f s)\n", n, first, second);
        check("  under a tenth of the measurement's time (1 = yes)", second < 0.1 * first ? 1 : 0, 1, 0);

        // A reused plan of the measured length: from the wisdom, at once.
        t0 = std::chrono::steady_clock::now();
        f = fft_reald_create_reused(n);
        const double plan = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        fft_reald_forward(f, x.data(), out.data(), work.data());
        check("a reused plan of the measured length: planned from the wisdom (1 = yes)",
              fft_reald_planned_from_wisdom(f) ? 1 : 0, 1, 0);
        check("  in under a tenth of the measurement's time (1 = yes)", plan < 0.1 * first ? 1 : 0, 1, 0);
        check("  its spectrum against the estimated one's (error over sum |x_n|)", rel_diff(out, ref, x), 0.0, 1e-14);
        fft_reald_destroy(f);

        // A program that read the file before fft_wisdom measured: the wisdom in memory dropped, the file read again.
        fft_forget_wisdom();
        f = fft_reald_create_reused(n);
        check("with the wisdom in memory dropped, a reused plan reads the file again and is planned from it (1 = yes)",
              fft_reald_planned_from_wisdom(f) ? 1 : 0, 1, 0);
        fft_reald_destroy(f);

        // A length still missing: estimated, and the file left as it was.
        const std::string before = contents();
        f = fft_reald_create_reused(2 * n);
        check("a length still missing: estimated (1 = yes)", fft_reald_planned_from_wisdom(f) ? 0 : 1, 1, 0);
        check("  the wisdom file left as it was (1 = unchanged)", contents() == before ? 1 : 0, 1, 0);
        fft_reald_destroy(f);

        {
            std::ofstream bad(file, std::ios::binary | std::ios::trunc);
            bad << "(this is not FFTW's wisdom";
        }
        const bool read_bad = fft_planning_configure(true, path.c_str(), err, sizeof(err));
        check("a damaged wisdom file is reported (0 = reported)", read_bad ? 1 : 0, 0, 0);
        std::printf("    (%s)\n", err);
    }
    fft_planning_configure(false, nullptr, err, sizeof(err));  // estimated again for what follows
    fs::remove_all(dir, ec);
}

'''

p = pathlib.Path("engine/diagnostics/fft_checks.cpp")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
a = s.index("static void check_wisdom() {")
b = s.index("static void check_threads() {")
s = s[:a] + NEW + s[b:]
old_head = """//   - with FFTW, the measured plans and their wisdom file: written after a new length, read again by the next
//     configuration, a damaged file reported; and plans made, used and destroyed from four threads at once;
"""
if s.count(old_head) != 1:
    raise SystemExit("the head comment's wisdom lines not found once")
s = s.replace(old_head, """//   - with FFTW, the wisdom file: only fft_measure_lengths measures and writes it, a reused plan of a length it lacks
//     is estimated and writes nothing, one of a measured length is planned from it, the file read again when the
//     wisdom in memory lacks a length, a damaged file reported (framework_plan.md, Section 98); and plans made, used
//     and destroyed from four threads at once;
""")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("fft_checks.cpp: check_wisdom replaced")
