import sys, pathlib
p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
cut = [
"""// Windows' volume settings of a stream's endpoint (interfaces.md Section 22.1).
struct VolumeReading {
    bool known;     // the endpoint's volume could be read
    bool mute;
    bool hardware;  // ENDPOINT_HARDWARE_SUPPORT_VOLUME
    double db;      // master volume level, dB
    double scalar;  // the same on the 0 to 1 slider scale
};

""",
"""enum LoopEnd { LOOP_STOPPED = 0, LOOP_DEVICE_LOST = 1, LOOP_ERROR = 2 };

""",
"""struct RenderLoopConfig {
    uint64_t queue_frames;      // timer-driven and shared event-driven: frames kept queued ahead of the device
    uint64_t tolerance_frames;  // how far the play position may run ahead of the frames written before it counts
                                // as an underrun (allows for position jitter)
    uint32_t stall_after_ms;    // debug: hold the render thread once, this long after the start (0: never)
    uint32_t stall_ms;
};

""",
]
for c in cut:
    assert s.count(c) == 1, c[:40]
    s = s.replace(c, "")
p.write_text(s, encoding="utf-8", newline="\n")
q = pathlib.Path(sys.argv[2])
t = q.read_text(encoding="utf-8")
old_dev = t[t.index("struct DeviceInfo {"):t.index("};", t.index("struct DeviceInfo {")) + 3]
old_fs = t[t.index("struct FormatSupport {"):t.index("};", t.index("struct FormatSupport {")) + 3]
t = t.replace(old_dev + "\n", "").replace(old_fs + "\n", "")
t = t.replace('#include "sample.h"\n', '#include "sample.h"\n#include "stream_types.h"\n')
q.write_text(t, encoding="utf-8", newline="\n")
