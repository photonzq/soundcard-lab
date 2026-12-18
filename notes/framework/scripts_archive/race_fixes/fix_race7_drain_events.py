"""RACE-7 of race_audit.md: a finished event leaves the armed recorder's list at once, and its writers are joined only
once each has said it is done, so a slow disk no longer stops the reading of trigger records and the copying of other
events' frames. Edits recorder_core.h/.cpp (writer_done, rec_writer_done), recorder_main.cpp (the draining list, the
state and status, the exit), recorder_check.cpp (the writer's done flag behind a stalled disk).
Usage: python fix_race7_drain_events.py <repository root>"""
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


edit("gateway/recorder/recorder_core.h", [
    ("    std::string error;  // \"\" when there is none\n    bool has_error;\n",
     "    std::string error;  // \"\" when there is none\n    bool has_error;\n"
     "    bool writer_done;   // the writer thread has closed the files and written the last sidecar\n"),
    ("// Wait for the writer to drain and close the files.\nvoid rec_wait(StreamRecorder* r);\n",
     "// Wait for the writer to drain and close the files.\nvoid rec_wait(StreamRecorder* r);\n"
     "// True once the writer has finished (or never started), so that rec_wait returns at once: the armed recorder joins a\n"
     "// finished event's writers only then, instead of waiting while it drains its queue (race_audit.md, RACE-7).\n"
     "bool rec_writer_done(StreamRecorder* r);\n"),
])

edit("gateway/recorder/recorder_core.cpp", [
    ("    r->error.clear();\n    r->has_error = false;\n    r->started_utc.clear();\n",
     "    r->error.clear();\n    r->has_error = false;\n    r->writer_done = false;\n    r->started_utc.clear();\n"),
    ("    if (!write_sidecar(r, \"ended\", &serr) && !failed) {\n"
     "        std::lock_guard<std::mutex> lock(r->mu);\n"
     "        r->error = \"OSError: \" + serr;\n"
     "        r->has_error = true;\n"
     "        r->ended = \"write error\";\n"
     "    }\n}\n",
     "    if (!write_sidecar(r, \"ended\", &serr) && !failed) {\n"
     "        std::lock_guard<std::mutex> lock(r->mu);\n"
     "        r->error = \"OSError: \" + serr;\n"
     "        r->has_error = true;\n"
     "        r->ended = \"write error\";\n"
     "    }\n"
     "    std::lock_guard<std::mutex> lock(r->mu);\n"
     "    r->writer_done = true;  // the last thing it does: joining it no longer waits (rec_writer_done)\n"
     "}\n"),
    ("void rec_wait(StreamRecorder* r) {\n    if (r->writer.joinable()) r->writer.join();\n}\n",
     "void rec_wait(StreamRecorder* r) {\n    if (r->writer.joinable()) r->writer.join();\n}\n\n"
     "bool rec_writer_done(StreamRecorder* r) {\n"
     "    if (!r->writer.joinable()) return true;\n"
     "    std::lock_guard<std::mutex> lock(r->mu);\n"
     "    return r->writer_done;\n"
     "}\n"),
])

