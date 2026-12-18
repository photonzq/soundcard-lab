"""RACE-12 of race_audit.md, option A: a client's poll recognises a command record that a later command has taken. The
client wrote its record's seq (number + 1) itself, and only the reservation of the 256th later command changes it, so
a seq that is not number + 1, before or after the copy of the result, means the result is lost: the poll answers at
once with CS_LOST (255, a return value only, never stored in a record) instead of "pending" until the timeout, and a
torn copy is never taken. The gateway names it ("result lost: later commands took its record") and keeps the tone or
source in doubt as for a command without an answer (RACE-5); the ring's check counts lost results apart from wrong ones
and checks a reused record directly.
Edits command_ring.h, layout.py, engine.py, engine_link.h/.cpp, generator.cpp, command_checks.cpp, gen_check.cpp,
interfaces.md (Section 4) and race_audit.md (the user's choice).
Usage: python fix_race12_result_lost.py <repository root>"""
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


LOST_TEXT = "result lost: later commands took its record"

# ---- the poll ---------------------------------------------------------------------------------------------------------
edit("engine/src/command_ring.h", [
    ("    CS_UNKNOWN = 4,\n};\n",
     "    CS_UNKNOWN = 4,\n"
     "    // command_poll's answer when a later command has taken the record before its result was read; never stored in a\n"
     "    // record (race_audit.md, RACE-12)\n"
     "    CS_LOST = 255,\n"
     "};\n"),
    ("// Poll a submitted command once: returns its status (CS_PENDING while the engine has not finished it) and copies the\n"
     "// record into *out when it is finished.\n"
     "inline uint32_t command_poll(CommandViews* v, uint64_t number, CommandRecord* out) {\n"
     "    CommandRecord* r = &v->recs[number & (v->hdr->record_capacity - 1)];\n"
     "    uint32_t st = r->status.load(std::memory_order_acquire);\n"
     "    if (st == CS_PENDING || r->seq.load(std::memory_order_relaxed) != number + 1) return CS_PENDING;\n"
     "    out->status.store(st, std::memory_order_relaxed);\n"
     "    out->result_code = r->result_code;\n"
     "    std::memcpy(out->results, r->results, sizeof(out->results));\n"
     "    std::memcpy(out->reply, r->reply, sizeof(out->reply));\n"
     "    return st;\n"
     "}\n",
     "// Poll a submitted command once: returns its status (CS_PENDING while the engine has not finished it) and copies the\n"
     "// record into *out when it is finished. The client wrote the record's seq (number + 1) itself before polling, and only\n"
     "// the reservation of a later command (the record_capacity-th after it, once this one is done) changes it: a seq that\n"
     "// is not number + 1, before or after the copy, means the result has been overwritten, and the poll answers CS_LOST\n"
     "// at once instead of pending until the client's timeout, and never with a copy torn between two commands. The\n"
     "// command itself ran (or was abandoned) before its record was taken (race_audit.md, RACE-12).\n"
     "inline uint32_t command_poll(CommandViews* v, uint64_t number, CommandRecord* out) {\n"
     "    CommandRecord* r = &v->recs[number & (v->hdr->record_capacity - 1)];\n"
     "    const uint32_t st = r->status.load(std::memory_order_acquire);\n"
     "    if (r->seq.load(std::memory_order_relaxed) != number + 1) return CS_LOST;\n"
     "    if (st == CS_PENDING) return CS_PENDING;\n"
     "    out->result_code = r->result_code;\n"
     "    std::memcpy(out->results, r->results, sizeof(out->results));\n"
     "    std::memcpy(out->reply, r->reply, sizeof(out->reply));\n"
     "    std::atomic_thread_fence(std::memory_order_acquire);  // the copy before the second look at seq\n"
     "    if (r->seq.load(std::memory_order_relaxed) != number + 1) return CS_LOST;\n"
     "    out->status.store(st, std::memory_order_relaxed);\n"
     "    return st;\n"
     "}\n"),
])

edit("frontend/scm_client/layout.py", [
    ("CS_PENDING, CS_DONE, CS_FAILED, CS_ABANDONED, CS_UNKNOWN = 0, 1, 2, 3, 4\n",
     "CS_PENDING, CS_DONE, CS_FAILED, CS_ABANDONED, CS_UNKNOWN = 0, 1, 2, 3, 4\n"
     "CS_LOST = 255  # the poll's answer when a later command took the record; never stored (race_audit.md, RACE-12)\n"),
])

