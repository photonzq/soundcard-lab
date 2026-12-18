"""race_audit.md, RACE-11: a release fence after the count store in ring_publish (engine/src/ring.h) and in
blocks_append (engine/src/block_log.h), so that a writer's next block cannot become visible before its previous count
on weakly ordered processors; a lossy reader that copied such frames and then read the older count would keep them.
x86 keeps stores in order, where the fence compiles to nothing.
Usage: python fix_race11_ring_fences.py <repository root>"""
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


edit("engine/src/ring.h", [
    ("""inline void ring_publish(Ring* r, uint64_t new_write_count) {
    r->counts->write_count.store(new_write_count, std::memory_order_release);
}""",
     """inline void ring_publish(Ring* r, uint64_t new_write_count) {
    r->counts->write_count.store(new_write_count, std::memory_order_release);
    // The writer's next samples must not become visible before this count: a lossy reader that copied them and then
    // loaded an older count would keep frames already overwritten (race_audit.md, RACE-11). The release store orders
    // only what came before it; this fence orders it before the stores that follow, as in seq_write_begin. x86 keeps
    // stores in order, and there it compiles to nothing.
    std::atomic_thread_fence(std::memory_order_release);
}"""),
])

edit("engine/src/block_log.h", [
    ("""    b->recs[c & b->mask] = *rec;
    b->count->store(c + 1, std::memory_order_release);
}""",
     """    b->recs[c & b->mask] = *rec;
    b->count->store(c + 1, std::memory_order_release);
    std::atomic_thread_fence(std::memory_order_release);  // the next record after this count (race_audit.md, RACE-11)
}"""),
])
