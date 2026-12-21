"""framework_plan.md Section 119.4, the engine: codes 20 (TONE_SET) and 40 (SOURCE_SET) take the output mask as it is,
cut to the stream's outputs, so that 0 plays on no output (engine/apps/engine_main.cpp). The anchors must occur once;
the file keeps its line endings.

Usage: python edit_no_output_engine.py <repository root>"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "engine" / "apps" / "engine_main.cpp"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
for a, b in [
    ("                    c.channel_mask = r->iargs[0] ? static_cast<uint32_t>(r->iargs[0]) & all_channels : all_channels;\n",
     "                    // the outputs of the mask that the stream has; 0 plays on none, as a row that only modulates\n"
     "                    // another (interfaces.md, Section 5; framework_plan.md, Section 119)\n"
     "                    c.channel_mask = static_cast<uint32_t>(r->iargs[0]) & all_channels;\n"),
    ("                q.channel_mask = r->iargs[1] ? static_cast<uint32_t>(r->iargs[1]) & all_channels : all_channels;\n",
     "                q.channel_mask = static_cast<uint32_t>(r->iargs[1]) & all_channels;  // 0: no output, as for a tone\n"),
]:
    if s.count(a) != 1:
        raise SystemExit(f"anchor found {s.count(a)} times: {a[:70]!r}")
    s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(f"engine/apps/engine_main.cpp written ({'CRLF' if crlf else 'LF'})")
