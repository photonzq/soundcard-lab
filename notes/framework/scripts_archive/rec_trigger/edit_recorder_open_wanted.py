"""recorder_main.cpp: the opening of a chosen stream taken out of record_main into open_wanted, with the same messages,
so that the armed mode (recording.md, Section 7) opens its streams the same way. Argument: the repository root."""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "gateway/recorder/recorder_main.cpp"
s = p.read_text(encoding="utf-8")
old = """        for (const std::string& want : wanted) {
            uint32_t direction;
            if (want == "input" || want == "filtered") direction = DIR_CAPTURE;
            else if (want == "output") direction = DIR_RENDER;
            else {
                say("no stream named " + py_repr_str(want) + " (input, output or filtered)");
                failed = true;
                break;
            }
            int slot = -1;
            uint32_t count = st.stream_count < kMaxStreams ? st.stream_count : kMaxStreams;
            for (uint32_t i = 0; i < count && slot < 0; ++i)
                if (st.streams[i].in_use && st.streams[i].direction == direction) slot = static_cast<int>(i);
            if (slot < 0) {
                say("the engine has no " + want + " stream");
                failed = true;
                break;
            }
            StreamMap* s = nullptr;
            std::string mapping = field_text(st.streams[slot].stream_mapping, sizeof(st.streams[slot].stream_mapping));
            if (want == "filtered") {  // the filtered stream beside the input's (interfaces.md, Section 20.2)
                size_t at = mapping.find("-str-");
                std::string name_f = at == std::string::npos ? mapping : mapping.substr(0, at) + "-flt-" +
                                                                             mapping.substr(at + 5);
                s = stream_open(name_f.c_str());
                if (s == nullptr) {
                    say("the engine has no filtered input stream");
                    failed = true;
                    break;
                }
            } else {
                StateFields now;  // the slot's mapping from the state record as it is now (Engine.stream)
                if (!engine_state(eng, &now) || !now.streams[slot].in_use) {
                    say("stream slot " + std::to_string(slot) + " is not in use");
                    failed = true;
                    break;
                }
                std::string m = field_text(now.streams[slot].stream_mapping, sizeof(now.streams[slot].stream_mapping));
                s = stream_open(m.c_str());
                if (s == nullptr) {
                    say(m + ": not a stream mapping of this layout");
                    failed = true;
                    break;
                }
            }
            const int64_t w"""
new = """        for (const std::string& want : wanted) {
            int slot = -1;
            StreamMap* s = open_wanted(eng, st, want, &slot);
            if (s == nullptr) {
                failed = true;
                break;
            }
            const int64_t w"""
assert s.count(old) == 1
s = s.replace(old, new)
helper_anchor = """struct Recording {
    StreamRecorder* r;
    int slot;
    StreamMap* map;
};"""
helper = """// The stream `want` names (input, output or filtered), opened, its slot in *slot; null after saying why.
static StreamMap* open_wanted(EngineLink* eng, const StateFields& st, const std::string& want, int* slot) {
    uint32_t direction;
    if (want == "input" || want == "filtered") direction = DIR_CAPTURE;
    else if (want == "output") direction = DIR_RENDER;
    else {
        say("no stream named " + py_repr_str(want) + " (input, output or filtered)");
        return nullptr;
    }
    *slot = -1;
    uint32_t count = st.stream_count < kMaxStreams ? st.stream_count : kMaxStreams;
    for (uint32_t i = 0; i < count && *slot < 0; ++i)
        if (st.streams[i].in_use && st.streams[i].direction == direction) *slot = static_cast<int>(i);
    if (*slot < 0) {
        say("the engine has no " + want + " stream");
        return nullptr;
    }
    StreamMap* s = nullptr;
    std::string mapping = field_text(st.streams[*slot].stream_mapping, sizeof(st.streams[*slot].stream_mapping));
    if (want == "filtered") {  // the filtered stream beside the input's (interfaces.md, Section 20.2)
        size_t at = mapping.find("-str-");
        std::string name_f = at == std::string::npos ? mapping : mapping.substr(0, at) + "-flt-" +
                                                                     mapping.substr(at + 5);
        s = stream_open(name_f.c_str());
        if (s == nullptr) say("the engine has no filtered input stream");
        return s;
    }
    StateFields now;  // the slot's mapping from the state record as it is now (Engine.stream)
    if (!engine_state(eng, &now) || !now.streams[*slot].in_use) {
        say("stream slot " + std::to_string(*slot) + " is not in use");
        return nullptr;
    }
    std::string m = field_text(now.streams[*slot].stream_mapping, sizeof(now.streams[*slot].stream_mapping));
    s = stream_open(m.c_str());
    if (s == nullptr) say(m + ": not a stream mapping of this layout");
    return s;
}

""" + helper_anchor
assert s.count(helper_anchor) == 1
s = s.replace(helper_anchor, helper)
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
