"""A fresh Linux machine, step by step: BUILDING.md gains the whole sequence (tools, real-time priority, the source, the
build, the start, a package to install), the CMake minimum (3.25, from the presets and CMakeLists) and PipeWire's
tools; the engine README's step 1 names both; README.md points to the sequence. Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, o[:80]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


FRESH = """## A fresh Linux machine, step by step

These steps take a fresh Ubuntu or Debian machine to a running program; Fedora, Arch and openSUSE differ only in the
package names of step 1, which `engine/README.md`, "Setting up a Linux machine", step 1, gives.

1. The build tools and libraries:

   ```bash
   sudo apt update
   sudo apt install -y build-essential cmake ninja-build git pkg-config libasound2-dev libdbus-1-dev libhdf5-dev
   ```

   CMake must be 3.25 or newer (`cmake --version`): Ubuntu 24.04 and Debian 12 have it, while Ubuntu 22.04's 3.22 is
   too old, and there `python3 -m pip install --user cmake` or Kitware's own package repository gives a newer one. The
   engine also runs PipeWire's tools `pw-dump`, `pw-cli` and `wpctl` (packages `pipewire-bin` and `wireplumber`), which a
   desktop installation has; without them the program still measures, and the engine names the missing tool and what is
   lost.

2. The right to give the audio threads real-time priority, once per machine; it applies from the next login, and a new
   SSH session counts as one:

   ```bash
   sudo usermod -aG audio "$USER"
   printf '@audio - rtprio 95\\n@audio - memlock unlimited\\n' | sudo tee /etc/security/limits.d/95-audio-rt.conf
   ```

3. The source:

   ```bash
   git clone https://github.com/photonzq/soundcard-lab.git
   cd soundcard-lab
   ```

4. The engine and the gateway, into `~/soundcard-engine-build/linux-release` and
   `~/soundcard-gateway-build/linux-release`:

   ```bash
   (cd engine && cmake --preset linux-release && cmake --build --preset linux-release)
   (cd gateway && cmake --preset linux-release && cmake --build --preset linux-release)
   ```

5. The start, from the clone's root:

   ```bash
   ./start.sh
   ```

   It starts both programs and opens `http://127.0.0.1:8765/` in the machine's browser (`--no-browser` on a machine
   without a screen). The gateway prints the addresses where other computers and phones open the page, since it
   listens on every network interface; `--local-only` keeps the page to this machine. `--shared` shares the sound card
   with the desktop's other programs; without it the engine opens the card exclusively. Ctrl+C stops both.

A development build runs from its clone: the gateway serves the pages from the clone's `frontend/web`, so the clone stays
where it is. To install a copy that runs on its own from any folder, build a package (below, "A package to
redistribute") and unpack it where it should live, for example in the home folder:

```bash
tar xzf ~/soundcard-package-build/linux/soundcardlab-<version>-linux-x86_64.tar.gz -C ~
~/soundcardlab-<version>-linux-x86_64/soundcardlab
```

Steps 3 to 6 of the engine README's machine set-up are optional: build folders on a larger drive, a headset microphone
the BIOS leaves undeclared, a math font for the formulas, and Wi-Fi power saving.

"""

patch("BUILDING.md", [
("""**Linux** (any mainstream 64-bit distribution): a C++20 compiler (gcc 10 or Clang 10 and newer), CMake, Ninja, git,
pkg-config, and the development files of ALSA, D-Bus and HDF5.""",
 """**Linux** (any mainstream 64-bit distribution): a C++20 compiler (gcc 10 or Clang 10 and newer), CMake 3.25 or newer,
Ninja, git, pkg-config, and the development files of ALSA, D-Bus and HDF5; "A fresh Linux machine, step by step" below
gives the whole sequence."""),
("""## A development build
""", FRESH + """## A development build
"""),
])

patch("engine/README.md", [
("""The programs need a compiler, CMake, Ninja, git and pkg-config, and the development files of ALSA (the audio layer),
D-Bus (the optional real-time service) and HDF5 (the gateway's HDF5 export).""",
 """The programs need a compiler, CMake 3.25 or newer, Ninja, git and pkg-config, and the development files of ALSA (the
audio layer), D-Bus (the optional real-time service) and HDF5 (the gateway's HDF5 export). Ubuntu 22.04's CMake 3.22 is
too old; `python3 -m pip install --user cmake` or Kitware's package repository gives a newer one. At run time the
engine also calls PipeWire's `pw-dump`, `pw-cli` and `wpctl` (packages `pipewire-bin` and `wireplumber` on Ubuntu and
Debian, `pipewire-utils` on Fedora), which a desktop installation has; without them it still measures and names the
missing tool."""),
])

patch("README.md", [
("""`BUILDING.md` builds the program from a clean computer on Windows and on Linux, starts a development build, builds the
packages,""",
 """`BUILDING.md` builds the program from a clean computer on Windows and on Linux (on Linux, "A fresh Linux machine, step
by step" goes from the packages to install to a running program), starts a development build, builds the packages,"""),
])
