"""race_audit.md, RACE-10: a command record is reserved with a compare-and-swap loop that checks the ring's room inside
the loop, so that two clients (the gateway and a Python client, say) that both see one free record cannot both take
it and land on the record the engine is executing.
- engine/src/command_ring.h: command_submit;
- engine/src/shm_access.cpp: scm_cas_u64, and the helper library's ABI version 2;
- frontend/scm_client/atomics.py: cas_u64, and version 2 required;
- frontend/scm_client/engine.py: Engine.command reserves with cas_u64.
Usage: python fix_race10_command_claim.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: {s.count(old)} occurrences of {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, "edited;", "CRLF" if crlf else "LF")


edit("engine/src/command_ring.h", [
    ("""    const uint64_t cap = v->hdr->record_capacity;
    if (v->hdr->reserved_count.load(std::memory_order_acquire) - v->hdr->done_count.load(std::memory_order_acquire) >=
        cap)
        return false;
    uint64_t i = v->hdr->reserved_count.fetch_add(1, std::memory_order_acq_rel);""",
     """    const uint64_t cap = v->hdr->record_capacity;
    // Reserve only while the ring has room, check and reservation in one step: two clients that both checked before
    // either reserved could otherwise take the record the engine is executing (race_audit.md, RACE-10). A stale
    // done_count only makes the ring look fuller.
    uint64_t i = v->hdr->reserved_count.load(std::memory_order_acquire);
    for (;;) {
        if (i - v->hdr->done_count.load(std::memory_order_acquire) >= cap) return false;
        if (v->hdr->reserved_count.compare_exchange_weak(i, i + 1, std::memory_order_acq_rel,
                                                         std::memory_order_acquire))
            break;
    }"""),
])

edit("engine/src/shm_access.cpp", [
    ("""SCM_EXPORT uint32_t scm_abi_version() { return 1; }""",
     """// 2: scm_cas_u64 added (race_audit.md, RACE-10)
SCM_EXPORT uint32_t scm_abi_version() { return 2; }"""),
    ("""SCM_EXPORT uint64_t scm_fetch_add_u64(void* p, uint64_t v) { return a64(p)->fetch_add(v, std::memory_order_acq_rel); }
""",
     """SCM_EXPORT uint64_t scm_fetch_add_u64(void* p, uint64_t v) { return a64(p)->fetch_add(v, std::memory_order_acq_rel); }

SCM_EXPORT int scm_cas_u64(void* p, uint64_t expected, uint64_t desired) {
    return a64(p)->compare_exchange_strong(expected, desired, std::memory_order_acq_rel) ? 1 : 0;
}
"""),
])

edit("frontend/scm_client/atomics.py", [
    ("""            lib.scm_cas_u32.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32]
            lib.scm_cas_u32.restype = ctypes.c_int
            lib.scm_fence.restype = None
            if lib.scm_abi_version() != 1:
                raise RuntimeError(f"{path}: unexpected helper library version")""",
     """            lib.scm_cas_u32.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32]
            lib.scm_cas_u32.restype = ctypes.c_int
            lib.scm_fence.restype = None
            # version 2 adds scm_cas_u64, which Engine.command reserves a command record with
            if lib.scm_abi_version() != 2:
                raise RuntimeError(f"{path}: unexpected helper library version {lib.scm_abi_version()} (want 2); "
                                   "rebuild the engine")
            lib.scm_cas_u64.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_uint64]
            lib.scm_cas_u64.restype = ctypes.c_int"""),
    ("""def cas_u32(address, expected, desired):
    return library().scm_cas_u32(address, expected, desired) == 1
""",
     """def cas_u32(address, expected, desired):
    return library().scm_cas_u32(address, expected, desired) == 1


def cas_u64(address, expected, desired):
    return library().scm_cas_u64(address, expected, desired) == 1
"""),
])

edit("frontend/scm_client/engine.py", [
    ("""            t0 = time.monotonic()
            while atomics.load_u64(reserved) - atomics.load_u64(done) >= self.record_capacity:
                if time.monotonic() - t0 > timeout:
                    raise TimeoutError("command ring full")
                time.sleep(0.001)
            number = atomics.fetch_add_u64(reserved, 1)""",
     """            t0 = time.monotonic()
            # reserve only while the ring has room, check and reservation in one step, as command_submit does
            # (race_audit.md, RACE-10)
            while True:
                number = atomics.load_u64(reserved)
                if number - atomics.load_u64(done) < self.record_capacity and \\
                        atomics.cas_u64(reserved, number, number + 1):
                    break
                if time.monotonic() - t0 > timeout:
                    raise TimeoutError("command ring full")
                time.sleep(0.001)"""),
])
