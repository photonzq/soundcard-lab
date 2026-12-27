"""The low-latency mode for shared streams on Android, as the user chose it: a checkbox in the Settings dialog, on by
default (framework_plan.md, Section 159.32, choice 2, and the note of its build). Edits, each an exact text that must
occur once:

- engine/src/stream_types.h: StreamConfig's low_latency;
- engine/src/aaudio_stream.cpp: a shared timer-driven stream in AAudio's low-latency mode when low_latency is set;
- engine/src/shm_layout.h: the reserved word reserved_v5 named low_latency_asked;
- engine/src/command_ring.h: code 101, CMD_STREAM_LATENCY;
- engine/apps/engine_main.cpp: the flag kept for both directions (on by default), passed to every stream opened,
  shown in the streams' status, and set by code 101;
- gateway/src/generator.cpp: the page message {type: "latency", low_latency} sent as code 101;
- gateway/src/gw_core.cpp: the streams' state with low_latency;
- frontend/web/settings.js: the checkbox under the audio interface's lists on Android, from the streams' status, and
  on a change the message, then the shared streams that are open reopened.

Writes nothing unless every text is found exactly once; keeps each file's line endings. Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

EDITS = {
    "engine/src/stream_types.h": [
        ("""    uint32_t rt_priority;    // Linux: the SCHED_FIFO priority of the loop's thread, 0 for normal scheduling. Windows
                             // raises the loop's thread to MMCSS's "Pro Audio" task instead and ignores it.
};
""", """    uint32_t rt_priority;    // Linux: the SCHED_FIFO priority of the loop's thread, 0 for normal scheduling. Windows
                             // raises the loop's thread to MMCSS's "Pro Audio" task instead and ignores it.
    bool low_latency;        // Android: a shared stream in AAudio's low-latency performance mode (code 101, the
                             // Settings dialog's checkbox, on by default); the other systems ignore it
};
"""),
    ],
    "engine/src/aaudio_stream.cpp": [
        ("""    // What is asked. An exclusive stream exists only in the low-latency performance mode (MMAP); a shared
    // timer-driven stream takes the ordinary mode, with its larger buffers. Shared mode converts to float as the
    // other systems' shared modes do; exclusive mode takes the device's own format unless one is asked for.
    const aaudio_sharing_mode_t want_sharing = exclusive ? AAUDIO_SHARING_MODE_EXCLUSIVE : AAUDIO_SHARING_MODE_SHARED;
    const aaudio_performance_mode_t want_perf =
        exclusive || event ? AAUDIO_PERFORMANCE_MODE_LOW_LATENCY : AAUDIO_PERFORMANCE_MODE_NONE;
""", """    // What is asked. An exclusive stream exists only in the low-latency performance mode (MMAP). A shared
    // timer-driven stream takes it too while the Settings dialog's checkbox asks for it, as by default (low_latency,
    // code 101), else the ordinary mode, whose larger buffers cost about one burst of 100 ms more after AAudio's
    // buffer (framework_plan.md, Section 159.32). Shared mode converts to float as the other systems' shared modes do;
    // exclusive mode takes the device's own format unless one is asked for.
    const aaudio_sharing_mode_t want_sharing = exclusive ? AAUDIO_SHARING_MODE_EXCLUSIVE : AAUDIO_SHARING_MODE_SHARED;
    const aaudio_performance_mode_t want_perf = exclusive || event || cfg->low_latency
                                                    ? AAUDIO_PERFORMANCE_MODE_LOW_LATENCY
                                                    : AAUDIO_PERFORMANCE_MODE_NONE;
"""),
    ],
    "engine/src/shm_layout.h": [
        ("""    uint32_t reserved_v5;
""", """    // Android: 1 while shared streams are asked in AAudio's low-latency performance mode (code 101, the Settings
    // dialog's checkbox, on by default). In the word that was reserved here: readers that do not know it read no field
    // there; 0 on the other systems.
    uint32_t low_latency_asked;
