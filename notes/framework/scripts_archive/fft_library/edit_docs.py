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
        if len(line) > 120 and not line.lstrip().startswith("|"):
            print(rel, "long", i, len(line))


edit("packaging/README-linux.txt", [
    ("  The first start on a computer takes about a minute longer: before the engine starts, bin/fft_wisdom measures the\n"
     "  fastest way to compute each FFT length the pages offer and keeps it in a file (fftw-wisdom.txt in\n"
     "  ~/.cache/soundcard-engine), which the engine and the gateway read; its lines in the terminal say what it does. Later\n"
     "  starts find every length there and go on at once.\n",
     "  The first start on a computer takes about a minute longer: before the engine starts, the launcher measures the\n"
     "  fastest way to compute each FFT length the pages offer and keeps it in a file (fftw-wisdom.txt in\n"
     "  ~/.cache/soundcard-engine), which the engine and the gateway read; its lines in the terminal say what it does, and\n"
     "  Ctrl+C meanwhile stops it at once, keeping what it measured. Later starts find every length there and go on at\n"
     "  once. ./soundcardlab --measure-fft measures alone and starts nothing.\n"),
    ("  bin/           engine, gateway, recorder (each can also be started by hand; --help lists its options), and\n"
     "                 fft_wisdom, which measures the FFT plans before the engine starts\n",
     "  bin/           engine, gateway, recorder (each can also be started by hand; --help lists its options), and\n"
     "                 libscmfft.so, the FFT library that the engine and the gateway load and the launcher measures with\n"),
])

edit("packaging/README-windows.txt", [
    ("  The first start on a computer takes about a minute longer: before the engine starts, bin\\fft_wisdom.exe measures the\n"
     "  fastest way to compute each FFT length the pages offer and keeps it in a file (fftw-wisdom.txt in\n"
     "  %LOCALAPPDATA%\\soundcard-engine), which the engine and the gateway read; its lines in the window say what it does.\n"
     "  Later starts find every length there and go on at once.\n",
     "  The first start on a computer takes about a minute longer: before the engine starts, the launcher measures the\n"
     "  fastest way to compute each FFT length the pages offer and keeps it in a file (fftw-wisdom.txt in\n"
     "  %LOCALAPPDATA%\\soundcard-engine), which the engine and the gateway read; its lines in the window say what it does,\n"
     "  and Ctrl+C meanwhile stops it at once, keeping what it measured. Later starts find every length there and go on at\n"
     "  once. soundcardlab.exe --measure-fft measures alone and starts nothing.\n"),
    ("  bin\\               engine.exe, gateway.exe, recorder.exe (each can also be started by hand; --help lists its options),\n"
     "                     and fft_wisdom.exe, which measures the FFT plans before the engine starts\n",
     "  bin\\               engine.exe, gateway.exe, recorder.exe (each can also be started by hand; --help lists its options),\n"
     "                     and scmfft.dll, the FFT library that the engine and the gateway load and the launcher measures with\n"),
])

edit("BUILDING.md", [
    ("A package is a folder that runs wherever it is unpacked (`notes/framework/framework_plan.md`, Section 38): the engine,\n"
     "the gateway and the recorder in `bin/`, with `fft_wisdom`, which measures FFTW's plans before the engine starts\n"
     "(`notes/framework/framework_plan.md`, Section 98), the pages in `web/`, examples that use the scripts the FRA page saves\n"
     "in `examples/` (`notes/framework/framework_plan.md`, Section 121), the licences in `licenses/`, and the launcher\n"
     "`soundcardlab`, which runs `fft_wisdom`, starts both programs, opens the page and stops both together. It links the C and C++ runtimes and\n"
     "HDF5, FFTW and zlib-ng statically.",
     "A package is a folder that runs wherever it is unpacked (`notes/framework/framework_plan.md`, Section 38): the engine,\n"
     "the gateway and the recorder in `bin/`, with the FFT library `scmfft` (`scmfft.dll`, `libscmfft.so`), the program's\n"
     "FFT layer (`engine/src/fft.cpp`) with FFTW, which the engine and the gateway share (`SCM_FFT_SHARED`, on in the\n"
     "package presets; `notes/framework/framework_plan.md`, Sections 178.4 to 178.6), the pages in `web/`, examples that\n"
     "use the scripts the FRA page saves in `examples/` (`notes/framework/framework_plan.md`, Section 121), the licences in\n"
     "`licenses/`, and the launcher `soundcardlab`, which measures FFTW's plans with that library before the engine starts\n"
     "(Section 98), starts both programs, opens the page and stops both together. It links the C and C++ runtimes and\n"
     "HDF5, FFTW and zlib-ng statically, FFTW into the FFT library alone, which exports the functions of\n"
     "`engine/src/fft.h` and nothing of FFTW's. A development build (`build.ps1`, `build.sh`) links the FFT layer into\n"
     "each program instead, and its engine estimates the plans its wisdom file lacks."),
])

