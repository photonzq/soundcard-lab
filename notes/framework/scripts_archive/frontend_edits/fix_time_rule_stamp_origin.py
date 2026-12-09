r"""The test source's time stamps from an origin (TestSourceConfig.qpc_base_100ns, default 0), so that a stamp early
by seconds stays a valid stamp, as the performance counter counts from the computer's start; the time-stamp checks of
core_checks.cpp set it to 100 s. Each anchor must occur once.
Run from the repository root:  python fix_time_rule_stamp_origin.py .
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
D = "notes/framework/scripts_archive/engine_diagnostics/"


def patch(rel, edits):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in edits:
        if s.count(old) != 1:
            sys.exit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))
    print("edited", rel)


patch(D + "test_source.h", [
    (r"""    uint64_t total_frames;    // stop after this many device frames; 0 runs until *stop is set
};
""",
     r"""    uint64_t total_frames;    // stop after this many device frames; 0 runs until *stop is set
    uint64_t qpc_base_100ns = 0;  // the time stamp of device frame 0 (the performance counter does not start at 0)
};
"""),
])
patch(D + "test_source.cpp", [
    (r"""        uint64_t qpc = static_cast<uint64_t>(static_cast<double>(clock) * 1e7 / cfg->sample_rate);
""",
     r"""        uint64_t qpc = cfg->qpc_base_100ns + static_cast<uint64_t>(static_cast<double>(clock) * 1e7 / cfg->sample_rate);
"""),
])
patch(D + "core_checks.cpp", [
    (r"""        cfg.faults[0] = {k.at, FAULT_STAMP_OFFSET, k.frames, k.early};
        cfg.n_faults = 1;
""",
     r"""        cfg.faults[0] = {k.at, FAULT_STAMP_OFFSET, k.frames, k.early};
        cfg.n_faults = 1;
        cfg.qpc_base_100ns = 1000000000;  // 100 s, so that a stamp 5 s early is still a time
"""),
])
