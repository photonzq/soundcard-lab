"""RACE-9 of race_audit.md, option A: when the render thread does not finish an output block within the second the
engine waits to take the pass-through's input back, the input is not closed under it. pass_detach puts the old input
back and says so; the input reopen is refused with "The output is busy: try again." (code 60, and Enhancements off,
which undoes its registry change); at shutdown the input closes only after the render thread has ended. Every such
wait that runs out is reported on the engine's console as a stalled render thread, also when the pass-through takes a
new input. Edits engine_main.cpp, pass_checks.cpp and interfaces.md (code 60).
Usage: python fix_race9_refuse_reopen.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: {n} matches for {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, len(pairs), "edits")


edit("engine/apps/engine_main.cpp", [
    ("static std::atomic<int> g_stop{0};\n",
     "static std::atomic<int> g_stop{0};\n\n"
     "// The reply of an input reopen refused because the render thread still held the old input (race_audit.md, RACE-9).\n"
     "static const char* const kOutputBusy = \"The output is busy: try again.\";\n"),
    ("    // The pass-through's input (passthrough.h): the input slot's raw and filtered streams, handed to the render thread,\n"
     "    // and taken back (after the render thread has finished a block without it) before the input closes.\n"
     "    auto pass_detach = [&]() {\n"
     "        PassInput* old = nullptr;\n"
     "        const bool running = rslot >= 0 && render.joinable() && rend.load() < 0;\n"
     "        if (pass_swap_input(g_pass, nullptr, running, 1000, &old)) pass_input_free(old);\n"
     "        else std::printf(\"the render thread did not finish a block in time; the pass-through's buffers are kept\\n\");\n"
     "    };\n",
     "    // The pass-through's input (passthrough.h): the input slot's raw and filtered streams, handed to the render thread,\n"
     "    // and taken back (after the render thread has finished a block without it) before the input closes. The render\n"
     "    // thread is waited for at most kPassWaitMs; a block that takes longer means a stalled render thread, which the\n"
     "    // console reports, since the stall itself may be the bigger problem (race_audit.md, RACE-9).\n"
     "    constexpr uint32_t kPassWaitMs = 1000;\n"
     "    // False when the render thread did not let go in time: the old input is then put back, since a block that began\n"
     "    // before may still read its rings, and the caller must not close the input.\n"
     "    auto pass_detach = [&]() -> bool {\n"
     "        PassInput* old = nullptr;\n"
     "        const bool running = rslot >= 0 && render.joinable() && rend.load() < 0;\n"
     "        if (pass_swap_input(g_pass, nullptr, running, kPassWaitMs, &old)) {\n"
     "            pass_input_free(old);\n"
     "            return true;\n"
     "        }\n"
     "        PassInput* none = nullptr;\n"
     "        pass_swap_input(g_pass, old, false, 0, &none);  // back as it was, at once\n"
     "        log_status(\"the render thread has not finished an output block for %u ms (stalled?) while the pass-through's \"\n"
     "                   \"input was taken back to close the input: the input stays open\", kPassWaitMs);\n"
     "        return false;\n"
     "    };\n"),
    ("        PassInput* old = nullptr;\n"
     "        const bool running = rslot >= 0 && render.joinable() && rend.load() < 0;\n"
     "        if (pass_swap_input(g_pass, pin, running, 1000, &old)) pass_input_free(old);\n"
     "    };\n",
     "        PassInput* old = nullptr;\n"
     "        const bool running = rslot >= 0 && render.joinable() && rend.load() < 0;\n"
     "        if (pass_swap_input(g_pass, pin, running, kPassWaitMs, &old)) pass_input_free(old);\n"
     "        else\n"
     "            log_status(\"the render thread has not finished an output block for %u ms (stalled?) while the \"\n"
     "                       \"pass-through took a new input: the previous input's buffers are kept\", kPassWaitMs);\n"
     "    };\n"),
    ("        fra_cancel(fra, queue);\n"
     "        if (fra.worker.joinable()) fra.worker.join();\n"
     "        live_detach();\n"
     "        pass_detach();\n"
     "        const bool ok = input_reopen(&in, &host, o, device, sh, pm, held, e, elen, rate);\n",
     "        fra_cancel(fra, queue);\n"
     "        if (fra.worker.joinable()) fra.worker.join();\n"
     "        if (!pass_detach()) {  // the render thread may still read the old input: nothing is closed (RACE-9)\n"
     "            std::snprintf(e, elen, \"%s\", kOutputBusy);\n"
     "            return false;\n"
     "        }\n"
     "        live_detach();\n"
     "        const bool ok = input_reopen(&in, &host, o, device, sh, pm, held, e, elen, rate);\n"),
    ("                } else {\n"
     "                    std::printf(\"reopening the input: %s\\n\", err);\n"
     "                    fail(r, &status, 6, \"reopen failed; input as before\");\n"
     "                }\n",
     "                } else {\n"
     "                    std::printf(\"reopening the input: %s\\n\", err);\n"
     "                    fail(r, &status, 6,\n"
     "                         std::strcmp(err, kOutputBusy) == 0 ? kOutputBusy : \"reopen failed; input as before\");\n"
     "                }\n"),
    ("                    sysfx_held = true;\n"
     "                    sysfx_owner = static_cast<int>(r->client);\n"
     "                    reopen_input(nullptr, in.share, in.processing, true, err, sizeof(err));\n",
     "                    sysfx_held = true;\n"
     "                    sysfx_owner = static_cast<int>(r->client);\n"
     "                    if (!reopen_input(nullptr, in.share, in.processing, true, err, sizeof(err)) &&\n"
     "                        std::strcmp(err, kOutputBusy) == 0) {  // nothing reopened: the change is undone (RACE-9)\n"
     "                        sysfx_restore(in.ws.id, journal, err, sizeof(err));\n"
     "                        sysfx_held = false;\n"
     "                        sysfx_owner = -1;\n"
     "                        fail(r, &status, 6, kOutputBusy);\n"
     "                        break;\n"
     "                    }\n"),
    ("    if (live_ready) live_free(&live);\n"
     "    live_ready = false;\n"
     "    pass_detach();\n"
     "    input_close(&in, &host);\n"
     "    render_close();\n",
     "    if (live_ready) live_free(&live);\n"
     "    live_ready = false;\n"
     "    // a render thread that still holds the pass-through's input ends first: render_close waits for it (RACE-9)\n"
     "    const bool pass_free = pass_detach();\n"
     "    if (pass_free) input_close(&in, &host);\n"
     "    render_close();\n"
     "    if (!pass_free) input_close(&in, &host);\n"),
])

edit("engine/diagnostics/pass_checks.cpp", [
    ("    check(\"... and returns the old input, still in use\", old == a ? 1 : 0, 1, 0);\n}\n",
     "    check(\"... and returns the old input, still in use\", old == a ? 1 : 0, 1, 0);\n"
     "    // RACE-9: the engine then puts the old input back at once, so that the render thread finds it where it was\n"
     "    PassInput* none = reinterpret_cast<PassInput*>(0x2000);\n"
     "    check(\"RACE-9: the old input put back at once (no wait)\", pass_swap_input(&p, old, false, 0, &none) ? 1 : 0, 1, 0);\n"
     "    check(\"RACE-9: ... in place of none\", none == nullptr ? 1 : 0, 1, 0);\n"
     "    check(\"RACE-9: ... and the render thread's input is the old one again\", p.input.load() == a ? 1 : 0, 1, 0);\n"
     "}\n"),
])

edit("notes/framework/interfaces.md", [
    ("Closes the input and opens it again as asked; if that fails, opens it as it was (`result_code` 6). ",
     "Closes the input and opens it again as asked; if that fails, opens it as it was (`result_code` 6). If the render "
     "thread does not finish an output block within 1 s while the engine takes the pass-through's input back, the input "
     "is left open as it was and the command is refused with \"The output is busy: try again.\" (`result_code` 6); the "
     "engine's console reports the stalled render thread (race_audit.md, RACE-9). "),
])
