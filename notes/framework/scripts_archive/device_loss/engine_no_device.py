"""The engine starts without an audio device and opens one later (framework_plan.md, Section 62).

engine/apps/engine_main.cpp:
- At the start, an endpoint that cannot be found or opened (the interface unplugged, an index that names none) no
  longer ends the engine: it says which and what to do, and runs on without that stream.
- Code 60 (INPUT_REOPEN) and code 64 (OUTPUT_REOPEN) open a stream when none is open: on the endpoint the command
  names, or the system's default with none named, with the live processing, the results mapping, the pass-through,
  the device list and the input's controls set up as after a reopen. They answer as a reopen does ("input shared,
  raw", "output shared", ...), and "open failed; no input" or "open failed; no output" when the open fails; nothing
  falls back to another endpoint.
- The input's stream structure starts cleared, so that an engine without an input has no stale endpoint in it.

Run from the repository's root:  python notes/framework/scripts_archive/device_loss/engine_no_device.py
"""
from pathlib import Path

P = Path(__file__).resolve().parents[4] / "engine" / "apps" / "engine_main.cpp"

NO_INPUT_HINT = "the engine runs without an input; plug the device in, refresh the device list and choose it on the main page"
NO_OUTPUT_HINT = "the engine runs without an output; plug the device in, refresh the device list and choose it on the main page"


def main():
    s = P.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"

    def rep(old, new):
        nonlocal s
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        assert s.count(old) == 1, old[:80]
        s = s.replace(old, new)

    rep("""    Input in;
    in.slot = -1;""",
        """    Input in;
    in.ws = AudioStream{};  // no endpoint until one opens (an engine may run without an input: plan Section 62)
    in.slot = -1;""")

    rep("""    wchar_t cap_id[256], ren_id[256];
    if (!device_id_at(false, o.capture_device, cap_id, 256, err, sizeof(err)) ||
        !device_id_at(true, o.render_device, ren_id, 256, err, sizeof(err))) {
        std::printf("%s\\n", err);
        return 1;
    }
    if (!o.no_capture) {
        if (!input_open(&in, &host, o, cap_id, o.capture_share, o.processing, false, err, sizeof(err))) {
            std::printf("capture stream: %s\\n", err);
            return 1;
        }
        print_stream("input", in.ws);
    }""",
        f"""    // An endpoint missing at the start (the interface unplugged, an index that names none) leaves the engine running
    // without that stream; codes 60 and 64 open one later (plan Section 62).
    wchar_t cap_id[256], ren_id[256];
    bool have_cap_id = device_id_at(false, o.capture_device, cap_id, 256, err, sizeof(err));
    if (!have_cap_id && !o.no_capture) std::printf("capture endpoint: %s; {NO_INPUT_HINT}\\n", err);
    bool have_ren_id = device_id_at(true, o.render_device, ren_id, 256, err, sizeof(err));
    if (!have_ren_id && !o.no_render) std::printf("render endpoint: %s; {NO_OUTPUT_HINT}\\n", err);
    if (!o.no_capture && have_cap_id) {{
        if (input_open(&in, &host, o, cap_id, o.capture_share, o.processing, false, err, sizeof(err)))
            print_stream("input", in.ws);
        else
            std::printf("capture stream: %s; {NO_INPUT_HINT}\\n", err);
    }}""")

    rep("""    if (!o.no_render) {
        if (!render_open(ren_id, o.render_share, err, sizeof(err))) {
            std::printf("render stream: %s\\n", err);
            return 1;
        }
        print_stream("output", rs);
    }""",
        f"""    if (!o.no_render && have_ren_id) {{
        if (render_open(ren_id, o.render_share, err, sizeof(err)))
            print_stream("output", rs);
        else
            std::printf("render stream: %s; {NO_OUTPUT_HINT}\\n", err);
    }}""")

    rep("""                if (in.slot < 0) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                const int64_t m = r->iargs[0];
                ShareMode sh = m == 2 ? SHARE_EXCLUSIVE : SHARE_SHARED;
                ProcessingMode pm = m == 1 ? PROC_DEFAULT : PROC_RAW;""",
        """                const int64_t m = r->iargs[0];
                ShareMode sh = m == 2 ? SHARE_EXCLUSIVE : SHARE_SHARED;
                ProcessingMode pm = m == 1 ? PROC_DEFAULT : PROC_RAW;
                if (in.slot < 0) {  // no input open: open one, on the endpoint named or the default (plan Section 62)
                    wchar_t dev[256];
                    if (!device_id_of_text(r->text, sizeof(r->text), dev, 256)) dev[0] = 0;
                    if (input_open(&in, &host, o, dev, sh, pm, false, err, sizeof(err))) {
                        input_start(&in, &host);
                        live_attach();
                        pass_attach();
                        devices_mark();
                        controls_update(true, true);
                        host_publish_state(&host);
                        print_stream("input", in.ws);
                        r->results[0] = in.slot;
                        reply(r, 0, m == 2 ? "input exclusive" : (m == 1 ? "input shared, default" : "input shared, raw"));
                    } else {
                        std::printf("opening the input: %s\\n", err);
                        fail(r, &status, 6, "open failed; no input");
                    }
                    break;
                }""")

    rep("""                if (rslot < 0) {
                    fail(r, &status, 1, "no output stream");
                    break;
                }
                const ShareMode sh = r->iargs[0] == 2 ? SHARE_EXCLUSIVE : SHARE_SHARED;""",
        """                const ShareMode sh = r->iargs[0] == 2 ? SHARE_EXCLUSIVE : SHARE_SHARED;
                if (rslot < 0) {  // no output open: open one, on the endpoint named or the default (plan Section 62)
                    wchar_t dev[256];
                    if (!device_id_of_text(r->text, sizeof(r->text), dev, 256)) dev[0] = 0;
                    for (int& k : tone_owner) k = -1;
                    for (int& k : source_owner) k = -1;
                    if (render_open(dev, sh, err, sizeof(err))) {
                        render_start();
                        pass_attach();  // the pass-through's input, now that an output plays it
                        devices_mark();
                        host_publish_state(&host);
                        print_stream("output", rs);
                        r->results[0] = rslot;
                        reply(r, 0, sh == SHARE_EXCLUSIVE ? "output exclusive" : "output shared");
                    } else {
                        std::printf("opening the output: %s\\n", err);
                        fail(r, &status, 6, "open failed; no output");
                    }
                    break;
                }""")

    P.write_bytes(s.encode("utf-8"))
    print("edited", P.name)


if __name__ == "__main__":
    main()