edit("engine/README.md", [
    ("| `src/fft.cpp`, `.h` | Real FFT behind a plan-and-execute interface: FFTW for double precision in a build with `ENGINE_FFTW` (measured plans kept in a wisdom file, `--fftw-wisdom`), pocketfft otherwise and for single precision |",
     "| `src/fft.cpp`, `.h` | Real FFT behind a plan-and-execute interface: FFTW for double precision in a build with `ENGINE_FFTW` (measured plans kept in a wisdom file, `--fftw-wisdom`), pocketfft otherwise and for single precision; in a package one shared library, `scmfft`, with C names and a version (`SCM_FFT_SHARED`) |"),
    ("An engine built with FFTW (`ENGINE_FFTW`; `build.sh` and `build.ps1` link the dependency folder's, BUILDING.md) prints\n"
     "`FFT: FFTW 3.3.10 (...), reused plans from the wisdom, wisdom in <file> (measured by fft_wisdom; the engine measures\n"
     "nothing)` at start. The engine never measures an FFT plan while it runs (`notes/framework/framework_plan.md`, Section\n"
     "98): the program `fft_wisdom`, built beside it with FFTW, measures the fastest way to transform every power of two from\n"
     "16 to 1048576 points that the wisdom file lacks, once per computer (about 0.1 s at a few thousand points and 10 to 13 s\n"
     "at 524288 each, about a minute in all the first time), and keeps it in the wisdom file (`fftw-wisdom.txt` in\n"
     "`soundcard-engine` under `%LOCALAPPDATA%` on Windows, `~/.cache` on Linux; `--fftw-wisdom FILE` names another for both),\n"
     "which the engine and the gateway read. The launcher, `start.ps1` and `start.sh` run it before they start the engine; a\n"
     "later run finds every length there and ends at once. A spectrum length the wisdom lacks, as with an engine started by\n"
     "hand before `fft_wisdom` ever ran, is planned by FFTW's estimate, at once and 1.17 to 1.36 times slower to run, and the\n"
     "engine says so on its console. `--fftw-wisdom off` estimates every plan (`src/fft.h`).\n",
     "An engine built with FFTW (`ENGINE_FFTW`; `build.sh` and `build.ps1` link the dependency folder's, BUILDING.md) prints\n"
     "`FFT: FFTW 3.3.10 (...), reused plans from the wisdom, wisdom in <file> (measured by the launcher; the engine measures\n"
     "nothing)` at start. The engine never measures an FFT plan while it runs (`notes/framework/framework_plan.md`, Section\n"
     "98): the package's launcher, before it starts the engine, measures the fastest way to transform every power of two\n"
     "from 16 to 1048576 points that the wisdom file lacks, once per computer (about 0.1 s at a few thousand points and 10 to\n"
     "13 s at 524288 each, about a minute in all the first time), and keeps it in the wisdom file (`fftw-wisdom.txt` in\n"
     "`soundcard-engine` under `%LOCALAPPDATA%` on Windows, `~/.cache` on Linux; `--fftw-wisdom FILE` names another for both),\n"
     "which the engine and the gateway read. It measures with the package's FFT library in `bin/`, `scmfft`, the one the\n"
     "engine and the gateway load, on a thread of its own, so that Ctrl+C meanwhile ends it at once; a later start finds\n"
     "every length there and goes on at once, and `soundcardlab --measure-fft` measures alone (Section 178.6). A spectrum\n"
     "length the wisdom lacks, as with an engine started by hand or by `start.ps1` and `start.sh` before the launcher ever\n"
     "measured, or in a development build, which has no FFT library of its own to measure with, is planned by FFTW's\n"
     "estimate, at once and 1.17 to 1.36 times slower to run, and the engine says so on its console. `--fftw-wisdom off`\n"
     "estimates every plan (`src/fft.h`).\n"),
])

edit("gateway/README.md", [
    ("  spectrogram and the spectrum, which `fft_wisdom` fills before the engine starts and the gateway only reads (the\n",
     "  spectrogram and the spectrum, which the launcher fills before the engine starts and the gateway only reads (the\n"),
])
print("ok")
