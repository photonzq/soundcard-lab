"""The merge of main (a lost device kept open, the engine started without a device: plan Sections 61 and 62) into the
branch of the exclusive-mode rate choice, in engine/apps/engine_main.cpp: main's start without a device with the
endpoints looked up also by name; in code 60 the rate's check first, then main's opening of an input when none is open,
at the rate asked; in code 64 the rate's check before main's opening of an output when none is open, at the rate
asked. Each conflict block must occur exactly once; the file's line endings are kept. Argument: the repository root.

    python resolve_engine_merge.py <repository root>"""
import sys
from pathlib import Path

P = Path(sys.argv[1]).resolve() / "engine" / "apps" / "engine_main.cpp"

START = """<<<<<<< HEAD
    if (!device_id_at(false, o.capture_device, o.capture_name, cap_id, 256, err, sizeof(err)) ||
        !device_id_at(true, o.render_device, o.render_name, ren_id, 256, err, sizeof(err))) {
        std::printf("%s\\n", err);
        return 1;
    }
    if (!o.no_capture) {
        if (!input_open(&in, &host, o, cap_id, o.capture_share, o.processing, false, err, sizeof(err))) {
            std::printf("capture stream: %s\\n", err);
            return 1;
        }
        print_stream("input", in.ws);
=======
    bool have_cap_id = device_id_at(false, o.capture_device, cap_id, 256, err, sizeof(err));
    if (!have_cap_id && !o.no_capture) std::printf("capture endpoint: %s; the engine runs without an input; plug the device in, refresh the device list and choose it on the main page\\n", err);
    bool have_ren_id = device_id_at(true, o.render_device, ren_id, 256, err, sizeof(err));
    if (!have_ren_id && !o.no_render) std::printf("render endpoint: %s; the engine runs without an output; plug the device in, refresh the device list and choose it on the main page\\n", err);
    if (!o.no_capture && have_cap_id) {
        if (input_open(&in, &host, o, cap_id, o.capture_share, o.processing, false, err, sizeof(err)))
            print_stream("input", in.ws);
        else
            std::printf("capture stream: %s; the engine runs without an input; plug the device in, refresh the device list and choose it on the main page\\n", err);
>>>>>>> origin/main
"""
START_NEW = """    bool have_cap_id = device_id_at(false, o.capture_device, o.capture_name, cap_id, 256, err, sizeof(err));
    if (!have_cap_id && !o.no_capture) std::printf("capture endpoint: %s; the engine runs without an input; plug the device in, refresh the device list and choose it on the main page\\n", err);
    bool have_ren_id = device_id_at(true, o.render_device, o.render_name, ren_id, 256, err, sizeof(err));
    if (!have_ren_id && !o.no_render) std::printf("render endpoint: %s; the engine runs without an output; plug the device in, refresh the device list and choose it on the main page\\n", err);
    if (!o.no_capture && have_cap_id) {
        if (input_open(&in, &host, o, cap_id, o.capture_share, o.processing, false, err, sizeof(err)))
            print_stream("input", in.ws);
        else
            std::printf("capture stream: %s; the engine runs without an input; plug the device in, refresh the device list and choose it on the main page\\n", err);
"""

INPUT = """<<<<<<< HEAD
                const double rq = r->args[0];  // the exclusive-mode rate to ask (Hz); 0 keeps the one asked so far
                if (rq != 0 && !(rq >= 8000 && rq <= 768000)) {
                    fail(r, &status, 3, "rate out of range");
=======
                if (in.slot < 0) {  // no input open: open one, on the endpoint named or the default (plan Section 62)
                    wchar_t dev[256];
                    if (!device_id_of_text(r->text, sizeof(r->text), dev, 256)) dev[0] = 0;
                    if (input_open(&in, &host, o, dev, sh, pm, false, err, sizeof(err))) {
"""
INPUT_NEW = """                const double rq = r->args[0];  // the exclusive-mode rate to ask (Hz); 0 keeps the one asked so far
                if (rq != 0 && !(rq >= 8000 && rq <= 768000)) {
                    fail(r, &status, 3, "rate out of range");
                    break;
                }
                if (in.slot < 0) {  // no input open: open one, on the endpoint named or the default (plan Section 62)
                    wchar_t dev[256];
                    if (!device_id_of_text(r->text, sizeof(r->text), dev, 256)) dev[0] = 0;
                    const uint32_t in_old = g_rate_req[0];
                    if (rq != 0) g_rate_req[0] = static_cast<uint32_t>(std::llround(rq));  // the rate asked, for it
                    if (input_open(&in, &host, o, dev, sh, pm, false, err, sizeof(err))) {
"""
INPUT_TAIL = """                    } else {
                        std::printf("opening the input: %s\\n", err);
                        fail(r, &status, 6, "open failed; no input");
                    }
>>>>>>> origin/main
"""
INPUT_TAIL_NEW = """                    } else {
                        g_rate_req[0] = in_old;
                        std::printf("opening the input: %s\\n", err);
                        fail(r, &status, 6, "open failed; no input");
                    }
"""