edit("frontend/scm_client/engine.py", [
    ("            atomics.store_u64(self.cmd.address(off + L.RECORD_SEQ), number + 1)\n"
     "            while True:\n"
     "                st = atomics.load_u32(self.cmd.address(off + L.RECORD_STATUS))\n"
     "                if st != L.CS_PENDING and atomics.load_u64(self.cmd.address(off + L.RECORD_SEQ)) == number + 1:\n"
     "                    r = np.frombuffer(self.cmd.copy(off, L.COMMAND_RECORD.itemsize), dtype=L.COMMAND_RECORD)[0]\n"
     "                    return {\"status\": st, \"result_code\": int(r[\"result_code\"]), \"results\": [float(x) for x in r[\"results\"]],\n"
     "                            \"reply\": _text(bytes(r[\"reply\"]))}\n",
     "            atomics.store_u64(self.cmd.address(off + L.RECORD_SEQ), number + 1)\n"
     "            seq = self.cmd.address(off + L.RECORD_SEQ)\n"
     "            # only a later command's reservation changes the seq written above: then the result is lost, said at once\n"
     "            # and never copied torn (command_poll; race_audit.md, RACE-12)\n"
     "            lost = {\"status\": L.CS_LOST, \"result_code\": -1, \"results\": [float(\"nan\")] * 4,\n"
     "                    \"reply\": \"" + LOST_TEXT + "\"}\n"
     "            while True:\n"
     "                st = atomics.load_u32(self.cmd.address(off + L.RECORD_STATUS))\n"
     "                if atomics.load_u64(seq) != number + 1:\n"
     "                    return lost\n"
     "                if st != L.CS_PENDING:\n"
     "                    r = np.frombuffer(self.cmd.copy(off, L.COMMAND_RECORD.itemsize), dtype=L.COMMAND_RECORD)[0]\n"
     "                    atomics.fence()\n"
     "                    if atomics.load_u64(seq) != number + 1:\n"
     "                        return lost\n"
     "                    return {\"status\": st, \"result_code\": int(r[\"result_code\"]), \"results\": [float(x) for x in r[\"results\"]],\n"
     "                            \"reply\": _text(bytes(r[\"reply\"]))}\n"),
])

# ---- the gateway ------------------------------------------------------------------------------------------------------
edit("gateway/src/engine_link.h", [
    ("inline bool cmd_no_answer(const CmdResult* r) { return r->status == -1 && r->result_code == kCmdNoAnswer; }\n",
     "inline bool cmd_no_answer(const CmdResult* r) { return r->status == -1 && r->result_code == kCmdNoAnswer; }\n"
     "// The command ran, but a later command took its record before the answer was read (status -1 with this result code;\n"
     "// race_audit.md, RACE-12).\n"
     "constexpr int kCmdLost = -3;\n"
     "inline bool cmd_lost(const CmdResult* r) { return r->status == -1 && r->result_code == kCmdLost; }\n"),
])

edit("gateway/src/engine_link.cpp", [
    ("        uint32_t st = command_poll(&e->cmdv, number, &got);\n"
     "        if (st != CS_PENDING) {\n",
     "        uint32_t st = command_poll(&e->cmdv, number, &got);\n"
     "        if (st == CS_LOST) {  // ran; its record taken by a later command before this answer was read (RACE-12)\n"
     "            out->result_code = kCmdLost;\n"
     "            std::snprintf(out->reply, sizeof(out->reply), \"" + LOST_TEXT + "\");\n"
     "            return;\n"
     "        }\n"
     "        if (st != CS_PENDING) {\n"),
])

edit("gateway/src/generator.cpp", [
    ("static void note_answer(uint32_t* unsure, uint32_t bit, const CmdResult& r) {\n"
     "    if (cmd_no_answer(&r)) *unsure |= 1u << bit;\n",
     "static void note_answer(uint32_t* unsure, uint32_t bit, const CmdResult& r) {\n"
     "    if (cmd_no_answer(&r) || cmd_lost(&r)) *unsure |= 1u << bit;  // a lost answer too (RACE-12)\n"),
    ("static const char* const kLateOn = \"on: the engine started it after the page had stopped waiting\";\n"
     "static const char* const kLateOff = \"off: the engine switched it off after the page had stopped waiting\";\n",
     "static const char* const kLateOn = \"on: the engine started it, but its answer did not reach the page\";\n"
     "static const char* const kLateOff = \"off: the engine switched it off, but its answer did not reach the page\";\n"),
    ("        gw_log(\"tone %u %s: its command got no answer in time, and the engine carried it out later\", t + 1,\n",
     "        gw_log(\"tone %u %s: the engine carried out a command whose answer did not reach the page\", t + 1,\n"),
    ("        gw_log(\"source %d %s: its command got no answer in time, and the engine carried it out later\", k + 1,\n",
     "        gw_log(\"source %d %s: the engine carried out a command whose answer did not reach the page\", k + 1,\n"),
    ("            g_sources[k].message = \"stopped: the engine started the file after the page had stopped waiting, with \"\n"
     "                                   \"nothing feeding it\";\n",
     "            g_sources[k].message = \"stopped: the engine started the file, but its answer did not reach the page, and \"\n"
     "                                   \"nothing feeds it\";\n"),
])