"""),
    ],
    "engine/src/command_ring.h": [
        ("""                               // 0: as before); args[1]: the buffer to ask, as for code 60
""", """                               // 0: as before); args[1]: the buffer to ask, as for code 60
    CMD_STREAM_LATENCY = 101,  // iargs[0]: 1 shared streams in AAudio's low-latency performance mode, 0 in its
                               // ordinary mode (Android, on by default; the other systems keep it and ignore it); a
                               // shared stream takes it when it next opens, so the pages reopen those that are open
"""),
    ],
    "engine/apps/engine_main.cpp": [
        ("""static double g_buffer_req[2] = {0.0, 0.0};
""", """static double g_buffer_req[2] = {0.0, 0.0};
// Shared streams in AAudio's low-latency performance mode, for both directions (code 101, the Settings dialog's
// checkbox; on by default, the user's choice); the other systems ignore it (StreamConfig).
static bool g_low_latency_req = true;
"""),
        ("""    sc.rt_priority = o.rt_priority;
    return audio_open(ws, &sc, err, errlen) == 0;
""", """    sc.rt_priority = o.rt_priority;
    sc.low_latency = g_low_latency_req;
    return audio_open(ws, &sc, err, errlen) == 0;
"""),
        ("""    st->buffer_asked_us = asked_us >= 4294967295.0 ? 4294967295u : static_cast<uint32_t>(std::llround(asked_us));
}
""", """    st->buffer_asked_us = asked_us >= 4294967295.0 ? 4294967295u : static_cast<uint32_t>(std::llround(asked_us));
#ifdef __ANDROID__
    st->low_latency_asked = g_low_latency_req ? 1u : 0u;  // code 101 (shm_layout.h)
#endif
}
"""),
        ("""    case CMD_OUTPUT_REOPEN: return "OUTPUT_REOPEN";
""", """    case CMD_OUTPUT_REOPEN: return "OUTPUT_REOPEN";
    case CMD_STREAM_LATENCY: return "STREAM_LATENCY";
