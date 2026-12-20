"""One-off edits of the step-5 clone (plan Section 110.17), run from its top folder, in the order they ran:

1. engine/diagnostics/asio_core_checks.cpp: each simulated half gets N + 1 words, and a switch without an output fills
   the extra word too, so that the check sees a core that writes beyond a half's samples;
2. engine/CMakeLists.txt: asio_core.cpp into engine_core, asio_stream.cpp into engine_win with ASIO;
   engine/diagnostics/CMakeLists.txt: asio_core_checks on every platform and in the diagnostics target;
   build.ps1 and build.sh: asio_core_checks in the check runners' lists (their CRLF kept);
3. engine/diagnostics/CMakeLists.txt: asio_stream_check with ENGINE_WITH_ASIO;
4. engine/diagnostics/README.md, BUILDING.md and engine/README.md: the new check and tool (additions only).

Each step refuses unless its anchors occur exactly once.

    python register_asio_stream_build.py <step 1 to 4>"""
import sys
from pathlib import Path


def edit(path, pairs, keep_crlf=True):
    p = Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{path}: an anchor occurs {s.count(a)} times: stopped")
        s = s.replace(a, b)
    if crlf and keep_crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))
    print(path, "crlf" if crlf and keep_crlf else "lf")


def step1():
    edit("engine/diagnostics/asio_core_checks.cpp", [
        ("    s->in_mem.assign(2 * static_cast<size_t>(I), std::vector<uint64_t>(s->N, 0));\n"
         "    s->out_mem.assign(2 * static_cast<size_t>(O), std::vector<uint64_t>(s->N, 0));\n",
         "    // a half's N samples of at most 8 bytes, and 8 bytes beyond them that the core must not write\n"
         "    s->in_mem.assign(2 * static_cast<size_t>(I), std::vector<uint64_t>(s->N + 1, 0));\n"
         "    s->out_mem.assign(2 * static_cast<size_t>(O), std::vector<uint64_t>(s->N + 1, 0));\n"),
        ("        for (uint32_t k = 0; k < O; ++k) std::memset(half_of(s->out_mem, k, h), 0xA5, N * sizeof(uint64_t));\n",
         "        for (uint32_t k = 0; k < O; ++k) std::memset(half_of(s->out_mem, k, h), 0xA5, (N + 1) * sizeof(uint64_t));\n"),
    ], keep_crlf=False)


def step2():
    edit("engine/CMakeLists.txt", [
        ("    src/sample.cpp\n    src/ingest.cpp\n", "    src/sample.cpp\n    src/ingest.cpp\n    src/asio_core.cpp\n"),
        ("        # The ASIO host (asio_host.h: the control thread, the driver list and a driver's description) and its probe\n"
         "        # (framework_plan.md, Section 110.12, step 4).\n"
         "        target_sources(engine_win PRIVATE src/asio_host.cpp)\n",
         "        # The ASIO host (asio_host.h: the control thread, the driver list and a driver's description) and its probe\n"
         "        # (framework_plan.md, Section 110.12, step 4), and the ASIO stream (asio_stream.h, step 5), whose work at each\n"
         "        # switch is the portable core's (asio_core.h, in engine_core).\n"
         "        target_sources(engine_win PRIVATE src/asio_host.cpp src/asio_stream.cpp)\n"),
    ], keep_crlf=False)
    edit("engine/diagnostics/CMakeLists.txt", [
        ("add_engine_diagnostic(filter_feed_tool engine_core)\n",
         "add_engine_diagnostic(filter_feed_tool engine_core)\n"
         "# The ASIO stream's work at each switch (asio_core.h; framework_plan.md, Section 110.12, step 5), with a simulated\n"
         "# driver: no SDK and no device needed.\n"
         "add_engine_diagnostic(asio_core_checks engine_core)\n"),
        ("spectrum_extras_checks triggered_average_checks meters_checks pass_checks zoom_checks mod_checks filter_feed_tool\n",
         "spectrum_extras_checks triggered_average_checks meters_checks pass_checks zoom_checks mod_checks filter_feed_tool "
         "asio_core_checks\n"),
    ], keep_crlf=False)
    edit("build.ps1", [('"pass_checks", "zoom_checks", "mod_checks", "platform_checks", "input_controls_checks"',
                        '"pass_checks", "zoom_checks", "mod_checks", "asio_core_checks", "platform_checks", '
                        '"input_controls_checks"')])
    edit("build.sh", [("pass_checks zoom_checks mod_checks platform_checks input_controls_checks",
                       "pass_checks zoom_checks mod_checks asio_core_checks platform_checks input_controls_checks")])


