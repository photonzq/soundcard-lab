import sys
p = sys.argv[1]
s = open(p, encoding="utf-8", newline="").read()
crlf = "\r\n" in s
s = s.replace("\r\n", "\n")
assert "\r" not in s
reps = [
    # the interface version, common to every backend
    ("// ---- the default wisdom file -------",
     "// ---- the interface's version (fft.h) -------------------------------------------------------------------------------\n"
     "\n"
     "uint32_t fft_interface_version() { return kFftInterfaceVersion; }\n"
     "\n"
     "// ---- the default wisdom file -------"),
    ("// The wisdom is a cache in that sense: fft_wisdom can always measure it again.",
     "// The wisdom is a cache in that sense: the launcher can always measure it again."),
    # flushes: the library's runtime has a stdout buffer of its own (fft.h; framework_plan.md, Section 178.4)
    ("        std::printf(\"fft: the wisdom file %s.tmp could not be written; the measurement is kept for this run only\\n\",\n"
     "                    g_wisdom.c_str());\n"
     "        return;",
     "        std::printf(\"fft: the wisdom file %s.tmp could not be written; the measurement is kept for this run only\\n\",\n"
     "                    g_wisdom.c_str());\n"
     "        std::fflush(stdout);  // each line flushed: in the shared library, a buffer apart from the program's (fft.h)\n"
     "        return;"),
    ("        std::printf(\"fft: the wisdom file %s could not be replaced; the measurement is kept for this run only\\n\",\n"
     "                    g_wisdom.c_str());\n"
     "    }",
     "        std::printf(\"fft: the wisdom file %s could not be replaced; the measurement is kept for this run only\\n\",\n"
     "                    g_wisdom.c_str());\n"
     "        std::fflush(stdout);\n"
     "    }"),
    ("// The wisdom file read again (under g_planner): fft_wisdom may have measured a length since this program read it.",
     "// The wisdom file read again (under g_planner): a launcher may have measured a length since this program read it."),
    ("            // A length fft_wisdom measured is planned from the wisdom at once; the file is read again once if the",
     "            // A length the launcher measured is planned from the wisdom at once; the file is read again once if the"),
    ("            // made at that rigour or higher (\"if wisdom is available for the given problem that was created with\n"
     "            // equal-or-greater planning rigor, then the more rigorous wisdom is used\"), which is what fft_wisdom made.",
     "            // made at that rigour or higher (\"if wisdom is available for the given problem that was created with\n"
     "            // equal-or-greater planning rigor, then the more rigorous wisdom is used\"), which is what the launcher's\n"
     "            // measurement made."),
    ("                std::printf(\"fft: %u points are not in the wisdom file, so their plan is estimated (run fft_wisdom, \"\n"
     "                            \"as the launcher and the start scripts do, to measure them)\\n\", n);",
     "                std::printf(\"fft: %u points are not in the wisdom file, so their plan is estimated (soundcardlab, \"\n"
     "                            \"the package's launcher, measures them before it starts the engine)\\n\", n);"),
    ("        std::snprintf(err, errlen, \"the FFT wisdom file %s could not be read: plans are estimated until fft_wisdom \"\n"
     "                      \"measures the lengths again\", g_wisdom.c_str());",
     "        std::snprintf(err, errlen, \"the FFT wisdom file %s could not be read: plans are estimated until the launcher \"\n"
     "                      \"measures the lengths again\", g_wisdom.c_str());"),
    ("                std::printf(\"fft: measuring the fastest transform of each FFT length not yet measured on this computer, \"\n"
     "                            \"once, for the engine and the gateway; the first time takes about a minute (about 12 s at \"\n"
     "                            \"524288 points alone), later runs end at once\\n\");",
     "                std::printf(\"fft: measuring the fastest transform of each FFT length not yet measured on this computer, \"\n"
     "                            \"once, for the engine and the gateway; the first time takes about a minute (about 12 s at \"\n"
     "                            \"524288 points alone), later starts skip it\\n\");"),
    # fft_backend_measures, FFTW
    ("bool fft_reald_planned_from_wisdom(const FftRealD* f) { return f != nullptr && f->from_wisdom; }",
     "bool fft_backend_measures() { return true; }\n"
     "\n"
     "bool fft_reald_planned_from_wisdom(const FftRealD* f) { return f != nullptr && f->from_wisdom; }"),
    # oneMKL
    ("unsigned fft_measure_lengths(const uint32_t*, unsigned) { return 0; }\n"
     "bool fft_reald_planned_from_wisdom(const FftRealD*) { return false; }\n"
     "void fft_forget_wisdom() {}\n"
     "\n"
     "#else",
     "unsigned fft_measure_lengths(const uint32_t*, unsigned) { return 0; }\n"
     "bool fft_backend_measures() { return false; }\n"
     "bool fft_reald_planned_from_wisdom(const FftRealD*) { return false; }\n"
     "void fft_forget_wisdom() {}\n"
     "\n"
     "#else"),
    # PFFFT and pocketfft
    ("unsigned fft_measure_lengths(const uint32_t*, unsigned) { return 0; }\n"
     "bool fft_reald_planned_from_wisdom(const FftRealD*) { return false; }\n"
     "void fft_forget_wisdom() {}\n"
     "#endif",
     "unsigned fft_measure_lengths(const uint32_t*, unsigned) { return 0; }\n"
     "bool fft_backend_measures() { return false; }\n"
     "bool fft_reald_planned_from_wisdom(const FftRealD*) { return false; }\n"
     "void fft_forget_wisdom() {}\n"
     "#endif"),
]
for a, b in reps:
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)
open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", "\r\n") if crlf else s)
for i, line in enumerate(s.split("\n"), 1):
    if len(line) > 120:
        print("long", i, len(line))
print("ok")
