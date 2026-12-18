"""engine/diagnostics/dsp_checks.cpp, the FRA alignment check's part 7 (framework_plan.md, Section 89.9): the clamp
fra_pilot_search with its extra given, 0 (the default, --pilot-search-s 0.5: the search alone) and 1.5 s
(--pilot-search-s 2); the 0.75 s path missed by default and found with 1.5 s more, the 2.1 s path missed with it. Run
from the repository's root."""
import pathlib

OLD = """    // 7. The pilot's search widened (Section 89.8): the run's search of 0.5 s (kSearch, 24000 frames) plus 1.5 s, 72000
    // frames, as far as the input ring holds it after the pilot, never below the search.
    {
        HeapStream ring19(kFs, uint64_t{1} << 19), ring16(kFs, uint64_t{1} << 16);  // largest write 480 frames
        check("fra_pilot_search: 0.35 s pilot, ring 2^19: 24000 + 72000 (frames)",
              static_cast<double>(fra_pilot_search(FraLoop::kSearch, pilot, ring19.v)), 96000.0, 0.0);
        check("fra_pilot_search: 9 s pilot, ring 2^19: what the ring holds after it, 524288 - 480 - 432000 (frames)",
              static_cast<double>(fra_pilot_search(FraLoop::kSearch, 432000, ring19.v)), 91808.0, 0.0);
        check("fra_pilot_search: 0.35 s pilot, ring 2^16: 65536 - 480 - 16800 (frames)",
              static_cast<double>(fra_pilot_search(FraLoop::kSearch, pilot, ring16.v)), 48256.0, 0.0);
        check("fra_pilot_search: 1.25 s pilot, ring 2^16: never below the search, 24000 (frames)",
              static_cast<double>(fra_pilot_search(FraLoop::kSearch, 60000, ring16.v)), 24000.0, 0.0);
    }
    {
        FraLoop far;
        far.delay = 36000;  // 0.75 s, past the 0.5 s search, inside the widened 2.0 s
        FraRun run2;
        uint64_t at = 0;
        const char* w = far.stepped(run2, cfg, {2, 1, 1, 1}, &at);
        check("a 0.75 s path: the stepped run completes (1 = yes)",
              w == nullptr && run2.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
        check("  its offset (frames; kAhead + 36000)", run2.info.offset_frames, 5000.0 + 36000.0, 0.01);
        check_alignment_table("  the 0.75 s path", run2, 0.5);
        FraLoop farther;
        farther.delay = 100800;  // 2.1 s, past 24000 + 72000 frames
        FraRun run3;
        w = farther.stepped(run3, cfg, {2, 2, 1, 1}, &at);
        check("a 2.1 s path, past the widened search: the run started (1 = no refusal)", w == nullptr ? 1.0 : 0.0, 1.0,
              0.0);
        check_fra_text("  the run's end", run3.message, "No alignment signal found.");
    }
"""

NEW = """    // 7. The pilot's search (Sections 89.8 and 89.9): the run's search of 0.5 s (kSearch, 24000 frames) widened by
    // FraRun::pilot_search_extra_s, the engine's --pilot-search-s less 0.5 s: 0 by default, 1.5 s (72000 frames) for
    // --pilot-search-s 2; as far as the input ring holds it after the pilot, never below the search.
    {
        HeapStream ring19(kFs, uint64_t{1} << 19), ring16(kFs, uint64_t{1} << 16);  // largest write 480 frames
        check("fra_pilot_search: by default (extra 0), 0.35 s pilot, ring 2^19: the search alone, 24000 (frames)",
              static_cast<double>(fra_pilot_search(FraLoop::kSearch, pilot, ring19.v, 0.0)), 24000.0, 0.0);
        check("fra_pilot_search: extra 1.5 s, 0.35 s pilot, ring 2^19: 24000 + 72000 (frames)",
              static_cast<double>(fra_pilot_search(FraLoop::kSearch, pilot, ring19.v, 1.5)), 96000.0, 0.0);
        check("fra_pilot_search: extra 1.5 s, 9 s pilot, ring 2^19: what the ring holds after it, 524288 - 480 - "
              "432000 (frames)",
              static_cast<double>(fra_pilot_search(FraLoop::kSearch, 432000, ring19.v, 1.5)), 91808.0, 0.0);
        check("fra_pilot_search: extra 1.5 s, 0.35 s pilot, ring 2^16: 65536 - 480 - 16800 (frames)",
              static_cast<double>(fra_pilot_search(FraLoop::kSearch, pilot, ring16.v, 1.5)), 48256.0, 0.0);
        check("fra_pilot_search: extra 1.5 s, 1.25 s pilot, ring 2^16: never below the search, 24000 (frames)",
              static_cast<double>(fra_pilot_search(FraLoop::kSearch, 60000, ring16.v, 1.5)), 24000.0, 0.0);
    }
    {
        FraLoop far;
        far.delay = 36000;  // 0.75 s, past the 0.5 s search, inside 2.0 s
        FraRun run1;  // the default: the search alone
        uint64_t at = 0;
        const char* w = far.stepped(run1, cfg, {2, 3, 1, 1}, &at);
        check("a 0.75 s path, by default: the run started (1 = no refusal)", w == nullptr ? 1.0 : 0.0, 1.0, 0.0);
        check_fra_text("  the run's end, the path past the 0.5 s search", run1.message, "No alignment signal found.");
        FraRun run2;
        run2.pilot_search_extra_s = 1.5;  // --pilot-search-s 2
        w = far.stepped(run2, cfg, {2, 1, 1, 1}, &at);
        check("a 0.75 s path, --pilot-search-s 2: the stepped run completes (1 = yes)",
              w == nullptr && run2.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
        check("  its offset (frames; kAhead + 36000)", run2.info.offset_frames, 5000.0 + 36000.0, 0.01);
        check_alignment_table("  the 0.75 s path", run2, 0.5);
        FraLoop farther;
        farther.delay = 100800;  // 2.1 s, past 24000 + 72000 frames
        FraRun run3;
        run3.pilot_search_extra_s = 1.5;
        w = farther.stepped(run3, cfg, {2, 2, 1, 1}, &at);
        check("a 2.1 s path, --pilot-search-s 2, past its search: the run started (1 = no refusal)",
              w == nullptr ? 1.0 : 0.0, 1.0, 0.0);
        check_fra_text("  the run's end", run3.message, "No alignment signal found.");
    }
"""

p = pathlib.Path("engine/diagnostics/dsp_checks.cpp")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
if s.count(OLD) != 1:
    raise SystemExit(f"part 7 found {s.count(OLD)} times")
s = s.replace(OLD, NEW)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("dsp_checks.cpp: part 7 replaced")
