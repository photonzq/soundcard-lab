"""The programs the checks start and the folders they look in, on Windows and on Linux (notes/framework/framework_plan.md,
Section 37.5): the engine and its helper programs from the engine's preset build trees, the compiled gateway from its
own, the recorder's status folder, and the headless browser of the render checks (Microsoft Edge on Windows, Google
Chrome or Chromium on Linux).

Environment variables override the search: SCM_ENGINE_BIN (the folder of the engine program), SCM_GATEWAY_BIN (the
gateway program or its folder, gateway_cmd.py) and SCM_BROWSER (the browser program)."""
import os
import shutil
import subprocess
from pathlib import Path

WINDOWS = os.name == "nt"
EXE = ".exe" if WINDOWS else ""
ENGINE = "engine" + EXE
GATEWAY = "gateway" + EXE
RECORDER = "recorder" + EXE
PRESETS = ("msvc-release", "msvc-debug", "msvc-asan") if WINDOWS else ("linux-release", "linux-debug", "linux-tsan")


def program(name):
    """A program's file name on this system: name.exe on Windows, name on Linux."""
    return name + EXE


def build_root(kind):
    """The folder of the preset builds of kind "engine" or "gateway": %LOCALAPPDATA%\\soundcard-<kind>-build on
    Windows, ~/soundcard-<kind>-build on Linux."""
    if WINDOWS:
        return Path(os.environ.get("LOCALAPPDATA", "")) / f"soundcard-{kind}-build"
    return Path.home() / f"soundcard-{kind}-build"


def engine_dir():
    """The folder of the engine program: SCM_ENGINE_BIN, else the first preset build that holds it."""
    env = os.environ.get("SCM_ENGINE_BIN")
    if env:
        return Path(env)
    for name in PRESETS:
        if (build_root("engine") / name / ENGINE).is_file():
            return build_root("engine") / name
    raise FileNotFoundError(f"{ENGINE} not found; build the engine with its presets or set SCM_ENGINE_BIN")


def engine_tool(name):
    """A program of the engine's build (layout_dump, the check programs) beside the engine program."""
    env = os.environ.get("SCM_ENGINE_BIN")
    if env:
        return Path(env) / program(name)
    for preset in PRESETS:
        p = build_root("engine") / preset / program(name)
        if p.is_file():
            return p
    raise FileNotFoundError(f"{program(name)} not found; build the engine's diagnostics or set SCM_ENGINE_BIN")


def gateway_tool(name):
    """A program of the gateway's build (its check programs, such as fra_check) beside the gateway program: in the
    folder SCM_GATEWAY_BIN names, or the folder of the program it names, else in the first preset build that holds
    it."""
    env = os.environ.get("SCM_GATEWAY_BIN")
    if env:
        p = Path(env)
        return (p if p.is_dir() else p.parent) / program(name)
    for preset in PRESETS:
        p = build_root("gateway") / preset / program(name)
        if p.is_file():
            return p
    raise FileNotFoundError(f"{program(name)} not found; build the gateway's check programs or set SCM_GATEWAY_BIN")


def engines_running():
    """How many engine programs of this user run (a check refuses to start a second one)."""
    if WINDOWS:
        out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {ENGINE}", "/FO", "CSV", "/NH"], capture_output=True,
                             text=True).stdout
        return out.count(ENGINE)
    r = subprocess.run(["pgrep", "-x", "-u", str(os.getuid()), ENGINE], capture_output=True, text=True)
    return len(r.stdout.split())


def recorder_registry():
    """The recorder's status folder (interfaces.md, Sections 15.5 and 27.5)."""
    if WINDOWS:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home())
        return Path(base) / "soundcard-recorder"
    base = os.environ.get("XDG_RUNTIME_DIR") or str(Path.home() / ".local" / "state")
    return Path(base) / "soundcard-recorder"


def browser():
    """The headless browser of the render checks: SCM_BROWSER, else Edge on Windows and Chrome or Chromium on Linux."""
    env = os.environ.get("SCM_BROWSER")
    if env:
        return Path(env)
    if WINDOWS:
        return Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Microsoft" / "Edge" / \
            "Application" / "msedge.exe"
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return Path(found)
    return Path("google-chrome")


# Flags the render checks add on this system. On Linux Chrome otherwise asks the desktop's keyring (over D-Bus) for the
# key of its cookie store; in an SSH session the keyring is locked and every request of the page waits for it. The
# check's profile is temporary, so its own store is enough.
BROWSER_FLAGS = [] if WINDOWS else ["--password-store=basic"]

# The names a browser's processes run under, for ending those of a check's temporary profile.
BROWSER_PROCESSES = ("msedge.exe",) if WINDOWS else ("chrome", "chromium", "chromium-browser")
