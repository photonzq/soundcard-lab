"""Finding 6 of fra_impulse_review.md: the gate handler computes its FFT on a copy of the impulse with the gateway's lock
released and then wrote the result into the shared cache g_gated_json (Files page, snapshots) unconditionally, so a gate
of an impulse the poller had replaced meanwhile, or an older request finishing after a newer one, could pair the newest
impulse with another gate. The impulse now carries a generation that never resets (g_impulse_gen, raised at every
replacement or clearing) and each gate request a number (g_gate_requests); the cache takes a result only for the
impulse still kept and only from the newest request to finish. A check-only hook runs while the lock is released.
Edits gateway/src/fra.cpp, gateway/src/fra.h and gateway/checks/fra_check.cpp.
Usage: python fix_finding6_gate_cache.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new, count in pairs:
        n = s.count(old)
        if n != count:
            raise SystemExit(f"{rel}: {n} matches (want {count}) for {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, len(pairs), "edits")


BUMP = "    ++g_impulse_gen;  // the gate cache's check (finding 6)\n"
edit("gateway/src/fra.cpp", [
    ("uint64_t g_impulse_number = 0;\nbool g_has_impulse = false;\nFraImpulse g_impulse = {};\nstd::string g_gated_json;\n",
     "uint64_t g_impulse_number = 0;\nbool g_has_impulse = false;\nFraImpulse g_impulse = {};\nstd::string g_gated_json;\n"
     "// The impulse kept changes generation at every replacement or clearing, and never starts again (g_impulse_number\n"
     "// does when the results mapping closes); each gate request takes a number. The gate cache keeps a result only for\n"
     "// the impulse still kept and only from the newest request to finish (fra_impulse_review.md, finding 6).\n"
     "uint64_t g_impulse_gen = 0, g_gate_requests = 0, g_gated_request = 0;\n"
     "void (*g_gate_unlocked_hook)() = nullptr;  // checks only: called while a gate's FFT runs unlocked\n", 1),
    ("            g_impulse = std::move(imp);\n            g_has_impulse = true;\n            g_gated_json.clear();\n",
     "            g_impulse = std::move(imp);\n            g_has_impulse = true;\n            g_gated_json.clear();\n"
     "        " + BUMP, 1),
    ("        g_impulse = *imp;\n        g_has_impulse = true;\n        g_gated_json.clear();\n",
     "        g_impulse = *imp;\n        g_has_impulse = true;\n        g_gated_json.clear();\n    " + BUMP, 1),
    ("        g_has_impulse = false;\n        g_impulse = FraImpulse{};\n        g_gated_json.clear();\n",
     "        g_has_impulse = false;\n        g_impulse = FraImpulse{};\n        g_gated_json.clear();\n    " + BUMP, 1),
    ("    g_impulse_number = 0;\n    g_has_impulse = false;\n    g_impulse = FraImpulse{};\n    g_gated_json.clear();\n",
     "    g_impulse_number = 0;\n    g_has_impulse = false;\n    g_impulse = FraImpulse{};\n    g_gated_json.clear();\n" + BUMP, 2),
    ("        // Copy impulse and release G->mu during the FFT, matching Python's asyncio.to_thread(impulse.gate, ...).\n"
     "        const FraImpulse imp_copy = g_impulse;\n"
     "        gw_unlock();\n"
     "        FraGateResult gr = fra_impulse_gate(imp_copy, start_ms, end_ms, taper_ms, at_peak);\n"
     "        gw_lock();\n",
     "        // Copy impulse and release G->mu during the FFT, matching Python's asyncio.to_thread(impulse.gate, ...). The\n"
     "        // impulse's generation and this request's number go with the copy, for the gate cache below (finding 6).\n"
     "        const FraImpulse imp_copy = g_impulse;\n"
     "        const uint64_t gen = g_impulse_gen, request = ++g_gate_requests;\n"
     "        gw_unlock();\n"
     "        FraGateResult gr = fra_impulse_gate(imp_copy, start_ms, end_ms, taper_ms, at_peak);\n"
     "        if (g_gate_unlocked_hook != nullptr) g_gate_unlocked_hook();\n"
     "        gw_lock();\n", 1),
    ("        // The revision belongs to the requesting page. The shared cache below takes the last FFT\n"
     "        // to finish, even if polling replaced the impulse while the lock was released. Successive\n"
     "        // partial averages share a run ID but have different g_impulse_number values.\n"
     "        // Save the gated response (without revision) for snapshots / Files page, and send with revision to the page.\n"
     "        {\n"
     "            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);\n"
     "            g_gated_json = json_text(d, fra_gate_json(d, imp_copy, gr, nullptr));\n"
     "            yyjson_mut_doc_free(d);\n"
     "        }\n",
     "        // The gated response (without revision) for snapshots and the Files page: kept only for the impulse still kept\n"
     "        // (the poller may have replaced it while the lock was released, a later partial average of the same run\n"
     "        // included) and only from the newest request to finish, so that the cache never pairs the newest impulse with\n"
     "        // another one's gate or an older gate (fra_impulse_review.md, finding 6). The page gets its reply in either\n"
     "        // case; its revision decides whether it shows it.\n"
     "        if (gen == g_impulse_gen && request > g_gated_request) {\n"
     "            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);\n"
     "            g_gated_json = json_text(d, fra_gate_json(d, imp_copy, gr, nullptr));\n"
     "            yyjson_mut_doc_free(d);\n"
     "            g_gated_request = request;\n"
     "        }\n", 1),
    ("void fra_poll_once_for_check() { poll_fra_body(); }\n",
     "void fra_poll_once_for_check() { poll_fra_body(); }\n\n"
     "void fra_set_gate_hook_for_check(void (*hook)()) { g_gate_unlocked_hook = hook; }\n", 1),
])

edit("gateway/src/fra.h", [
    ("void fra_set_impulse_for_check(const FraImpulse* imp);\n",
     "void fra_set_impulse_for_check(const FraImpulse* imp);\n"
     "// A function the gate handler calls while its FFT runs with the lock released (null: none), so that a check can\n"
     "// replace the impulse or send another gate meanwhile (fra_impulse_review.md, finding 6). It runs unlocked.\n"
     "void fra_set_gate_hook_for_check(void (*hook)());\n", 1),
])

edit("gateway/checks/fra_check.cpp", [
    ("static void handle_json(const std::string& text) {\n"
     "    Msg m = {};\n"
     "    if (!msg_parse(text.data(), text.size(), &m)) return;\n"
     "    m.page = 0;\n"
     "    gw_handle(\"fra\", &m);\n"
     "    msg_free(&m);\n"
     "}\n",
     "static void handle_json(const std::string& text) {\n"
     "    Msg m = {};\n"
     "    if (!msg_parse(text.data(), text.size(), &m)) return;\n"
     "    m.page = 0;\n"
     "    gw_handle(\"fra\", &m);\n"
     "    msg_free(&m);\n"
     "}\n\n"
     "// What happens while a gate's FFT runs with the lock released (fra_impulse_review.md, finding 6): the poller brings\n"
     "// another impulse of the same run (a later partial average), or the page sends a newer gate that finishes first.\n"
     "static FraImpulse g_gate_other;\n"
     "static void replace_while_gating() {\n"
     "    fra_set_gate_hook_for_check(nullptr);\n"
     "    gw_lock();\n"
     "    fra_set_impulse_for_check(&g_gate_other);\n"
     "    gw_unlock();\n"
     "}\n"
     "static void newer_gate_while_gating() {\n"
     "    fra_set_gate_hook_for_check(nullptr);\n"
     "    gw_lock();\n"
     "    handle_json(R\"({\"type\":\"fra\",\"action\":\"gate\",\"run\":7,\"revision\":10,\"start_ms\":-3.0,\"end_ms\":15.0,\"taper_ms\":1.0,\"at_peak\":false})\");\n"
     "    gw_unlock();\n"
     "}\n", 1),
    ("    check_bool(\"gate handle: reply has revision 5\",\n"
     "               !g_sent.empty() && g_sent.back().second.find(\"\\\"revision\\\":5\") != std::string::npos, true);\n",
     "    check_bool(\"gate handle: reply has revision 5\",\n"
     "               !g_sent.empty() && g_sent.back().second.find(\"\\\"revision\\\":5\") != std::string::npos, true);\n"
     "    // finding 6: the gate cache keeps only a gate of the impulse still kept, and the newest request's\n"
     "    g_gate_other = imp;  // the same run, as a later partial average of a periodic run is\n"
     "    fra_set_gate_hook_for_check(replace_while_gating);\n"
     "    g_sent.clear();\n"
     "    handle_json(R\"({\"type\":\"fra\",\"action\":\"gate\",\"run\":7,\"revision\":6,\"start_ms\":-2.0,\"end_ms\":20.0,\"taper_ms\":1.0,\"at_peak\":false})\");\n"
     "    check_bool(\"finding 6: a gate of an impulse replaced while it ran is not kept for export\", fra_gated_json().empty(),\n"
     "               true);\n"
     "    check_bool(\"finding 6: its page still gets the reply (revision 6)\",\n"
     "               !g_sent.empty() && g_sent.back().second.find(\"\\\"revision\\\":6\") != std::string::npos, true);\n"
     "    handle_json(R\"({\"type\":\"fra\",\"action\":\"gate\",\"run\":7,\"revision\":8,\"start_ms\":-2.0,\"end_ms\":20.0,\"taper_ms\":1.0,\"at_peak\":false})\");\n"
     "    check_bool(\"finding 6: a gate of the impulse kept is kept\", !fra_gated_json().empty(), true);\n"
     "    fra_set_gate_hook_for_check(newer_gate_while_gating);\n"
     "    handle_json(R\"({\"type\":\"fra\",\"action\":\"gate\",\"run\":7,\"revision\":9,\"start_ms\":-2.0,\"end_ms\":20.0,\"taper_ms\":1.0,\"at_peak\":false})\");\n"
     "    check_bool(\"finding 6: of two gates, the newer request's is kept though the older finished last (start -3 ms)\",\n"
     "               fra_gated_json().find(\"\\\"start_ms\\\":-3\") != std::string::npos, true);\n", 1),
])
