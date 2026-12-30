import sys
p = sys.argv[1]
s = open(p, encoding="utf-8", newline="").read()
crlf = "\r\n" in s
s = s.replace("\r\n", "\n")
assert "\r" not in s
reps = [
    ("int fft_real_forward(const FftReal* f, const float* in, float* out, float* work);",
     "SCM_FFT_API int fft_real_forward(const FftReal* f, const float* in, float* out, float* work);"),
    ("int fft_real_inverse(const FftReal* f, const float* in, float* out);",
     "SCM_FFT_API int fft_real_inverse(const FftReal* f, const float* in, float* out);"),
    ("FftRealD* fft_reald_create(uint32_t n);         // estimated: for a transform run a few times\n"
     "FftRealD* fft_reald_create_reused(uint32_t n);  // from the wisdom when planning is configured: for many runs\n"
     "void fft_reald_destroy(FftRealD* f);\n"
     "int fft_reald_forward(const FftRealD* f, const double* in, double* out, double* work);\n"
     "int fft_reald_inverse(const FftRealD* f, const double* in, double* out);",
     "SCM_FFT_API FftRealD* fft_reald_create(uint32_t n);         // estimated: for a transform run a few times\n"
     "SCM_FFT_API FftRealD* fft_reald_create_reused(uint32_t n);  // from the wisdom when planning is configured: many runs\n"
     "SCM_FFT_API void fft_reald_destroy(FftRealD* f);\n"
     "SCM_FFT_API int fft_reald_forward(const FftRealD* f, const double* in, double* out, double* work);\n"
     "SCM_FFT_API int fft_reald_inverse(const FftRealD* f, const double* in, double* out);"),
    ("bool fft_planning_configure(bool measure, const char* wisdom, char* err, unsigned errlen);",
     "SCM_FFT_API bool fft_planning_configure(bool measure, const char* wisdom, char* err, unsigned errlen);"),
    ("// engine's spectrum goes to 524288 (kMaxNfft, engine/apps/engine_main.cpp, line 203). fft_wisdom measures every power\n"
     "// of two from 16 up to this length (engine/apps/fft_wisdom.cpp, lines 10 and 33), so that no length a page can ask for\n"
     "// is left to be measured while the engine runs (framework_plan.md, Section 98.8). The value is the longest option of\n"
     "// the `sg-nfft` list (index.html, line 528), not a property of FFTW.",
     "// engine's spectrum goes to 524288 (kMaxNfft, engine/apps/engine_main.cpp, line 203). The launcher measures every\n"
     "// power of two from 16 up to this length (launcher/launcher.cpp, measure_fft), so that no length a page can ask for\n"
     "// is left to be measured while the engine runs (framework_plan.md, Sections 98.8 and 178.6). The value is the\n"
     "// longest option of the `sg-nfft` list (index.html, line 528), not a property of FFTW."),
    ("// For fft_wisdom, after fft_planning_configure: measure each of the `count` lengths that the wisdom lacks, write the\n"
     "// wisdom file after each, and say so on the console (a line before the first, a line per length with its time, a line\n"
     "// at the end). Returns the lengths measured; nothing without FFTW, or when planning is not configured with a file.\n"
     "unsigned fft_measure_lengths(const uint32_t* lengths, unsigned count);",
     "// For the launcher, after fft_planning_configure: measure each of the `count` lengths that the wisdom lacks, write\n"
     "// the wisdom file after each, and say so on the console (a line before the first, a line per length with its time, a\n"
     "// line at the end), each line flushed as it is written. Returns the lengths measured; nothing without FFTW, or when\n"
     "// planning is not configured with a file. It returns only when every length is measured: the launcher runs it on a\n"
     "// thread of its own and ends its process when stopped meanwhile.\n"
     "SCM_FFT_API unsigned fft_measure_lengths(const uint32_t* lengths, unsigned count);\n"
     "\n"
     "// Whether the backend measures its plans into a wisdom file (FFTW): true where fft_measure_lengths can measure, false\n"
     "// where every plan is made at once (oneMKL, PFFFT, pocketfft) and planning and measuring do nothing.\n"
     "SCM_FFT_API bool fft_backend_measures();"),
    ("bool fft_reald_planned_from_wisdom(const FftRealD* f);\nvoid fft_forget_wisdom();",
     "SCM_FFT_API bool fft_reald_planned_from_wisdom(const FftRealD* f);\nSCM_FFT_API void fft_forget_wisdom();"),
    ("// The default wisdom file of a program (`program`: \"engine\", whose file fft_wisdom fills and the gateway reads too):",
     "// The default wisdom file of a program (`program`: \"engine\", whose file the launcher fills and the gateway reads too):"),
    ("void fft_default_wisdom_path(const char* program, char* path, unsigned len);",
     "SCM_FFT_API void fft_default_wisdom_path(const char* program, char* path, unsigned len);"),
    ("const char* fft_backend_text();", "SCM_FFT_API const char* fft_backend_text();"),
]
for a, b in reps:
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)
open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", "\r\n") if crlf else s)
for i, line in enumerate(s.split("\n"), 1):
    if len(line) > 120:
        print("long", i, len(line))
print("ok")