OUTPUT_HEAD = """                const ShareMode sh = r->iargs[0] == 2 ? SHARE_EXCLUSIVE : SHARE_SHARED;
                if (rslot < 0) {  // no output open: open one, on the endpoint named or the default (plan Section 62)
                    wchar_t dev[256];
                    if (!device_id_of_text(r->text, sizeof(r->text), dev, 256)) dev[0] = 0;
                    for (int& k : tone_owner) k = -1;
                    for (int& k : source_owner) k = -1;
                    if (render_open(dev, sh, err, sizeof(err))) {"""
OUTPUT_HEAD_NEW = """                const ShareMode sh = r->iargs[0] == 2 ? SHARE_EXCLUSIVE : SHARE_SHARED;
                const double rq = r->args[0];  // the exclusive-mode rate to ask (Hz); 0 keeps the one asked so far
                if (rq != 0 && !(rq >= 8000 && rq <= 768000)) {
                    fail(r, &status, 3, "rate out of range");
                    break;
                }
                const uint32_t old_rate = g_rate_req[1];
                if (rslot < 0) {  // no output open: open one, on the endpoint named or the default (plan Section 62)
                    wchar_t dev[256];
                    if (!device_id_of_text(r->text, sizeof(r->text), dev, 256)) dev[0] = 0;
                    for (int& k : tone_owner) k = -1;
                    for (int& k : source_owner) k = -1;
                    if (rq != 0) g_rate_req[1] = static_cast<uint32_t>(std::llround(rq));  // the rate asked, for it
                    if (render_open(dev, sh, err, sizeof(err))) {"""
OUTPUT_FAIL = """                    } else {
                        std::printf("opening the output: %s\\n", err);
                        fail(r, &status, 6, "open failed; no output");
                    }
                    break;
                }
<<<<<<< HEAD
                const ShareMode sh = r->iargs[0] == 2 ? SHARE_EXCLUSIVE : SHARE_SHARED;
                const double rq = r->args[0];  // the exclusive-mode rate to ask (Hz); 0 keeps the one asked so far
                if (rq != 0 && !(rq >= 8000 && rq <= 768000)) {
                    fail(r, &status, 3, "rate out of range");
                    break;
                }
                const uint32_t old_rate = g_rate_req[1];
=======
>>>>>>> origin/main
"""
OUTPUT_FAIL_NEW = """                    } else {
                        g_rate_req[1] = old_rate;
                        std::printf("opening the output: %s\\n", err);
                        fail(r, &status, 6, "open failed; no output");
                    }
                    break;
                }
"""


def main():
    b = P.read_bytes()
    nl = "\r\n" if b"\r\n" in b else "\n"
    t = b.decode("utf-8").replace(nl, "\n")
    for old, new in ((START, START_NEW), (INPUT, INPUT_NEW), (INPUT_TAIL, INPUT_TAIL_NEW), (OUTPUT_HEAD, OUTPUT_HEAD_NEW),
                     (OUTPUT_FAIL, OUTPUT_FAIL_NEW)):
        if t.count(old) != 1:
            raise SystemExit(f"block found {t.count(old)} times: {old[:80]!r}")
        t = t.replace(old, new, 1)
    if "<<<<<<<" in t or ">>>>>>>" in t:
        raise SystemExit("conflict markers left")
    P.write_bytes(t.replace("\n", nl).encode("utf-8"))
    print("engine_main.cpp resolved")


if __name__ == "__main__":
    main()
