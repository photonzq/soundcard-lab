"""The FRA page's Align time (s) as the kept setting align_s (default 1 s): in the gateway's state defaults, in a
preset's FRA section (saved, accepted, loaded), and in preset_file_format.md's FRA table. Run from the repository's
root."""
import pathlib

def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes(); crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1: raise SystemExit(f"{path}: expected one {old[:70]!r}, found {n}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, "ok")

edit("gateway/src/state_defaults.inc", [(
    'R"json("dwell_ms":240.0,"sweep_s":2.0,"order":15,"repeats":4,"timeout_s":10.0,"trigger_level":0.05,)json"\n'
    '        R"json("tail_s":1.0,"filtered":false,',
    'R"json("dwell_ms":240.0,"sweep_s":2.0,"order":15,"repeats":4,"timeout_s":10.0,"trigger_level":0.05,)json"\n'
    '        R"json("tail_s":1.0,"align_s":1.0,"filtered":false,')])
edit("gateway/src/preset.cpp", [
    ('''    keys(d, s, f, {"normalize", "low_hz", "high_hz", "points", "level_dbfs", "level", "settle_ms", "dwell_ms", "sweep_s",
                   "order", "repeats", "trigger_level", "timeout_s", "tail_s", "filtered", "gate"});''',
     '''    keys(d, s, f, {"normalize", "low_hz", "high_hz", "points", "level_dbfs", "level", "settle_ms", "dwell_ms", "sweep_s",
                   "order", "repeats", "trigger_level", "timeout_s", "tail_s", "align_s", "filtered", "gate"});'''),
    ('''                           "points", "level_dbfs", "level", "settle_ms", "dwell_ms", "sweep_s", "order", "repeats",
                           "trigger_level", "timeout_s", "tail_s", "filtered", "gate"});''',
     '''                           "points", "level_dbfs", "level", "settle_ms", "dwell_ms", "sweep_s", "order", "repeats",
                           "trigger_level", "timeout_s", "tail_s", "align_s", "filtered", "gate"});'''),
    ('''                          "dwell_ms", "sweep_s", "order", "repeats", "trigger_level", "timeout_s", "tail_s", "filtered",
                          "gate"});''',
     '''                          "dwell_ms", "sweep_s", "order", "repeats", "trigger_level", "timeout_s", "tail_s", "align_s",
                          "filtered", "gate"});'''),
])
edit("notes/framework/preset_file_format.md", [(
    "| `settle_ms`, `dwell_ms`, `sweep_s`, `order`, `repeats`, `trigger_level`, `timeout_s`, `tail_s` | As the FRA page's fields |",
    "| `settle_ms`, `dwell_ms`, `sweep_s`, `order`, `repeats`, `trigger_level`, `timeout_s`, `tail_s`, `align_s` | As the FRA page's fields (`align_s`: Align time (s), framework_plan.md, Section 89) |")])