edit("gateway/checks/gen_check.cpp", [
    ("static bool g_late = false;      // tone and source commands get no answer in time\n",
     "static bool g_late = false;      // tone and source commands get no answer in time\n"
     "static bool g_lost = false;      // source commands' answers are lost to later commands (RACE-12)\n"),
    ("        std::snprintf(out->reply, sizeof(out->reply), \"no answer from the engine\");\n"
     "        return;\n"
     "    }\n"
     "    stand_in(code, target, args, iargs, text, out);\n",
     "        std::snprintf(out->reply, sizeof(out->reply), \"no answer from the engine\");\n"
     "        return;\n"
     "    }\n"
     "    if (g_lost && (code == CMD_SOURCE_SET || code == CMD_SOURCE_OFF)) {\n"
     "        out->status = -1;\n"
     "        out->result_code = kCmdLost;\n"
     "        std::snprintf(out->reply, sizeof(out->reply), \"" + LOST_TEXT + "\");\n"
     "        return;\n"
     "    }\n"
     "    stand_in(code, target, args, iargs, text, out);\n"),
    ("    const std::string late_on = \"on: the engine started it after the page had stopped waiting\";\n"
     "    const std::string late_off = \"off: the engine switched it off after the page had stopped waiting\";\n",
     "    const std::string late_on = \"on: the engine started it, but its answer did not reach the page\";\n"
     "    const std::string late_off = \"off: the engine switched it off, but its answer did not reach the page\";\n"),
    ("    page_says(\"{\\\"type\\\": \\\"source\\\", \\\"slot\\\": 2, \\\"on\\\": false}\");\n"
     "    check_text(\"source 3 switched off, no answer: the page keeps it on\", on(gen_source_data(2)->on), \"on\");\n"
     "    g_late = false;\n",
     "    g_late = false;\n"
     "    g_lost = true;  // RACE-12: the source's answer lost to later commands, the same doubt\n"
     "    page_says(\"{\\\"type\\\": \\\"source\\\", \\\"slot\\\": 2, \\\"on\\\": false}\");\n"
     "    check_text(\"source 3 switched off, its answer lost: the page keeps it on\", on(gen_source_data(2)->on), \"on\");\n"
     "    g_lost = false;\n"),
])

