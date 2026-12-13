"""A request for missing columns of the stepped table (the FRA status command's iargs[0]) now stays until a window
served it once, and a status command without one leaves it alone, so that two gateways on one engine do not clear each
other's request (plan Section 57). publish_result takes the window's first column explicitly. Run once from the
repository's root."""
from pathlib import Path


def patch(rel, pairs):
    p = Path(rel)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, s.count(a), a[:60])
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("patched", rel)


patch("engine/src/fra_run.cpp", [
    ("""// run, or RESF_PARTIAL by the worker while it measures. The window is the newest kFraWindowColumns columns, or those
// from the first column the gateway lacks (run.want_from) when it is behind (plan Section 57).
void publish_result(FraRun& run, bool impulse, uint32_t flags, FraResultInfo info) {
    if (!run.results) return;
    const auto columns = static_cast<uint32_t>(run.table.size());
    uint32_t first = columns > kFraWindowColumns ? columns - kFraWindowColumns : 0u;
    const int64_t want = run.want_from.load(std::memory_order_relaxed);
    if (want >= 0 && want < static_cast<int64_t>(first)) first = static_cast<uint32_t>(want);""",
     """// run, or RESF_PARTIAL by the worker while it measures. The window is the newest kFraWindowColumns columns, or those
// from `want`, the first column a gateway lacks, when that lies before them (plan Section 57).
void publish_result(FraRun& run, bool impulse, uint32_t flags, FraResultInfo info, int64_t want = -1) {
    if (!run.results) return;
    const auto columns = static_cast<uint32_t>(run.table.size());
    uint32_t first = columns > kFraWindowColumns ? columns - kFraWindowColumns : 0u;
    if (want >= 0 && want < static_cast<int64_t>(first)) first = static_cast<uint32_t>(want);"""),
    ("""            publish_result(run, false, RESF_PARTIAL, with_norm(run.info, have_anchor));""",
     """            // from the column a gateway asked for, if any (the request is served once)
            publish_result(run, false, RESF_PARTIAL, with_norm(run.info, have_anchor),
                           run.want_from.exchange(-1, std::memory_order_relaxed));"""),
    ("""void fra_want(FraRun& run, int64_t from, void* results) {
    run.want_from.store(from, std::memory_order_relaxed);
    // after the run (the worker joined): the command thread publishes the window asked for now
    if (from < 0 || !results || run.worker.joinable() || fra_active(run) || !run.impulse.empty() ||
        from >= static_cast<int64_t>(run.table.size()))
        return;
    const bool complete = run.state.load(std::memory_order_acquire) == FRA_COMPLETE;
    void* const held = run.results;
    run.results = results;
    publish_result(run, false, complete ? RESF_COMPLETE : RESF_PARTIAL, run.info);
    run.results = held;
}""",
     """void fra_want(FraRun& run, int64_t from, void* results) {
    if (from < 0) return;  // no request: one another gateway made stays until served
    if (run.worker.joinable() || fra_active(run)) {  // the worker's next window serves it
        run.want_from.store(from, std::memory_order_relaxed);
        return;
    }
    // after the run (the worker joined): the command thread publishes the window asked for now
    if (!results || !run.impulse.empty() || from >= static_cast<int64_t>(run.table.size())) return;
    const bool complete = run.state.load(std::memory_order_acquire) == FRA_COMPLETE;
    void* const held = run.results;
    run.results = results;
    publish_result(run, false, complete ? RESF_COMPLETE : RESF_PARTIAL, run.info, from);
    run.results = held;
}"""),
])
patch("engine/src/fra_run.h", [
    ("""    // The first column the gateway lacks (the FRA status command's iargs[0] - 1), -1 for none: the worker's next
    // window, or after the run the command thread's, starts there.""",
     """    // The first column a gateway lacks (the FRA status command's iargs[0] - 1), -1 for none: the worker's next window
    // starts there and clears it (after the run the command thread publishes that window at once)."""),
    ("""// The gateway's request from the FRA status command: `from` the first column of the stepped table it lacks, or -1.
// While the run measures, the worker's next window starts there; after it, the command thread publishes that window
// now (complete, or partial for a cancelled or failed run). Call after fra_poll.""",
     """// A gateway's request from the FRA status command: `from` the first column of the stepped table it lacks, or -1 for
// none, which leaves another gateway's request in place. While the run measures, the worker's next window starts
// there (once); after it, the command thread publishes that window now (complete, or partial for a cancelled or
// failed run). Call after fra_poll."""),
])