def step3():
    edit("engine/diagnostics/CMakeLists.txt", [(
        "    add_dependencies(diagnostics device_lister fft_demo loopback_probe sysfx_tool)\n",
        "    add_dependencies(diagnostics device_lister fft_demo loopback_probe sysfx_tool)\n"
        "    if(ENGINE_WITH_ASIO)\n"
        "        # The ASIO stream on a real driver (asio_stream.h; framework_plan.md, Section 110.12, step 5): silent outputs\n"
        "        # unless --noise is given.\n"
        "        add_engine_diagnostic(asio_stream_check engine_win)\n"
        "        add_dependencies(diagnostics asio_stream_check)\n"
        "    endif()\n")], keep_crlf=False)


def step4():
    edit("engine/diagnostics/README.md", [(
        "| `platform_checks` |",
        "| `asio_core_checks` | Checks the ASIO stream's work at each buffer switch (`asio_core.h`) with a simulated driver "
        "in a thread of its own: every sample type the stream converts, both ways, against the codes it wrote and the frames "
        "the output published; the times of Eq. (446) and the play positions in the block records; a jump of the position "
        "over missed periods, a burst of callbacks 3 us apart, a late callback, a change of the latencies, a position back "
        "and a restart; the output halves made silent when no output is attached. No SDK and no device needed |\n"
        "| `platform_checks` |"), (
        "| `loopback_probe` | Measures offset and stepped response between render and capture endpoints |\n",
        "| `loopback_probe` | Measures offset and stepped response between render and capture endpoints |\n"
        "| `asio_stream_check` | With `ENGINE_WITH_ASIO` only: runs the ASIO stream (`asio_stream.h`) on a driver for a few "
        "seconds with buffers for every channel, feeding rings in memory, and reports the callbacks and their work against "
        "the half, the frames in both rings, the jumps, the driver's messages and the spread of the time stamps; "
        "`--driver`, `--rate`, `--size`, `--seconds`. The outputs are silent unless `--noise DBFS` plays white noise on "
        "them, and then it measures the delay from each output to each input |\n")])
    edit("BUILDING.md", [(
        "and run `core_checks`, `command_checks`, `dsp_checks`, `fft_checks`, `meters_checks`, `pass_checks`, `zoom_checks`,\n"
        "`platform_checks` and `input_controls_checks`",
        "and run `core_checks`, `command_checks`, `dsp_checks`, `fft_checks`, `meters_checks`, `pass_checks`, `zoom_checks`,\n"
        "`asio_core_checks`, `platform_checks` and `input_controls_checks`")])
    edit("engine/README.md", [(
        "./pass_checks && ./zoom_checks && ./platform_checks\n",
        "./pass_checks && ./zoom_checks && ./asio_core_checks && ./platform_checks\n"), (
        "   Media Technologies GmbH.\" in the credits and documentation, and the ASIO logo in the dialog that switches ASIO on.\n",
        "   Media Technologies GmbH.\" in the credits and documentation, and the ASIO logo in the dialog that switches ASIO on.\n"
        "4. Built so far: the control thread, the driver list and the probe `asio_probe` (`--driver`, `--size`, `--rate`,\n"
        "   `--run SECONDS`), and the ASIO stream (`src/asio_stream.h`), whose work at each buffer switch is the portable core\n"
        "   `src/asio_core.h`. `asio_core_checks` checks the core with a simulated driver on every platform, and\n"
        "   `asio_stream_check` (in the diagnostics) runs the stream on a real driver. The engine does not use the stream yet.\n")])


if __name__ == "__main__":
    {"1": step1, "2": step2, "3": step3, "4": step4}[sys.argv[1]]()
