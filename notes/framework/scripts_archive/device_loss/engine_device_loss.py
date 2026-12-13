"""The engine keeps running when an audio device is lost (framework_plan.md, Section 58).

engine/apps/engine_main.cpp:
- A stream whose loop ends while the engine runs (a lost device, LOOP_DEVICE_LOST, or a failure, LOOP_ERROR) no longer
  ends the engine. Its thread is joined, its slot stays open in the state ST_DEVICE_LOST or ST_ERROR, and its stream
  mapping, the results mapping and the live processing stay as they were, so that every result can still be read and
  exported. A running FRA is cancelled; the output's tones and sources are let go. The engine says which device and
  what to do. Codes 60 and 64 reopen the stream, the lost one by default.
- The commands that play something ask whether the output is running (output_running), not only open, and say "the
  output device was disconnected" when it is not; the FRA also needs a running input.
- SCM_TEST_DEVICE_LOSS=input:S or output:S ends that stream S seconds after the start as a lost device would (its
  thread stopped, the end LOOP_DEVICE_LOST, the event EV_DEVICE_LOST), so that the path can be checked without
  unplugging anything.

Run from the repository's root:  python notes/framework/scripts_archive/device_loss/engine_device_loss.py
"""
from pathlib import Path

P = Path(__file__).resolve().parents[4] / "engine" / "apps" / "engine_main.cpp"


