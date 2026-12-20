"""Appends plan Sections 110.9 (the user's decisions D1 to D7) and 110.10 (where the fast path runs, for D8) from
section110_9_10.md beside this script to framework_plan.md, and makes the plan's earlier text agree with the decisions:
Section 110.3's step 7 (two places of unbounded work, found for 110.10), Section 110.6 (the package and the SDK's
files, D1 and D2), Table 269's first phase, and Section 38.4's last sentence (ASIO in the package, the MIT build).

Another session may have taken numbers or changed the text in the meantime, so it refuses unless the plan's highest
section, equation, table and figure are 110, 447, 270 and 346 and unless every replaced passage occurs exactly once;
then nothing is written. Keeps the plan's line endings.

    python insert_section110_9_10.py"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[1] / "framework_plan.md"
SECTION = (HERE / "section110_9_10.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")

EDITS = [
    # Section 110.3, step 7
    ("   the engine's work per packet is bounded and allocates nothing, which the checks must confirm by timing the "
     "callback\n   in every call.",
     "   the engine's work per packet allocates nothing, but two places in the fast demodulators do work that the half "
     "does\n   not bound (Section 110.10), and the checks must confirm the rest by timing the callback in every call."),
    # Section 110.6, first paragraph (D1)
    ("attribution of Section 110.5. Section 38.4 keeps the ASIO build out of the package for now. Whether a build with\n"
     "oneMKL (Section 94) may include ASIO needs MKL's licence read against GPLv3.",
     "attribution of Section 110.5. The user chose to put ASIO into the one package and to keep a build without ASIO "
     "and\nFFTW possible under the MIT licence alone (Section 110.9, D1), as Section 38.4 now says. Whether a build with "
     "oneMKL\n(Section 94) may include ASIO needs MKL's licence read against GPLv3."),
    # Section 110.6, second paragraph (D2)
    ("checks that `common/asio.h` is there (`engine/CMakeLists.txt`, lines 11 to 23). Under GPLv3 the source that goes "
     "with a\nbuild must include the SDK files it compiles, so the files either come into the repository or are "
     "fetched by the build\nwith a checksum, as the dependencies of the Linux build are (Table 270). Under GPLv3 the "
     "name and the logo are\noptional, \"but, if used, must comply with Steinberg's official trademark rules\" [L3, "
     "README]; `engine/README.md`\ncalls the logo required under both licences and would be corrected to that.",
     "checks that `common/asio.h` is there (`engine/CMakeLists.txt`, lines 11 to 23). Under GPLv3 the source that goes "
     "with a\nbuild must include the SDK files it compiles, and the user chose to keep them in the repository "
     "(Section 110.9, D2).\nUnder GPLv3 the name and the logo are optional, \"but, if used, must comply with "
     "Steinberg's official trademark rules\"\n[L3, README]; `engine/README.md` calls the logo required under both "
     "licences and would be corrected to that."),
    # Table 269, phase 1
    ("| 1. SDK and build | CMake compiles the SDK's host files under `ENGINE_WITH_ASIO` and defines a symbol for the "
     "code; the SDK files are fetched or added (Table 270); the licence files | The engine builds with and without "
     "the option, without warnings |",
     "| 1. SDK and build | The SDK's host files, with its licence, README and version, in `engine/third_party/asiosdk/` "
     "and its rule removed from `.gitignore` (D2, Section 110.9); CMake compiles them under `ENGINE_WITH_ASIO` and "
     "defines a symbol for the code; the package's licence files for GPLv3 once it carries ASIO (D1) | The engine "
     "builds with and without the option, without warnings; a build without ASIO and FFTW builds and passes the "
     "checks |"),
    # Section 38.4, the last sentence
    ("WebSocket handshake, and the spectrogram's colour maps, which their authors released under CC0. The ASIO build "
     "of the\nengine stays off in a package: with the Steinberg SDK under its GPLv3 option that build would have to be "
     "distributed\nunder GPLv3, which the MIT code allows but the package as a whole would then carry.",
     "WebSocket handshake, and the spectrogram's colour maps, which their authors released under CC0.\n\n"
     "Two components bring the GPL into the package. FFTW, with which the package's engine and gateway are linked\n"
     "(Section 73), is under the GPL, version 2 or later, so the package as a whole is distributed under the GPL\n"
     "(`licenses/README.txt`). The user also chose to put ASIO into the same package once the ASIO stream is built\n"
     "(Section 110.9, D1): the Steinberg SDK under its GPLv3 option then makes the package GPLv3 as a whole, which the "
     "MIT\ncode and FFTW's \"or later\" allow, and its `licenses/` folder gains the GPLv3 text and Steinberg's "
     "trademark sentence\n(Section 110.6). The program's own code stays under MIT. A build with `ENGINE_WITH_ASIO`, "
     "`ENGINE_FFTW` and\n`GATEWAY_FFTW` off, as they are unless set, uses pocketfft for the transforms, holds no GPL "
     "code and can be passed on\nunder the MIT licence with the notices above."),
]


def highest(text):
    sec = max(int(m) for m in re.findall(r"(?m)^## (\d+)\. ", text))
    eq = max(int(m) for m in re.findall(r"\\tag\{(\d+)\}", text))
    tab = max(int(m) for m in re.findall(r"(?m)^\*Table (\d+)\.", text))
    fig = max(int(m) for m in re.findall(r"(?m)^!\[Figure (\d+)\]", text))
    return sec, eq, tab, fig


def main():
    raw = PLAN.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    got = highest(text)
    if got != (110, 447, 270, 346):
        sys.exit(f"the plan's highest numbers are {got}, not (110, 447, 270, 346): nothing written")
    if "### 110.9 " in text or "### 110.10 " in text:
        sys.exit("Section 110.9 or 110.10 exists already: nothing written")
    for old, _ in EDITS:
        if text.count(old) != 1:
            sys.exit(f"{old[:60]!r} occurs {text.count(old)} times: nothing written")
    for old, new in EDITS:
        text = text.replace(old, new)
    text = text.rstrip("\n") + "\n\n" + SECTION + "\n"
    PLAN.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("plan Sections 110.9 and 110.10 appended, five passages made to agree; new highest:", highest(text))


if __name__ == "__main__":
    main()