# ---- the engine's checks -----------------------------------------------------------------------------------------------
edit("engine/diagnostics/command_checks.cpp", [
    ("    std::atomic<int> wrong{0}, timeouts{0};\n",
     "    std::atomic<int> wrong{0}, timeouts{0}, lost{0};\n"),
    ("            if (st != CS_DONE || out.results[0] != 2.0 * proto.iargs[0]) wrong.fetch_add(1);\n",
     "            if (st == CS_LOST) {  // ran; its record taken by the other client's 256th command after it (RACE-12)\n"
     "                lost.fetch_add(1);\n"
     "                continue;\n"
     "            }\n"
     "            if (st != CS_DONE || out.results[0] != 2.0 * proto.iargs[0]) wrong.fetch_add(1);\n"),
    ("    check(\"commands that timed out\", timeouts.load(), 0, 0);\n",
     "    check(\"commands that timed out\", timeouts.load(), 0, 0);\n"
     "    // a client held up while the other runs 256 commands loses its result, which the poll says at once (RACE-12);\n"
     "    // counted, not a fault, as it depends on how busy the machine is\n"
     "    std::printf(\"  info results lost to a later command (RACE-12): %d\\n\", lost.load());\n"),
    ("static void check_clients() {\n",
     "// A finished command's record taken by the 256th command after it before its result was read (race_audit.md,\n"
     "// RACE-12): the poll answers \"lost\" at once, also while the later command is still writing the record.\n"
     "static void check_lost_result() {\n"
     "    std::printf(\"RACE-12: a result whose record a later command has taken\\n\");\n"
     "    Block mem = block_alloc(command_total_bytes());\n"
     "    CommandViews v;\n"
     "    command_init(mem.p, mem.bytes, &v);\n"
     "    const uint64_t cap = v.hdr->record_capacity;\n"
     "    uint64_t since = 0;\n"
     "    auto run_one = [&](int64_t arg, uint64_t* number) {  // send one command and execute it, as the engine does\n"
     "        CommandRecord proto = {};\n"
     "        proto.code = CMD_PING;\n"
     "        proto.iargs[0] = arg;\n"
     "        if (!command_submit(&v, 0, &proto, number)) return false;\n"
     "        uint64_t n = 0;\n"
     "        CommandRecord* r = command_next(&v, now_ms(), 1000, &since, &n);\n"
     "        if (r == nullptr || n != *number) return false;\n"
     "        r->results[0] = static_cast<double>(r->iargs[0]);\n"
     "        command_finish(&v, r, n, CS_DONE);\n"
     "        return true;\n"
     "    };\n"
     "    uint64_t first = 0, number = 0;\n"
     "    bool ok = run_one(7, &first);\n"
     "    CommandRecord out = {};\n"
     "    check(\"RACE-12: a finished command, read in time: done\", command_poll(&v, first, &out), CS_DONE, 0);\n"
     "    check(\"RACE-12: ... with its result\", out.results[0], 7, 0);\n"
     "    for (uint64_t k = 1; ok && k < cap; ++k) ok = run_one(static_cast<int64_t>(k), &number);\n"
     "    check(\"RACE-12: 255 more commands leave its record alone: still done\", command_poll(&v, first, &out), CS_DONE,\n"
     "          0);\n"
     "    ok = ok && run_one(1000, &number);\n"
     "    check(\"RACE-12: the 256th after it ran in its record (1 = yes)\", ok && (number & (cap - 1)) == (first & (cap - 1)),\n"
     "          1, 0);\n"
     "    check(\"RACE-12: its result is then lost, said at once\", command_poll(&v, first, &out), CS_LOST, 0);\n"
     "    check(\"RACE-12: the newest command's own result is read\", command_poll(&v, number, &out) == CS_DONE &&\n"
     "          out.results[0] == 1000.0, 1, 0);\n"
     "    v.recs[number & (cap - 1)].seq.store(0);  // a later reservation of that record, not yet written\n"
     "    check(\"RACE-12: a record being taken by a later command: lost, not pending\", command_poll(&v, number, &out),\n"
     "          CS_LOST, 0);\n"
     "    block_free(&mem);\n"
     "}\n\n"
     "static void check_clients() {\n"),
    ("    check_abandoned();\n    check_clients();\n",
     "    check_abandoned();\n    check_lost_result();\n    check_clients();\n"),
])

# ---- the notes ---------------------------------------------------------------------------------------------------------
edit("notes/framework/interfaces.md", [
    ("| 8 | `status` | 32-bit unsigned, atomic | 0 pending, 1 done, 2 failed, 3 abandoned, 4 unknown command |",
     "| 8 | `status` | 32-bit unsigned, atomic | 0 pending, 1 done, 2 failed, 3 abandoned, 4 unknown command (a client's "
     "poll answers 255, lost, when a later command has taken the record; 255 is never stored) |"),
    ("4. The client waits, with a time-out, until `status` is no longer 0 while `seq` still equals $i + 1$, and reads the\n"
     "   results.\n",
     "4. The client waits, with a time-out, until `status` is no longer 0 while `seq` still equals $i + 1$, reads the\n"
     "   results, and checks `seq` again after an acquire fence. The client wrote $i + 1$ itself, and only the reservation\n"
     "   of a later command (the `record_capacity`-th after it, once this one is done) changes it, so a `seq` that is no\n"
     "   longer $i + 1$, before or after the copy, means the result is lost: the command ran (or was abandoned), and the\n"
     "   client says so at once instead of waiting for its time-out, and never takes a copy torn between two commands\n"
     "   (`command_poll`, `CS_LOST`; race_audit.md, RACE-12). The gateway's reply is then \"" + LOST_TEXT + "\".\n"),
])

edit("notes/framework/race_audit.md", [
    ("command's result. RACE-12 lies outside the fixes agreed, so these options wait for a decision.\n",
     "command's result. RACE-12 lay outside the fixes agreed first; the user then chose option A.\n"),
])
