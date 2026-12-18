"""engine/diagnostics/dsp_checks.cpp, the FRA alignment check's loop (framework_plan.md, Section 89.8): the check's
writer stops 400000 frames after a run's start, less than its rings hold (524288 frames) and more than any of its runs
needs (about 250000), so that no frame a run reads can be overwritten however late its worker reads on a busy computer;
it then waits up to 30 s for the run's end. One full check run failed in dsp_checks while other sessions built on the
same computer, and passed alone. Run from the repository's root."""
import pathlib

p = pathlib.Path("engine/diagnostics/dsp_checks.cpp")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
old = '''    // Both streams run until the run ends (at most 25 times faster than real time, so that the worker keeps up), then
    // the run's worker is joined.
    void drive(FraRun& run) {
        for (int k = 0; k < 2000 && fra_active(run); ++k) {
            advance(2400);
            std::this_thread::sleep_for(std::chrono::milliseconds(2));
        }
        for (int k = 0; k < 300 && fra_active(run); ++k) std::this_thread::sleep_for(std::chrono::milliseconds(10));
        fra_poll(run, q, nullptr);
    }'''
new = '''    // Both streams run until the run ends, at most 25 times faster than real time and at most 400000 frames past the
    // run's start: less than the rings hold, so that no frame the run reads is overwritten however late its worker reads
    // on a busy computer, and more than any run here needs. Then the run's worker is joined (waited for up to 30 s).
    void drive(FraRun& run) {
        const uint64_t from = ring_write_count(&out.v.ring);
        for (int k = 0; k < 2000 && fra_active(run) && ring_write_count(&out.v.ring) - from < 400000; ++k) {
            advance(2400);
            std::this_thread::sleep_for(std::chrono::milliseconds(2));
        }
        for (int k = 0; k < 3000 && fra_active(run); ++k) std::this_thread::sleep_for(std::chrono::milliseconds(10));
        fra_poll(run, q, nullptr);
    }'''
if s.count(old) != 1:
    raise SystemExit("drive() not found once")
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(p, "edited")
