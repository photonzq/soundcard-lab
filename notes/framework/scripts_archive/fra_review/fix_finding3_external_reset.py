"""Finding 3 of fra_impulse_review.md: an external trigger started right after Align delay published no impulse, since
fra_start_external left the alignment's align_only set (and the previous run's table, frame range, window request and
excitation). A shared reset, clear_run_outputs, now clears what a run leaves for the next on the same FraRun; every
start calls it, the alignment then setting align_only again, and the external start also clears the excitation (it has
none). dsp_checks: Align delay, then an external pulse on the same run, publishes the pulse with the new run's ID.
Usage: python fix_finding3_external_reset.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: {n} matches for {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, len(pairs), "edits")


edit("engine/src/fra_run.cpp", [
    ("const char* fra_start(FraRun& run, const FraSettings& cfg, Generator& staging, GenCommandQueue& queue,\n",
     "// What a run leaves for the next on the same FraRun, which the command loop keeps: its impulse and noise, its frame\n"
     "// range, its table, a window asked for, and whether it was an alignment, which publishes nothing. Every start clears\n"
     "// them; the excitation is cleared by the starts that make none, since fra_start fills it before this point. An\n"
     "// external trigger right after Align delay kept align_only and published no impulse (fra_impulse_review.md, 3).\n"
     "static void clear_run_outputs(FraRun& run) {\n"
     "    run.impulse.clear();\n"
     "    run.noise.clear();\n"
     "    run.first = run.end = 0;\n"
     "    run.table.clear();\n"
     "    run.want_from.store(-1, std::memory_order_relaxed);\n"
     "    run.align_only = false;\n"
     "}\n\n"
     "const char* fra_start(FraRun& run, const FraSettings& cfg, Generator& staging, GenCommandQueue& queue,\n"),
    ("    run.impulse.clear();\n"
     "    run.noise.clear();\n"
     "    run.first = run.end = 0;\n"
     "    run.table.clear();\n"
     "    run.want_from.store(-1, std::memory_order_relaxed);\n"
     "    run.align_only = false;\n"
     "    const uint32_t points = ",
     "    clear_run_outputs(run);\n"
     "    const uint32_t points = "),
    ("    run.impulse.clear();\n"
     "    run.noise.clear();\n"
     "    run.excitation.clear();\n"
     "    run.first = run.end = 0;\n"
     "    run.table.clear();\n"
     "    run.want_from.store(-1, std::memory_order_relaxed);\n"
     "    run.align_only = true;\n",
     "    clear_run_outputs(run);\n"
     "    run.excitation.clear();\n"
     "    run.align_only = true;  // an alignment publishes no result (fra_poll)\n"),
    ("    run.impulse.clear();\n"
     "    run.noise.clear();\n"
     "    run.rate = fs;\n"
     "    run.total = 3;\n",
     "    clear_run_outputs(run);  // align_only among them: the pulse's impulse is published (fra_poll)\n"
     "    run.excitation.clear();  // none: the device plays its own pulse\n"
     "    run.rate = fs;\n"
     "    run.total = 3;\n"),
    ("    // FraRun survives across commands. Only an alignment should suppress publication here.\n"
     "    // fra_start_external currently inherits align_only if an alignment was the preceding run.\n"
     "    if (!results || run.align_only) return;",
     "    // FraRun survives across commands: every start resets align_only (clear_run_outputs), the alignment's alone\n"
     "    // setting it again\n"
     "    if (!results || run.align_only) return;"),
])

CHECK = r'''
// An external trigger right after Align delay on the same run (fra_impulse_review.md, finding 3): its impulse is
// published, with the new run's ID, although the run before was an alignment, which publishes nothing.
static void check_external_after_align() {
    std::printf("FRA: an external trigger right after Align delay publishes its impulse (fra_impulse_review.md, 3)\n");
    const FraSettings cfg = {1000.0, 5000.0, -20.0, 0.07, 0.24, 5, 0, 0, -1, false, false, 0.0, 0.0, 0u, 0u, 0.0, 1u};
    const FraStreamKeys keys = {1, 2, 1, 1};
    FraLoop loop;
    FraRun run;
    uint64_t first = 0;
    const char* why = loop.align(run, cfg, 0.5, keys, &first);
    check("Align delay: complete (1 = yes)", why == nullptr && run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 2, 1000, 8192, req);
    const uint64_t res_bytes = results_layout_bytes(req, kLiveSlots);
    void* res = ::operator new(static_cast<size_t>(res_bytes), std::align_val_t(4096));
    std::memset(res, 0, static_cast<size_t>(res_bytes));
    results_init(res, res_bytes, req, kLiveSlots, 1);
    FraSettings ext = cfg;
    ext.swept = true;
    ext.excitation = 6;
    ext.low_hz = 100.0;
    ext.high_hz = 10000.0;
    ext.sweep_s = 5.0;  // the timeout
    ext.tail_s = 0.05;
    ext.trigger_level = 0.1;
    why = fra_start_external(run, ext, loop.in.v);
    check("external trigger: started (1 = no refusal)", why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    const uint64_t ext_id = run.id;
    // The input: silence written for a while, so that the run's first look at the ring comes before the pulse, then a
    // pulse of 0.5 on input 1 and the tail after it.
    std::vector<float> packet(2 * 240);
    uint64_t pulse_at = 0;
    for (int p = 0; p < 140; ++p) {
        std::fill(packet.begin(), packet.end(), 0.0f);
        if (p == 100) {
            pulse_at = ring_write_count(&loop.in.v.ring) + 10;
            packet[2 * 10] = 0.5f;
        }
        ring_write(&loop.in.v.ring, packet.data(), 240);
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    for (int k = 0; k < 500 && fra_active(run); ++k) std::this_thread::sleep_for(std::chrono::milliseconds(10));
    fra_poll(run, loop.q, res);
    check("external trigger: complete (1 = yes)", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
    ResultBuffer hdr;
    std::vector<float> vals(2 * kImpulseMaxFrames);
    const uint64_t number = results_read(res, kImpulseSlot, &hdr, vals.data(), vals.size());
    ImpulseResultInfo info{};
    std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
    check("external trigger: its impulse published (1 = a result in the slot)", number > 0 ? 1.0 : 0.0, 1.0, 0.0);
    check("  with the external run's ID (1 = yes)", number > 0 && info.run_id == ext_id ? 1.0 : 0.0, 1.0, 0.0);
    check("  the pulse at the trigger, 0.1 s from the first frame (value)",
          number > 0 && hdr.first_index + 4800 == pulse_at ? vals[4800] : -1.0, 0.5, 0.0);
    ::operator delete(res, std::align_val_t(4096));
}
'''

edit("engine/diagnostics/dsp_checks.cpp", [
    ("\nstatic void check_fra_alignment() {\n", CHECK + "\nstatic void check_fra_alignment() {\n"),
    ("    check_fra_alignment();\n    check_fra_dwell_per_point();\n",
     "    check_fra_alignment();\n    check_external_after_align();\n    check_fra_dwell_per_point();\n"),
])
