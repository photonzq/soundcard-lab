"""The documents with fft_wisdom (framework_plan.md, Section 98): the package READMEs (the first start on a computer
measures the FFT plans for about a minute; bin/ holds fft_wisdom), BUILDING.md's package, the engine's README on the
wisdom file, and the gateway's README on --fftw-wisdom and its start line. Run from the repository's root."""
import pathlib
import textwrap


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{path}: found {s.count(old)} times:\n{old[:300]}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


def wrap(text, indent="", width=120):
    t = " ".join(text.split())
    return "\n".join(textwrap.wrap(t, width, initial_indent=indent, subsequent_indent=indent, break_long_words=False,
                                   break_on_hyphens=False))


FIRST_WIN = wrap("""The first start on a computer takes about a minute longer: before the engine starts, bin\\fft_wisdom.exe
measures the fastest way to compute each FFT length the pages offer and keeps it in a file (fftw-wisdom.txt in
%LOCALAPPDATA%\\soundcard-engine), which the engine and the gateway read; its lines in the window say what it does.
Later starts find every length there and go on at once.""", "  ")
FIRST_LIN = wrap("""The first start on a computer takes about a minute longer: before the engine starts, bin/fft_wisdom measures
the fastest way to compute each FFT length the pages offer and keeps it in a file (fftw-wisdom.txt in
~/.cache/soundcard-engine), which the engine and the gateway read; its lines in the terminal say what it does. Later
starts find every length there and go on at once.""", "  ")

edit("packaging/README-windows.txt", [
    ("""  Double-click soundcardlab.exe, or run it from a console. It starts the engine and the gateway in its own window, where
  both write their messages, and opens the page (http://127.0.0.1:8765/) in the default browser. Other computers and
  phones on the network can open it too (see below).
""",
     """  Double-click soundcardlab.exe, or run it from a console. It starts the engine and the gateway in its own window, where
  both write their messages, and opens the page (http://127.0.0.1:8765/) in the default browser. Other computers and
  phones on the network can open it too (see below).
""" + FIRST_WIN + "\n"),
    ("""  bin\\               engine.exe, gateway.exe, recorder.exe (each can also be started by hand; --help lists its options)
""",
     """  bin\\               engine.exe, gateway.exe, recorder.exe (each can also be started by hand; --help lists its options),
                     and fft_wisdom.exe, which measures the FFT plans before the engine starts
"""),
])

edit("packaging/README-linux.txt", [
    ("""  Run ./soundcardlab in a terminal. It starts the engine and the gateway, whose messages show in the terminal, and opens
  the page (http://127.0.0.1:8765/) in the default browser through xdg-open. Other computers and phones on the
  network can open it too (see below).
""",
     """  Run ./soundcardlab in a terminal. It starts the engine and the gateway, whose messages show in the terminal, and opens
  the page (http://127.0.0.1:8765/) in the default browser through xdg-open. Other computers and phones on the
  network can open it too (see below).
""" + FIRST_LIN + "\n"),
    ("""  bin/           engine, gateway, recorder (each can also be started by hand; --help lists its options)
""",
     """  bin/           engine, gateway, recorder (each can also be started by hand; --help lists its options), and
                 fft_wisdom, which measures the FFT plans before the engine starts
"""),
])

edit("BUILDING.md", [
    ("""the gateway and the recorder in `bin/`, the pages in `web/`, the licences in `licenses/`, and the launcher
`soundcardlab`, which starts both programs, opens the page and stops both together.""",
     """the gateway and the recorder in `bin/`, with `fft_wisdom`, which measures FFTW's plans before the engine starts
(`notes/framework/framework_plan.md`, Section 98), the pages in `web/`, the licences in `licenses/`, and the launcher
`soundcardlab`, which runs `fft_wisdom`, starts both programs, opens the page and stops both together."""),
])

