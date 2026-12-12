"""lockin_check.cpp after gateway_retune.py: the stand-in for the engine answers command 76 as the engine does
(results[0] the frequency, results[1] 1 only when a synchronous mean started again, set by g_retune_restarted), and
check_retune gains a step with a synchronous mean, whose panel line says so.

Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "gateway/checks/lockin_check.cpp"
s = p.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
pairs = [
    ("""static double g_source_start = 0;""",
     """static double g_source_start = 0;
static bool g_retune_restarted = false;  // command 76's answer: a synchronous mean started again"""),
    ("""    if (code == CMD_SOURCE_SET) {
        out->results[0] = g_source_start;
    } else {""",
     """    if (code == CMD_SOURCE_SET) {
        out->results[0] = g_source_start;
    } else if (code == CMD_LOCKIN_RETUNE) {  // as the engine: the frequency, and whether a mean started again
        out->results[0] = args.empty() ? 0.0 : args[0];
        out->results[1] = g_retune_restarted ? 1.0 : 0.0;
    } else {"""),
    ("""    handle(R"({"type":"lockin","action":"retune","index":0})");""",
     """    g_retune_restarted = true;
    handle(R"({"type":"lockin","action":"retune","index":0,"freq_hz":1500.125})");
    g_retune_restarted = false;
    state_field(nullptr, 0, nullptr, "demod", &said);
    const std::string want_mean = "demodulator 1: retuned to 1500.125 Hz, the synchronous mean started again";
    report(said == want_mean, "retune of a synchronous mean: the panel's line", said, want_mean, said == want_mean ? 0 : 1,
           0);

    handle(R"({"type":"lockin","action":"retune","index":0})");"""),
]
for a, b in pairs:
    a, b = a.replace("\n", nl), b.replace("\n", nl)
    if s.count(a) != 1:
        sys.exit(f"not found once: {a[:60]!r}")
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8", newline="")
print("ok")
