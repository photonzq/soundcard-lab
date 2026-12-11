"""engine/README.md, "Building and checking on Linux": the engine, the gateway and the checks as they now build and run
on Linux (framework plan, Section 37). Argument: the repository root."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "engine" / "README.md"
s = p.read_text(encoding="utf-8")
start = s.index("## Building and checking on Linux\n")
end = s.index("## Running\n", start)
new = """## Building and checking on Linux

From this folder, configure and build with the Linux presets. The default target builds the engine program and
`libshm_access.so`, the helper library of the Python checks; `diagnostics` builds the check programs:

```bash
cmake --preset linux-release
cmake --build --preset linux-release
cmake --build --preset linux-release --target diagnostics
```

Run the check programs, which need no sound card:

```bash
cd ~/soundcard-engine-build/linux-release && ./core_checks && ./command_checks && ./dsp_checks && ./meters_checks && ./pass_checks && ./platform_checks
```

The preset `linux-debug` builds without optimisation and `linux-tsan` with ThreadSanitizer.

### Running the engine on Linux

With no option the engine opens the first sound card exclusively, both ways, through its own ALSA device
(`hw:CARD=<card>,DEV=0`). PipeWire, or another sound server, must not be using that card then; PipeWire lets an idle card
go after a few seconds, and the engine says so if the card is busy. To share the card with the desktop instead, open
both streams through the sound server's default device:

```bash
~/soundcard-engine-build/linux-release/engine
```

```bash
~/soundcard-engine-build/linux-release/engine --capture-shared --render-shared
```

The cards and their devices are listed by `aplay -l` and `arecord -l` (package `alsa-utils`). At start the engine prints
whether its audio threads got real-time priority (`--rt-priority`, 80 by default, 0 for normal priority). Ctrl+C, or
`kill -INT` or `kill -TERM` of its process, stops it.

### The gateway on Linux

The gateway builds with its own presets in `../gateway`:

```bash
cd ../gateway && cmake --preset linux-release && cmake --build --preset linux-release
```

```bash
~/soundcard-gateway-build/linux-release/gateway
```

It listens on the machine itself (127.0.0.1, port 8765). To open the pages from another computer on the network, add
`--host 0.0.0.0`; the gateway asks for no password, so then every device on that network can control the instrument,
and the option belongs on a trusted network only. Without that option, an SSH tunnel reaches it from another computer
(`ssh -L 8765:127.0.0.1:8765 <user>@<machine>`, then open `http://127.0.0.1:8765/` there).

### The Python checks on Linux

The checks in `frontend/checks` need Python 3.10 or later with NumPy, SciPy, aiohttp and psutil, and the render checks a
headless Google Chrome or Chromium (`SCM_BROWSER` names another). They find the engine and the gateway in the preset
build folders above (`SCM_ENGINE_BIN` and `SCM_GATEWAY_BIN` name others). On Ubuntu or Debian:

```bash
sudo apt install -y python3-numpy python3-scipy python3-aiohttp python3-psutil
```

```bash
python3 ../frontend/checks/layout_check.py
```

Most live checks play a tone on the output and expect it on the input, so without a cable from the output to the input
they fail where they look for the tone; that is the missing loopback, not the port. The page logic checks
(`frontend/checks/*.js`) run with Node.js (`sudo apt install -y nodejs`).

"""
s = s[:start] + new + s[end:]
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