ENGINE_OLD = """An engine built with FFTW (`ENGINE_FFTW`; `build.sh` and `build.ps1` link the dependency folder's, BUILDING.md) prints
`FFT: FFTW 3.3.10 (...), reused plans measured, wisdom in <file>` at start. The first time a spectrum length is used on
a computer, FFTW measures the fastest way to transform it: about 0.1 s at a few thousand points and about 11 s at
524288 on the Linux test computer, during which the engine's loop waits (the gateway then reports that the engine is not answering, and waits
with the settings kept). The result goes into the wisdom file (`fftw-wisdom.txt` in `soundcard-engine` under
`%LOCALAPPDATA%` on Windows, `~/.cache` on Linux; `--fftw-wisdom FILE` names another), so the next run plans that length
at once. `--fftw-wisdom off` estimates every plan instead, at once and 1.5 to 2 times slower to run (`src/fft.h`)."""
ENGINE_NEW = wrap("""An engine built with FFTW (`ENGINE_FFTW`; `build.sh` and `build.ps1` link the dependency folder's, BUILDING.md) prints
`FFT: FFTW 3.3.10 (...), reused plans from the wisdom, wisdom in <file> (measured by fft_wisdom; the engine measures
nothing)` at start. The engine never measures an FFT plan while it runs (`notes/framework/framework_plan.md`, Section
98): the program `fft_wisdom`, built beside it with FFTW, measures the fastest way to transform every power of two from
16 to 1048576 points that the wisdom file lacks, once per computer (about 0.1 s at a few thousand points and 10 to 13 s
at 524288 each, about a minute in all the first time), and keeps it in the wisdom file (`fftw-wisdom.txt` in
`soundcard-engine` under `%LOCALAPPDATA%` on Windows, `~/.cache` on Linux; `--fftw-wisdom FILE` names another for both),
which the engine and the gateway read. The launcher, `start.ps1` and `start.sh` run it before they start the engine; a
later run finds every length there and ends at once. A spectrum length the wisdom lacks, as with an engine started by
hand before `fft_wisdom` ever ran, is planned by FFTW's estimate, at once and 1.17 to 1.36 times slower to run, and the
engine says so on its console. `--fftw-wisdom off` estimates every plan (`src/fft.h`).""")

edit("engine/README.md", [(ENGINE_OLD, ENGINE_NEW)])

GW_OLD = """- `--fftw-wisdom`: in a gateway built with FFTW (`GATEWAY_FFTW`, below), the file that keeps the spectrogram's and the
  spectrum's measured FFT plans between runs: `fftw-wisdom.txt` in `soundcard-gateway` under `%LOCALAPPDATA%` on
  Windows, under `~/.cache` (or the folder that `XDG_CACHE_HOME` names) on Linux, by default. The first time a length is used on a computer
  FFTW measures the fastest way to transform it, which holds the gateway's loop for about 0.1 s at a few thousand
  points and about 11 s at 524288 on the Linux test computer, more at longer lengths (`engine/src/fft.h`); `off` estimates every plan instead (at once, 1.5 to 2 times
  slower to run) and keeps no file."""
GW_NEW = "- " + wrap("""`--fftw-wisdom`: in a gateway built with FFTW (`GATEWAY_FFTW`, below), the file of measured FFT plans for the
spectrogram and the spectrum, which `fft_wisdom` fills before the engine starts and the gateway only reads (the
engine's: `fftw-wisdom.txt` in `soundcard-engine` under `%LOCALAPPDATA%` on Windows, under `~/.cache` (or the folder
that `XDG_CACHE_HOME` names) on Linux, by default). The gateway never measures a plan while it runs: a length the file
lacks is planned by FFTW's estimate, at once and 1.17 to 1.36 times slower to run, and the gateway says so on its console
(`notes/framework/framework_plan.md`, Section 98); `off` estimates every plan.""", "  ").lstrip()
edit("gateway/README.md", [
    (GW_OLD, GW_NEW),
    ("""At start the gateway prints its FFT (`FFT: FFTW 3.3.10 (sse2-avx2-avx2_128), reused plans measured, wisdom in ...`,""",
     """At start the gateway prints its FFT (`FFT: FFTW 3.3.10 (sse2-avx2-avx2_128), reused plans from the wisdom, wisdom in
...`,"""),
])
