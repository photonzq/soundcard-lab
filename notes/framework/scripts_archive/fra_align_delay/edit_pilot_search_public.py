"""The clamp of the pilot's search made public for the checks (framework_plan.md, Section 89.8): pilot_search moved
out of the anonymous namespace as fra_pilot_search (declared in fra_run.h), its two callers renamed. Run after
edit_pilot_search.py, from the repository's root."""
import pathlib

p = pathlib.Path("engine/src/fra_run.cpp")
raw = p.read_bytes()
crlf = b"\r\n" in raw

s = raw.decode("utf-8").replace("\r\n", "\n")
block = '''// The frames over which a pilot of `pilot` frames is searched for (Section 89.8): the run's `search` widened by
// kFraPilotSearchExtraSeconds, shortened to what the input ring holds after the pilot, never below `search`.
uint64_t pilot_search(uint64_t search, uint64_t pilot, const StreamViews& input) {
    const uint64_t room = input.ring.capacity - input.hdr->largest_write_frames;
    const auto extra = static_cast<uint64_t>(std::llround(kFraPilotSearchExtraSeconds * input.hdr->sample_rate));
    const uint64_t fits = room > pilot ? room - pilot : 0;
    return std::max(search, std::min(search + extra, fits));
}

'''
if s.count(block) == 1:
    s = s.replace(block, "")
    anchor = "bool fra_excitation_reference(const Source& unfiltered, uint32_t rate, uint64_t frames, std::vector<float>& out) {"
    assert s.count(anchor) == 1
    public = ('''uint64_t fra_pilot_search(uint64_t search, uint64_t pilot, const StreamViews& input) {
    const uint64_t room = input.ring.capacity - input.hdr->largest_write_frames;
    const auto extra = static_cast<uint64_t>(std::llround(kFraPilotSearchExtraSeconds * input.hdr->sample_rate));
    const uint64_t fits = room > pilot ? room - pilot : 0;
    return std::max(search, std::min(search + extra, fits));
}

''')
    s = s.replace(anchor, public + anchor)
    s = s.replace("search = pilot_search(search, pilot, input);", "search = fra_pilot_search(search, pilot, input);")
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("fra_pilot_search made public")
