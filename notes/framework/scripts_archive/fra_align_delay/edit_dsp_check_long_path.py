"""engine/diagnostics/dsp_checks.cpp, the FRA delay alignment check (framework_plan.md, Section 89.8): the loop's delay
becomes a member, so that a path of 0.75 s (beyond the run's search of 0.5 s, within it widened by 1.5 s) is found by a
stepped run end to end, and one of 2.1 s, beyond the widened search, is refused; fra_pilot_search's values for a ring of
2^19 and one of 2^16 frames. Run from the repository's root."""
import pathlib

p = pathlib.Path("engine/diagnostics/dsp_checks.cpp")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")


def rep(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"expected one {old[:70]!r}, found {n}")
    s = s.replace(old, new)


rep('''    double gain = 0.5, noise = 0.0;
    uint64_t state = 0x2545F4914F6CDD1Dull;''', '''    double gain = 0.5, noise = 0.0;
    uint64_t delay = kDelay;  // the path's delay in frames (a longer one for the search's checks, Section 89.8)
    uint64_t state = 0x2545F4914F6CDD1Dull;''')
rep('''                const double x = m >= kDelay ? line[m - kDelay] : 0.0;''',
    '''                const double x = m >= delay ? line[m - delay] : 0.0;''')

TAIL = '''    check("  its quality (sqrt(b / (1 + b)), scatter 1 / sqrt(144000) = 0.0026)", kept->quality,
          std::sqrt(1e-3 / (1.0 + 1e-3)), 0.008);
}'''
NEW = '''    check("  its quality (sqrt(b / (1 + b)), scatter 1 / sqrt(144000) = 0.0026)", kept->quality,
          std::sqrt(1e-3 / (1.0 + 1e-3)), 0.008);

    // 7. The pilot's search widened (Section 89.8): the run's search of 0.5 s (kSearch, 24000 frames) plus 1.5 s, 72000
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
}'''
rep(TAIL, NEW)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(p, "edited")
