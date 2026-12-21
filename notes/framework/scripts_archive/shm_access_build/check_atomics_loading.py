"""frontend/scm_client/atomics.py with the helper library built by its own target (check_shm_targets.ps1): with
SCM_ENGINE_BIN naming that build's folder, a store, a load, a fetch-and-add and two compare-and-swaps on a local
buffer give the values they must; with SCM_ENGINE_BIN naming an empty folder and LOCALAPPDATA (HOME on Linux) one
without builds, the library is not found and the message names the ways to build it. No engine runs.

Usage: python check_atomics_loading.py <repository root> <folder holding the library> <empty folder>"""
import ctypes
import importlib
import os
import sys

root, libdir, empty = sys.argv[1:4]
sys.path.insert(0, os.path.join(root, "frontend"))
failed = 0


def check(what, value, ref):
    global failed
    ok = value == ref
    failed += not ok
    print(f"{what}: {value!r} (expected {ref!r}) {'ok' if ok else 'FAILED'}")


os.environ["SCM_ENGINE_BIN"] = libdir
from scm_client import atomics  # noqa: E402

buf = (ctypes.c_uint64 * 2)()
addr = ctypes.addressof(buf)
atomics.store_u64(addr, 41)
check("load after store", atomics.load_u64(addr), 41)
check("fetch_add returns the old value", atomics.fetch_add_u64(addr, 1), 41)
check("value after fetch_add", buf[0], 42)
check("cas_u64 with the right expected value", bool(atomics.cas_u64(addr, 42, 7)), True)
check("cas_u64 with a wrong expected value", bool(atomics.cas_u64(addr, 42, 9)), False)
check("value after the two cas", buf[0], 7)

os.environ["SCM_ENGINE_BIN"] = empty
os.environ["LOCALAPPDATA" if os.name == "nt" else "HOME"] = empty
atomics = importlib.reload(atomics)
try:
    atomics.library()
    message = "found"
except FileNotFoundError as e:
    message = str(e)
print("message:", message)
check("the message names the checks' build", "build.ps1 -Checks" in message and "target shm_access" in message, True)
print(f"checks failed: {failed}")