edit("gateway/recorder/recorder_main.cpp", [
    ("    std::vector<ArmedEvent*> events;  // in flight: open, or closed and still writing\n",
     "    std::vector<ArmedEvent*> events;  // in flight: open, or closed and still copying\n"
     "    std::vector<ArmedEvent*> draining;  // copied, their writers still writing to disk; oldest first (RACE-7)\n"),
    ("    ArmedEvent* e = a->events.empty() ? nullptr : a->events.back();\n",
     "    ArmedEvent* e = !a->events.empty() ? a->events.back() : !a->draining.empty() ? a->draining.back() : nullptr;\n"),
    ("            // the events whose recorders have all ended\n"
     "            for (size_t i = 0; i < a->events.size();) {\n"
     "                ArmedEvent* e = a->events[i];\n"
     "                bool done = true;\n"
     "                for (StreamRecorder* r : e->recs) done = done && rec_ended(r);\n"
     "                if (!done) {\n"
     "                    ++i;\n"
     "                    continue;\n"
     "                }\n"
     "                for (StreamRecorder* r : e->recs) {\n",
     "            // The events whose recorders have all ended leave the list at once; their writers may still be writing\n"
     "            // their queues to disk (up to the queue's 60 s by default). They are joined once each has finished,\n"
     "            // oldest first, so that the names are listed in order: waiting for them here would stop the reading of\n"
     "            // the trigger's records and the copying of every other event's frames (race_audit.md, RACE-7).\n"
     "            for (size_t i = 0; i < a->events.size();) {\n"
     "                ArmedEvent* e = a->events[i];\n"
     "                bool done = true;\n"
     "                for (StreamRecorder* r : e->recs) done = done && rec_ended(r);\n"
     "                if (!done) {\n"
     "                    ++i;\n"
     "                    continue;\n"
     "                }\n"
     "                a->draining.push_back(e);\n"
     "                a->events.erase(a->events.begin() + static_cast<std::ptrdiff_t>(i));\n"
     "            }\n"
     "            while (!a->draining.empty()) {\n"
     "                ArmedEvent* e = a->draining.front();\n"
     "                bool written = true;\n"
     "                for (StreamRecorder* r : e->recs) written = written && rec_writer_done(r);\n"
     "                if (!written) break;\n"
     "                for (StreamRecorder* r : e->recs) {\n"),
    ("                delete e;\n"
     "                a->events.erase(a->events.begin() + static_cast<std::ptrdiff_t>(i));\n"
     "            }\n"
     "            if (a->ended.empty() && a->events.empty() && !a->j.armed)\n",
     "                delete e;\n"
     "                a->draining.erase(a->draining.begin());\n"
     "            }\n"
     "            if (a->ended.empty() && a->events.empty() && a->draining.empty() && !a->j.armed)\n"),
    ("                       : !a->events.empty() ? (a->j.armed ? \"recording\" : \"recording, disarmed\")\n",
     "                       : !a->events.empty() || !a->draining.empty() ? (a->j.armed ? \"recording\"\n"
     "                                                                       : \"recording, disarmed\")\n"),
    ("            if (!a->ended.empty() && a->events.empty()) break;\n",
     "            if (!a->ended.empty() && a->events.empty() && a->draining.empty()) break;\n"),
    ("    // the end: every recorder finished, the last status beside the files (with every event's name)\n"
     "    events_finish(a, a->ended.empty() ? \"stopped\" : a->ended.c_str());\n",
     "    // the end: every recorder finished, the last status beside the files (with every event's name); the events\n"
     "    // still writing come first, being the older\n"
     "    events_finish(a, a->ended.empty() ? \"stopped\" : a->ended.c_str());\n"
     "    a->events.insert(a->events.begin(), a->draining.begin(), a->draining.end());\n"
     "    a->draining.clear();\n"),
])

edit("gateway/checks/recorder_check.cpp", [
    ("    check(\"the queue goes full after two packets\", rec_poll(&stopped) && stopped.next_index == 40);\n"
     "    rec_finish(&stopped, \"stopped\");\n"
     "    resume.store(true);\n"
     "    rec_wait(&stopped);\n",
     "    check(\"the queue goes full after two packets\", rec_poll(&stopped) && stopped.next_index == 40);\n"
     "    rec_finish(&stopped, \"stopped\");\n"
     "    check(\"RACE-7: finished behind a stalled disk, the recorder has ended at once and its writer is not done\",\n"
     "          rec_ended(&stopped) && !rec_writer_done(&stopped));\n"
     "    resume.store(true);\n"
     "    const auto drained = std::chrono::steady_clock::now() + 5s;\n"
     "    while (!rec_writer_done(&stopped) && std::chrono::steady_clock::now() < drained) std::this_thread::sleep_for(1ms);\n"
     "    check(\"RACE-7: once the disk lets it, the writer says it is done\", rec_writer_done(&stopped));\n"
     "    rec_wait(&stopped);\n"),
])
