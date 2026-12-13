"""Commands of the triggered averages in the engine executable (framework_plan.md, Section 52; interfaces.md,
Section 31).

- Code 48 SCOPE_AVERAGE: iargs[0] the action (0 set the mode and count and start again, 1 stop, 2 continue,
  3 start again), iargs[1] the mode (0 off, 1 linear, 2 exponential), iargs[2] the count (linear: records in a complete
  average, 0 until stopped; exponential: the time constant in records, at least 1). The setting is kept and set again
  after a reopen of the input, as the persistence's is.
- Code 33 SPECTRUM_SET: bit 18 of iargs[2] asks for the vector (synchronous) average, with the linear or exponential
  average code, and only with the triggered spectrum (bit 16); peak hold and the latest frame refuse it.
- Slot 9 attached with live_savg_init after the persistence's slot.

Each edit replaces text that must occur exactly once, unless its new text is there already: a second run changes
nothing. The files keep their line ends.

Usage: python engine_commands_average.py <repository root>
"""
import sys
from pathlib import Path

EDITS = {
    "engine/src/command_ring.h": [
        ("    CMD_PERSIST_SET = 39,\n",
         "    CMD_PERSIST_SET = 39,\n"
         "    // The scope's triggered average (plan Section 52): iargs[0] action (0 set and start again, 1 stop, 2 continue,\n"
         "    // 3 start again), iargs[1] mode (0 off, 1 linear, 2 exponential), iargs[2] count (linear: records in a complete\n"
         "    // average, 0 until stopped; exponential: the time constant in records, at least 1).\n"
         "    CMD_SCOPE_AVERAGE = 48,\n"),
    ],
    "engine/apps/engine_main.cpp": [
        ('    case CMD_PERSIST_SET: return "PERSIST_SET";\n',
         '    case CMD_PERSIST_SET: return "PERSIST_SET";\n    case CMD_SCOPE_AVERAGE: return "SCOPE_AVERAGE";\n'),
        ("    double persist_rate = 10.0, persist_tag = 0.0;\n",
         "    double persist_rate = 10.0, persist_tag = 0.0;\n"
         "    // The scope's triggered average as the last SCOPE_AVERAGE left it, set again after a reopen (Section 52).\n"
         "    struct {\n        ScopeAverageMode mode = SAVG_OFF;\n        uint32_t count = 0;\n    } savg_keep;\n"),
        ("            std::printf(\"scope persistence could not be set again\\n\");\n",
         "            std::printf(\"scope persistence could not be set again\\n\");\n"
         "        if (!live_savg_init(&live, kScopeAvgSlot))  // the scope's triggered average (Section 52)\n"
         "            std::printf(\"scope average could not be set up\\n\");\n"
         "        else if (savg_keep.mode != SAVG_OFF && !live_scope_average(&live, savg_keep.mode, savg_keep.count))\n"
         "            std::printf(\"scope average could not be set again\\n\");\n"),
        ("                const bool reject = (r->iargs[2] & (1u << 17)) != 0;  // leave clipped segments out (Section 51)\n",
         "                const bool reject = (r->iargs[2] & (1u << 17)) != 0;  // leave clipped segments out (Section 51)\n"
         "                const bool vector = (r->iargs[2] & (1u << 18)) != 0;  // the vector average (Section 52)\n"),
        ("                if (r->iargs[3] < 0) {\n"
         "                    DETAIL(\"requested: averaging count %lld; allowed: 0 or more\", static_cast<long long>(r->iargs[3]));\n",
         "                if (vector && (!triggered || average == AVG_PEAK_HOLD)) {\n"
         "                    DETAIL(\"requested: the vector average with averaging %u%s; it needs the triggered spectrum and a \"\n"
         "                           \"linear, exponential or latest-frame average\", average, triggered ? \"\" : \", not triggered\");\n"
         "                    fail(r, &status, 3, \"vector average needs triggered frames\");\n"
         "                    break;\n"
         "                }\n"
         "                if (r->iargs[3] < 0) {\n"
         "                    DETAIL(\"requested: averaging count %lld; allowed: 0 or more\", static_cast<long long>(r->iargs[3]));\n"),
        ("                c.reject_overload = reject;\n",
         "                c.reject_overload = reject;\n                c.vector = vector;\n"),
        ("            case CMD_SCOPE_ARM:\n            case CMD_SCOPE_OFF:\n                if (!live_ready) {\n",
         "            case CMD_SCOPE_AVERAGE: {\n"
         "                if (!live_ready) {\n"
         "                    fail(r, &status, 1, \"no input stream\");\n"
         "                    break;\n"
         "                }\n"
         "                const int64_t action = r->iargs[0], mode = r->iargs[1], count = r->iargs[2];\n"
         "                if (action < 0 || action > 3) {\n"
         "                    DETAIL(\"requested: action %lld; allowed: 0 set, 1 stop, 2 continue, 3 start again\",\n"
         "                           static_cast<long long>(action));\n"
         "                    fail(r, &status, 3, \"average action out of range\");\n"
         "                    break;\n"
         "                }\n"
         "                if (action == 0) {\n"
         "                    if (mode < 0 || mode > SAVG_EXPONENTIAL || count < 0 || count > 1000000 ||\n"
         "                        (mode == SAVG_EXPONENTIAL && count < 1)) {\n"
         "                        DETAIL(\"requested: mode %lld (0 off, 1 linear, 2 exponential), count %lld (0 to 1000000; the \"\n"
         "                               \"exponential's at least 1)\", static_cast<long long>(mode), static_cast<long long>(count));\n"
         "                        fail(r, &status, 3, \"average mode or count out of range\");\n"
         "                        break;\n"
         "                    }\n"
         "                    if (!live_scope_average(&live, static_cast<ScopeAverageMode>(mode), static_cast<uint32_t>(count))) {\n"
         "                        fail(r, &status, 3, \"scope average not available\");\n"
         "                        break;\n"
         "                    }\n"
         "                    savg_keep.mode = static_cast<ScopeAverageMode>(mode);\n"
         "                    savg_keep.count = static_cast<uint32_t>(count);\n"
         "                } else if (action == 3) {\n"
         "                    live_scope_average_restart(&live);\n"
         "                } else {\n"
         "                    live_scope_average_hold(&live, action == 1);\n"
         "                }\n"
         "                reply(r, 0, action == 0 ? \"scope average set\" : action == 1 ? \"scope average stopped\" :\n"
         "                                          action == 2 ? \"scope average continued\" : \"scope average started again\");\n"
         "                break;\n"
         "            }\n"
         "            case CMD_SCOPE_ARM:\n            case CMD_SCOPE_OFF:\n                if (!live_ready) {\n"),
    ],
}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1])
    for rel, edits in EDITS.items():
        p = root / rel
        raw = p.read_text(encoding="utf-8")
        crlf = "\r\n" in raw
        s = raw.replace("\r\n", "\n")
        done = 0
        for old, new in edits:
            if new in s:
                continue
            if s.count(old) != 1:
                sys.exit(f"{rel}: {s.count(old)} places for {old[:60]!r}; stopped")
            s = s.replace(old, new)
            done += 1
        if done:
            p.write_text(s.replace("\n", "\r\n") if crlf else s, encoding="utf-8", newline="")
        print(f"{rel}: {done} edits")


if __name__ == "__main__":
    main()
