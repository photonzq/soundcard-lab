"""Adds the section "Profiling" to frontend/README.md and the profiler to its Tools row: frontend/tools/perf_profile.py
and perf_sampler.py, the profiler of the pages in a headless browser with the engine and the gateway here or on another
computer. Skips when the section is there. Run from the repository root:

    python notes/framework/scripts_archive/perf/readme_profiling.py
"""
PATH = "frontend/README.md"
SECTION = '## Profiling\n\n`frontend/tools/perf_profile.py` measures what the pages cost, in a headless browser (Edge on Windows, Chrome or\nChromium elsewhere) driven over the DevTools protocol. For each page, over a window after a warm-up, it counts the\nWebSocket messages the page receives per kind (the text messages by their `type`, the binary ones by the kind in their\nheader) with their rate, bytes per second and arrival intervals; the animation frames in which a canvas was drawn,\nagainst all animation frames (the refresh rate one sees); canvas calls, DOM mutations and long tasks; the renderer\'s\nmain-thread time in script, layout and style, and its JS heap; the CPU and memory of the browser\'s processes and of the\nengine and the gateway. It also times the HTTP round trip to the gateway, and measures once with every page open at\nonce. Nothing is played. The results go to a JSON file and a table.\n\nWith the engine and the gateway started by the profiler on this computer:\n\n```powershell\n& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\tools\\perf_profile.py --local --json perf-local.json\n```\n\nWith the engine and the gateway running on another computer, reached over a cable or Wi-Fi: start them there, the\ngateway with `--host` set to that computer\'s address on the network you trust, then point the profiler at it.\n`--remote-cmd` is a command that runs Python on that computer with a script on its standard input; the profiler sends it\n`frontend/tools/perf_sampler.py` for each window, which reports the engine\'s and the gateway\'s CPU and memory there (it\nneeds psutil). The gateway asks for no password: on a network you do not trust, leave it on 127.0.0.1 and reach it\nthrough an SSH tunnel (`ssh -L 8765:127.0.0.1:8765 USER@HOST`, then `--url http://127.0.0.1:8765`).\n\n```bash\n~/soundcard-engine-build/linux-release/engine --capture-shared --no-render &\n~/soundcard-gateway-build/linux-release/gateway --host ADDRESS --port 8765 &\n```\n\n```powershell\n& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\tools\\perf_profile.py --url http://ADDRESS:8765 --remote-cmd "ssh USER@ADDRESS python3 -" --json perf-remote.json\n```\n\n`--pages main lockin` limits the pages (by name: main, generator, lockin, fra, sweeps, impedance, meters, files, filters, calibration), `--seconds` sets the window (15 s; a longer one shows the rare stalls of a\nwireless link), `--fps` the gateway\'s frame rate with `--local`, `--with-output` opens the output stream with `--local`,\nand `--gpu` lets the browser draw on the GPU; without it the canvases are drawn on the CPU, as in the checks, which\ncosts more than in a desktop browser. `python frontend/tools/perf_sampler.py 15` on the gateway\'s computer prints the\nengine\'s and the gateway\'s CPU and memory over 15 s by itself.\n'
TOOLS = '`perf_profile.py` and `perf_sampler.py`, the profiler of the pages, the gateway and the engine (below, Profiling); '
ANCHOR = "`make_icon_font.py`, which writes `web/fonts/scm-icons.woff2`"


def main():
    t = open(PATH, encoding="utf-8", newline="").read()
    if "## Profiling" in t:
        print("already there")
        return
    eol = "\r\n" if "\r\n" in t else "\n"
    t = t.rstrip("\r\n") + eol + eol + SECTION.replace("\n", eol)
    t = t.replace(ANCHOR, TOOLS + ANCHOR, 1)
    open(PATH, "w", encoding="utf-8", newline="").write(t)
    print("written")


if __name__ == "__main__":
    main()
