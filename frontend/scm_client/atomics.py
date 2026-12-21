"""Atomic loads, stores, fetch-and-add and compare-and-swap on shared memory, through the engine's helper library
(shm_access.dll on Windows, libshm_access.so on Linux; notes/framework/interfaces.md, Section 7), which Python cannot
do on its own.

The library is built with the engine's check programs (the target diagnostics: build.ps1 -Checks, build.sh --checks)
or by its name (the target shm_access), not by the default target. It is looked for in the folder named by the
environment variable SCM_ENGINE_BIN, then in the engine's build trees: %LOCALAPPDATA%\\soundcard-engine-build on
Windows, ~/soundcard-engine-build on Linux."""
import ctypes
import os
from pathlib import Path

_lib = None


LIBRARY = "shm_access.dll" if os.name == "nt" else "libshm_access.so"


def _candidates():
    env = os.environ.get("SCM_ENGINE_BIN")
    if env:
        yield Path(env) / LIBRARY
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", "")) / "soundcard-engine-build"
        presets = ("msvc-release", "msvc-debug", "msvc-asan")
    else:
        root = Path.home() / "soundcard-engine-build"
        presets = ("linux-release", "linux-debug", "linux-tsan")
    for name in presets:
        yield root / name / LIBRARY


def library():
    global _lib
    if _lib is not None:
        return _lib
    for path in _candidates():
        if path.is_file():
            lib = ctypes.CDLL(str(path))
            lib.scm_abi_version.restype = ctypes.c_uint32
            lib.scm_load_u64.argtypes = [ctypes.c_void_p]
            lib.scm_load_u64.restype = ctypes.c_uint64
            lib.scm_store_u64.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
            lib.scm_store_u64.restype = None
            lib.scm_fetch_add_u64.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
            lib.scm_fetch_add_u64.restype = ctypes.c_uint64
            lib.scm_load_u32.argtypes = [ctypes.c_void_p]
            lib.scm_load_u32.restype = ctypes.c_uint32
            lib.scm_store_u32.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
            lib.scm_store_u32.restype = None
            lib.scm_cas_u32.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32]
            lib.scm_cas_u32.restype = ctypes.c_int
            lib.scm_fence.restype = None
            # version 2 adds scm_cas_u64, which Engine.command reserves a command record with
            if lib.scm_abi_version() != 2:
                raise RuntimeError(f"{path}: unexpected helper library version {lib.scm_abi_version()} (want 2); "
                                   "rebuild the engine")
            lib.scm_cas_u64.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_uint64]
            lib.scm_cas_u64.restype = ctypes.c_int
            _lib = lib
            return lib
    raise FileNotFoundError(f"{LIBRARY} not found: the engine's build makes it with its check programs; build them "
                            "(build.ps1 -Checks, build.sh --checks) or the target shm_access, or set SCM_ENGINE_BIN "
                            "to a folder that holds it")


def load_u64(address):
    return library().scm_load_u64(address)


def store_u64(address, value):
    library().scm_store_u64(address, value)


def fetch_add_u64(address, value):
    return library().scm_fetch_add_u64(address, value)


def load_u32(address):
    return library().scm_load_u32(address)


def store_u32(address, value):
    library().scm_store_u32(address, value)


def cas_u32(address, expected, desired):
    return library().scm_cas_u32(address, expected, desired) == 1


def cas_u64(address, expected, desired):
    return library().scm_cas_u64(address, expected, desired) == 1


def fence():
    library().scm_fence()