"""),
        ("""            case CMD_OUTPUT_REOPEN: {
                if (fra.worker.joinable()) {
""", """            case CMD_STREAM_LATENCY: {  // shared streams in AAudio's low-latency mode, or not (command_ring.h)
                const int64_t v = r->iargs[0];
                if (v != 0 && v != 1) {
                    fail(r, &status, 3, "low latency: 0 or 1");
                    break;
                }
                g_low_latency_req = v == 1;
#ifdef __ANDROID__
                // the streams' status says so at once; each shared stream takes it when it next opens
                for (uint32_t i = 0; i < kMaxStreams; ++i) {
                    StreamStatus* s = host_status(&host, static_cast<int>(i));
                    if (s->in_use) s->low_latency_asked = v == 1 ? 1u : 0u;
                }
                host_publish_state(&host);
#endif
                reply(r, 0, v == 1 ? "shared streams in low-latency mode" : "shared streams in the ordinary mode");
                break;
            }
            case CMD_OUTPUT_REOPEN: {
                if (fra.worker.joinable()) {
"""),
    ],
    "gateway/src/generator.cpp": [
        ("""// List the endpoints again (code 63), for example after a device was plugged in.
static void devices_message(const Msg* m) {
""", """// Page message {type: "latency", low_latency: true or false}: shared streams in AAudio's low-latency performance mode
// on Android, or in its ordinary mode (code 101, the Settings dialog's checkbox). The engine keeps it for the streams
// it opens next; the page then reopens the shared streams that are open, as for any choice of the dialog.
static void latency_message(const Msg* m) {
    if (!G->engine) return;
    yyjson_val* v = mget(m, "low_latency");
    if (v == nullptr || !yyjson_is_bool(v)) return;
    const CmdResult r = gw_cmd(CMD_STREAM_LATENCY, 0, {}, {yyjson_is_true(v) ? 1 : 0}, "", 5.0);
    if (!cmd_ok(&r)) gw_log("low latency not set: %s", reply_or_status(r).c_str());
    G->state_dirty = true;
}

// List the endpoints again (code 63), for example after a device was plugged in.
static void devices_message(const Msg* m) {
"""),
        ("""    } else if (std::strcmp(kind, "output") == 0) {
        output_message(m);
""", """    } else if (std::strcmp(kind, "output") == 0) {
        output_message(m);
    } else if (std::strcmp(kind, "latency") == 0) {
        latency_message(m);
"""),
    ],
    "gateway/src/gw_core.cpp": [
        ("""    jset_bool(d, o, "asio", std::strncmp(s.device_id, "asio:", 5) == 0);
""", """    jset_bool(d, o, "asio", std::strncmp(s.device_id, "asio:", 5) == 0);
    // Android: shared streams asked in AAudio's low-latency performance mode (code 101; false on the other systems)
    jset_bool(d, o, "low_latency", s.low_latency_asked != 0);
"""),
    ],
    "frontend/web/settings.js": [
        ("""            '<span class="small">Active</span><span id="out-active" class="plot-chs settings-active"></span>' +
            '</div>' +
""", """            '<span class="small">Active</span><span id="out-active" class="plot-chs settings-active"></span>' +
            '</div>' +
            // Android: shared streams in AAudio's low-latency mode (code 101; framework_plan.md, Section 159.32)
            '<p id="lowlat-line" class="small" hidden><label><input type="checkbox" id="lowlat" checked> ' +
            'Low latency in shared mode</label>' + info("lowlat-about",
                "Ticked, as by default, a shared stream opens in Android's low-latency mode: short bursts and little " +
                "buffering in Android's mixer, so less latency. Unticked, it opens in Android's ordinary mode, with " +
                "larger buffers that are easier on the battery. Changing it reopens the shared streams that are " +
                "open; an exclusive stream always uses the low-latency mode.") + '</p>' +
"""),
        ("""        fillBuffers($("out-buffer"), out || null, usedOut);
""", """        fillBuffers($("out-buffer"), out || null, usedOut);
        // Android: the low-latency checkbox, as the streams' status gives it (on by default, before any stream opens)
        put($("lowlat-line"), "hidden", !android);
        if (android && document.activeElement !== $("lowlat")) {
            const st = out || m.input;
            put($("lowlat"), "checked", st ? !!st.low_latency : true);
        }
"""),
        ("""    if (dlg) {
        $("in-mode").addEventListener("change", () => inputMode($("in-mode").value, "dialog"));
""", """    if (dlg) {
        $("in-mode").addEventListener("change", () => inputMode($("in-mode").value, "dialog"));
        // Android: the engine keeps the shared streams' mode, then the shared streams that are open reopen with it
        $("lowlat").addEventListener("change", () => {
            send({type: "latency", low_latency: $("lowlat").checked});
            const shared = s => !!(s && s.share_mode === "shared" && !s.asio);
            if (shared(state && state.input)) inputMode($("in-mode").value, "dialog");
            if (shared(state && state.output)) sendOutput("mode");
        });
"""),
    ],
}


def main():
    staged = {}
    for rel, edits in EDITS.items():
        path = ROOT / rel
        raw = path.read_bytes().decode("utf-8")
        nl = "\r\n" if "\r\n" in raw else "\n"
        t = raw.replace("\r\n", "\n")
        for old, new in edits:
            n = t.count(old)
            if n != 1:
                sys.exit(f"{rel}: a text to change occurs {n} times, nothing written:\n{old[:200]}")
            t = t.replace(old, new)
        staged[rel] = (path, t.replace("\n", nl))
    for rel, (path, text) in staged.items():
        path.write_bytes(text.encode("utf-8"))
        print(f"{rel}: edited")


if __name__ == "__main__":
    main()
