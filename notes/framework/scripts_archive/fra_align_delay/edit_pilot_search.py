"""The pilot's search widened (framework_plan.md, Section 89.8): prepare_steps and fra_align_start take the run's
search through pilot_search (kFraPilotSearchExtraSeconds more, as far as the input ring holds it after the pilot, never
less than the search itself); the worker gets the widened search. Run from the repository's root."""
import pathlib

p = pathlib.Path("engine/src/fra_run.cpp")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")


def rep(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"expected one {old[:70]!r}, found {n}")
    s = s.replace(old, new)


rep('''// With `skip_pilot` (an alignment kept for these streams; framework_plan.md, Section 89) the schedule has no pilot:
// 0.10 s of silence, then the first step.
static const char* prepare_steps(const FraSettings& cfg, Generator& staging, const StreamViews& input,
                                 const StreamViews& output, uint64_t search, double amplitude, bool skip_pilot,''',
    '''// With `skip_pilot` (an alignment kept for these streams; framework_plan.md, Section 89) the schedule has no pilot:
// 0.10 s of silence, then the first step. Otherwise `search` becomes the pilot's search (pilot_search, Section 89.8).
static const char* prepare_steps(const FraSettings& cfg, Generator& staging, const StreamViews& input,
                                 const StreamViews& output, uint64_t& search, double amplitude, bool skip_pilot,''')
rep('''    if (pilot + search > input.ring.capacity - input.hdr->largest_write_frames ||
        pilot > output.ring.capacity - output.hdr->largest_write_frames)
        return fit("Buffers too short to align.");''',
    '''    if (!skip_pilot) search = pilot_search(search, pilot, input);
    if (pilot + search > input.ring.capacity - input.hdr->largest_write_frames ||
        pilot > output.ring.capacity - output.hdr->largest_write_frames)
        return fit("Buffers too short to align.");''')
rep('''    const uint64_t pilot = frames(seconds), gap = frames(0.10), ramp = frames(0.005);
    if (pilot > UINT32_MAX || pilot + search > input.ring.capacity - input.hdr->largest_write_frames ||''',
    '''    const uint64_t pilot = frames(seconds), gap = frames(0.10), ramp = frames(0.005);
    search = pilot_search(search, pilot, input);  // widened, as far as the ring holds it (Section 89.8)
    if (pilot > UINT32_MAX || pilot + search > input.ring.capacity - input.hdr->largest_write_frames ||''')
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("fra_run.cpp edited")

