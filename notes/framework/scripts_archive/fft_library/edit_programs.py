import sys, os
root = sys.argv[1]


def edit(rel, reps):
    p = os.path.join(root, rel)
    s = open(p, encoding="utf-8", newline="").read()
    crlf = "\r\n" in s
    s = s.replace("\r\n", "\n")
    assert "\r" not in s
    for a, b in reps:
        assert s.count(a) == 1, (rel, a[:80])
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", "\r\n") if crlf else s)
    for i, line in enumerate(s.split("\n"), 1):
        if len(line) > 120:
            print(rel, "long", i, len(line))


edit("engine/apps/engine_main.cpp", [
    ("        \"  --fftw-wisdom FILE|off  with FFTW: the file of the measured FFT plans, which fft_wisdom fills (the\\n\"\n"
     "        \"                       launcher and the start scripts run it first) and the gateway reads too (default\\n\"\n",
     "        \"  --fftw-wisdom FILE|off  with FFTW: the file of the measured FFT plans, which the launcher fills before\\n\"\n"
     "        \"                       it starts the engine and the gateway reads too (default\\n\"\n"),
    ("    // The FFT's planning (fft.h): the spectrum's plans measured and kept in the wisdom file, unless --fftw-wisdom off.\n"
     "    {\n",
     "    // The FFT's planning (fft.h): the spectrum's plans measured and kept in the wisdom file, unless --fftw-wisdom off.\n"
     "    {\n"
     "        // The package's FFT library (scmfft in bin/, SCM_FFT_SHARED) must export this engine's version of fft.h's\n"
     "        // functions, or it is refused rather than called wrongly (framework_plan.md, Section 178.5); a build with the\n"
     "        // layer linked in always does.\n"
     "        if (fft_interface_version() != kFftInterfaceVersion) {\n"
     "            std::printf(\"the FFT library (scmfft in bin/) exports version %u of the FFT functions, this engine needs \"\n"
     "                        \"version %u: unpack the package anew\\n\",\n"
     "                        static_cast<unsigned>(fft_interface_version()), static_cast<unsigned>(kFftInterfaceVersion));\n"
     "            plat_done();\n"
     "            return 1;\n"
     "        }\n"),
    ("        const bool fftw = std::strncmp(fft_backend_text(), \"FFTW\", 4) == 0;\n"
     "        if (fftw && measure && wisdom[0] != 0)\n"
     "            std::printf(\"FFT: %s, wisdom in %s (measured by fft_wisdom; the engine measures nothing)\\n\",\n"
     "                        fft_backend_text(), wisdom);\n",
     "        if (fft_backend_measures() && measure && wisdom[0] != 0)\n"
     "            std::printf(\"FFT: %s, wisdom in %s (measured by the launcher; the engine measures nothing)\\n\",\n"
     "                        fft_backend_text(), wisdom);\n"),
])

edit("gateway/src/main.cpp", [
    ("                        \"beside the program or one folder up.\\nWith FFTW, --fftw-wisdom names the file of measured \"\n"
     "                        \"FFT plans, which fft_wisdom fills and the gateway only\\nreads (default the engine's: \"\n",
     "                        \"beside the program or one folder up.\\nWith FFTW, --fftw-wisdom names the file of measured \"\n"
     "                        \"FFT plans, which the launcher fills and the gateway only\\nreads (default the engine's: \"\n"),
    ("    // The FFT's planning (fft.h): the spectrogram's and the spectrum's plans from the engine's wisdom file, which\n"
     "    // fft_wisdom fills; the gateway measures nothing (framework_plan.md, Section 98). Unless off.\n",
     "    // The package's FFT library (scmfft in bin/, SCM_FFT_SHARED) must export this gateway's version of fft.h's\n"
     "    // functions, or it is refused rather than called wrongly (framework_plan.md, Section 178.5); a build with the\n"
     "    // layer linked in always does.\n"
     "    if (fft_interface_version() != kFftInterfaceVersion) {\n"
     "        std::printf(\"the FFT library (scmfft in bin/) exports version %u of the FFT functions, this gateway needs \"\n"
     "                    \"version %u: unpack the package anew\\n\",\n"
     "                    static_cast<unsigned>(fft_interface_version()), static_cast<unsigned>(kFftInterfaceVersion));\n"
     "        return 1;\n"
     "    }\n"
     "    // The FFT's planning (fft.h): the spectrogram's and the spectrum's plans from the engine's wisdom file, which\n"
     "    // the launcher fills; the gateway measures nothing (framework_plan.md, Section 98). Unless off.\n"),
    ("    if (std::strncmp(fft_backend_text(), \"FFTW\", 4) == 0 && fft_measure && wisdom[0] != 0)\n"
     "        gw_log(\"FFT: %s, wisdom in %s (measured by fft_wisdom; the gateway measures nothing)\", fft_backend_text(),\n"
     "               wisdom);\n",
     "    if (fft_backend_measures() && fft_measure && wisdom[0] != 0)\n"
     "        gw_log(\"FFT: %s, wisdom in %s (measured by the launcher; the gateway measures nothing)\", fft_backend_text(),\n"
     "               wisdom);\n"),
])

edit("engine/src/zoom.h", [
    ("(fft_wisdom measures every power of two from 16 to 1048576; framework_plan.md, Section 98)",
     "(the launcher measures every power of two from 16 to 1048576; framework_plan.md, Sections 98 and 178.6)"),
])
print("ok")
