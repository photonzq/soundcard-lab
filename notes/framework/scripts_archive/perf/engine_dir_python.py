"""frontend/scm_client/engine.py: process_running(pid), and Engine.connect refusing an engine whose process does not run
(a crashed engine's leftover mappings on Linux, or a directory naming process 0, which an engine writes when it stops),
as the gateway does (interfaces.md, Section 2, rule 5).

    python engine_dir_python.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "frontend/scm_client/engine.py"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
pairs = [
("""class EngineGone(Exception):""", """def process_running(pid):
    \"\"\"Whether a process of this number runs: on Windows its handle's exit code, elsewhere signal 0 (a process of
    another user counts too). Number 0, which an engine writes into its directory when it stops, never runs.\"\"\"
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
        k32.CloseHandle.argtypes = (wintypes.HANDLE,)
        h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = wintypes.DWORD()
            return bool(k32.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259  # STILL_ACTIVE
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class EngineGone(Exception):"""),
("""        self.pid = int(d["engine_pid"])
        try:
            self.ctl = Mapping(_text(bytes(d["control_mapping"])))""",
 """        self.pid = int(d["engine_pid"])
        # A crashed engine leaves its mappings behind on Linux, and an engine that stopped leaves process number 0 in a
        # directory a client still holds: neither is an engine to attach to (interfaces.md, Section 2, rule 5).
        if not process_running(self.pid):
            raise EngineGone("the engine named in the directory has stopped")
        try:
            self.ctl = Mapping(_text(bytes(d["control_mapping"])))"""),
]
for old, new in pairs:
    if new in s:
        continue
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", p)