def main():
    s = P.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"

    def rep(old, new, count=1, first=None):
        """Replace old, which must occur `count` times; with `first`, only its first that many occurrences."""
        nonlocal s
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        assert s.count(old) == count, (old[:80], s.count(old))
        s = s.replace(old, new, first if first is not None else -1)

    # output_running beside the output's other steps
    rep("""    if (!o.no_render) {
        if (!render_open(ren_id, o.render_share, err, sizeof(err))) {""",
        """    // An output whose device was lost stays open, its thread ended (plan Section 58): it plays nothing until reopened.
    auto output_running = [&]() { return rslot >= 0 && rend.load() < 0; };
    if (!o.no_render) {
        if (!render_open(ren_id, o.render_share, err, sizeof(err))) {""")

    # the commands that play something
    rep("""                if (rslot < 0) {
                    fail(r, &status, 1, "no output stream");
                    break;
                }""",
        """                if (!output_running()) {
                    fail(r, &status, 1, rslot < 0 ? "no output stream" : "the output device was disconnected");
                    break;
                }""", count=6, first=5)  # the sixth, code 64's, must still reopen a lost output
    rep("""                    if (rslot < 0) {
                        fail(r, &status, 1, "no output stream to act on");""",
        """                    if (!output_running()) {
                        fail(r, &status, 1, rslot < 0 ? "no output stream to act on" : "the output device was disconnected");""")
    rep("""                if (!live_ready || (!external && rslot < 0)) {
                    fail(r, &status, 1, "FRA needs input and output");
                    break;
                }""",
        """                if (!live_ready || (!external && rslot < 0)) {
                    fail(r, &status, 1, "FRA needs input and output");
                    break;
                }
                if (in.end.load() >= 0 || (!external && !output_running())) {
                    fail(r, &status, 1, in.end.load() >= 0 ? "the input device was disconnected"
                                                           : "the output device was disconnected");
                    break;
                }""")

    # the test of the lost-device path, set up before the main loop
    rep("""    while (!g_stop.load() && !shutdown) {
        observe_stop();
        fra_poll(fra, queue, host.results);""",
        """    // SCM_TEST_DEVICE_LOSS=input:S or output:S: that stream ends S seconds after the start as a lost device would,
    // to check the path below without unplugging anything (plan Section 58).
    int loss_test = -1;  // 0 the input, 1 the output; -1 none
    uint64_t loss_test_ms = 0;
    if (const char* lt = std::getenv("SCM_TEST_DEVICE_LOSS")) {
        const bool output = std::strncmp(lt, "output:", 7) == 0;
        if (output || std::strncmp(lt, "input:", 6) == 0) {
            loss_test = output ? 1 : 0;
            loss_test_ms = now_ms() + static_cast<uint64_t>(1000.0 * std::atof(lt + (output ? 7 : 6)));
            std::printf("test: the %s stream will end as a lost device would, at SCM_TEST_DEVICE_LOSS=%s\\n",
                        output ? "output" : "input", lt);
        }
    }
    bool in_lost_said = false, out_lost_said = false;  // the loss of the stream now open has been dealt with
    while (!g_stop.load() && !shutdown) {
        observe_stop();
        fra_poll(fra, queue, host.results);""")

    # the end of a stream: no longer the engine's end
    rep("""        if ((in.slot >= 0 && in.end.load() >= 0) || (rslot >= 0 && rend.load() >= 0)) {
            std::printf("a stream ended (input %d, output %d)\\n", in.end.load(), rend.load());
            break;
        }""",
        """        if (loss_test >= 0 && t >= loss_test_ms) {  // SCM_TEST_DEVICE_LOSS: as the platform's loop does on a lost device
            if (loss_test == 0 && in.slot >= 0 && in.end.load() < 0) {
                in.stop.store(1);
                if (in.thread.joinable()) in.thread.join();
                event_write(&host.control.events, static_cast<uint32_t>(in.slot), EV_DEVICE_LOST,
                            ring_write_count(&host.slots[in.slot].views.ring), 0, 0, 0, 0, nullptr);
                in.end.store(LOOP_DEVICE_LOST);
            } else if (loss_test == 1 && rslot >= 0 && rend.load() < 0) {
                rstop.store(1);
                if (render.joinable()) render.join();
                event_write(&host.control.events, static_cast<uint32_t>(rslot), EV_DEVICE_LOST, 0, 0, 0, 0, 0, nullptr);
                rend.store(LOOP_DEVICE_LOST);
            }
            loss_test = -1;
        }
        // A stream whose device was lost, or that failed, while the engine runs (plan Section 58): its slot stays open
        // in that state with its mappings, the results and the live processing as they were, so that every result can
        // still be read and exported; the engine keeps running, and codes 60 and 64 reopen the stream.
        if (in.slot < 0 || in.end.load() < 0) in_lost_said = false;
        if (rslot < 0 || rend.load() < 0) out_lost_said = false;
        if (in.slot >= 0 && in.end.load() >= 0 && !in_lost_said) {
            const bool lost = in.end.load() == LOOP_DEVICE_LOST;
            if (in.thread.joinable()) in.thread.join();
            host_status(&host, in.slot)->stream_state = lost ? ST_DEVICE_LOST : ST_ERROR;
            fra_cancel(fra, queue);  // a measurement without its input
            if (fra.worker.joinable()) fra.worker.join();
            std::printf("the input %s (%s, code 0x%lx): the engine keeps running with the results it has; reconnect "
                        "the device and reopen the input, or choose another\\n",
                        lost ? "device was disconnected" : "stream failed", in.ws.name, static_cast<unsigned long>(in.hr));
            host_publish_state(&host);
            in_lost_said = true;
        }
        if (rslot >= 0 && rend.load() >= 0 && !out_lost_said) {
            const bool lost = rend.load() == LOOP_DEVICE_LOST;
            if (render.joinable()) render.join();
            host_status(&host, rslot)->stream_state = lost ? ST_DEVICE_LOST : ST_ERROR;
            fra_cancel(fra, queue);  // a measurement without its output
            if (fra.worker.joinable()) fra.worker.join();
            for (int& k : tone_owner) k = -1;  // nothing plays until the output is reopened
            for (int& k : source_owner) k = -1;
            std::printf("the output %s (%s, code 0x%lx): the engine keeps running; reconnect the device and reopen the "
                        "output, or choose another\\n",
                        lost ? "device was disconnected" : "stream failed", rs.name, static_cast<unsigned long>(rhr));
            host_publish_state(&host);
            out_lost_said = true;
        }""")

    P.write_bytes(s.encode("utf-8"))
    print("edited", P.name)


if __name__ == "__main__":
    main()
