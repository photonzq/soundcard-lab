"""Follow-ups of the end-to-end test (framework_plan.md, Section 36.8), in both gateways:

1. The Files page's list of traces (`files.available`) names the swept impulse response (`fra_impulse`) and the gated
   response (`fra_gated`) when they exist, as `/api/trace` serves them and snapshots already keep them.
2. The page status: a time mismatch counts as a break in the input only beyond one per stream session, as the first
   discontinuity of a session already does not (the user's decision).
3. A recording's WAV download is sent as `audio/wav`, as the compiled gateway and both gateways' impulse WAV already do
   (the Python gateway's file response guessed `audio/x-wav`).

Argument: the repository root.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def patch(rel, edits):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{rel}: expected one match, found {n}: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(f"{rel}: {len(edits)} edits")


patch("frontend/scm_client/filesweb.py", [
    ('''        if gw.fra_result is not None:
            out.add("fra")
''',
     '''        if gw.fra_result is not None:
            out.add("fra")
        if getattr(gw, "impulse", None) is not None:  # the newest swept measurement's impulse response
            out.add("fra_impulse")
        if getattr(gw, "fra_gated", None) is not None:  # the newest gate a page applied to it
            out.add("fra_gated")
'''),
    ('''                await asyncio.get_running_loop().run_in_executor(None, X.export, str(side), None, "auto")
            return web.FileResponse(out, headers=attachment(out.name))''',
     '''                await asyncio.get_running_loop().run_in_executor(None, X.export, str(side), None, "auto")
            return web.FileResponse(out, headers={**attachment(out.name), "Content-Type": "audio/wav"})'''),
])

patch("gateway/src/files.cpp", [
    ('''    if (!fra_text().empty()) out.insert("fra");
''',
     '''    if (!fra_text().empty()) out.insert("fra");
    if (fra_impulse() != nullptr) out.insert("fra_impulse");  // the newest swept measurement's impulse response
    if ((g_check.fra_gated != nullptr && !g_check.fra_gated->empty()) || !fra_gated_json().empty())
        out.insert("fra_gated");  // the newest gate a page applied to it (as trace_fra_gated finds it)
'''),
])

patch("frontend/gateway.py", [
    ('''        # The first packet of every session carries the driver's discontinuity flag in shared mode, so only
        # discontinuities beyond one per session count as breaks.
        extra_disc = max(0, int(c["discontinuities"]) - max(1, int(c["session"])))
        warn = int(c["gap_events"]) + extra_disc + int(c["repeated_packets"]) + int(c["time_mismatches"]) + \\
            int(c["refused_packets"])''',
     '''        # The first packet of every session carries the driver's discontinuity flag in shared mode, and a stream's
        # first time stamps may not yet agree with its positions, so only discontinuities and time mismatches beyond
        # one per session count as breaks (interfaces.md, Section 8.4).
        per_session = max(1, int(c["session"]))
        extra_disc = max(0, int(c["discontinuities"]) - per_session)
        extra_tm = max(0, int(c["time_mismatches"]) - per_session)
        warn = int(c["gap_events"]) + extra_disc + int(c["repeated_packets"]) + extra_tm + int(c["refused_packets"])'''),
])

patch("gateway/src/gw_core.cpp", [
    ('''    // The first packet of every session carries the driver's discontinuity flag in shared mode, so only
    // discontinuities beyond one per session count as breaks.
    int64_t per_session = s.session > 1 ? static_cast<int64_t>(s.session) : 1;
    int64_t extra_disc = static_cast<int64_t>(s.discontinuities) - per_session;
    if (extra_disc < 0) extra_disc = 0;
    uint64_t warn = s.gap_events + static_cast<uint64_t>(extra_disc) + s.repeated_packets + s.time_mismatches +
                    s.refused_packets;''',
     '''    // The first packet of every session carries the driver's discontinuity flag in shared mode, and a stream's
    // first time stamps may not yet agree with its positions, so only discontinuities and time mismatches beyond one
    // per session count as breaks (interfaces.md, Section 8.4).
    int64_t per_session = s.session > 1 ? static_cast<int64_t>(s.session) : 1;
    int64_t extra_disc = static_cast<int64_t>(s.discontinuities) - per_session;
    if (extra_disc < 0) extra_disc = 0;
    int64_t extra_tm = static_cast<int64_t>(s.time_mismatches) - per_session;
    if (extra_tm < 0) extra_tm = 0;
    uint64_t warn = s.gap_events + static_cast<uint64_t>(extra_disc) + s.repeated_packets +
                    static_cast<uint64_t>(extra_tm) + s.refused_packets;'''),
])
