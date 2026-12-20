"""Plan Section 107.1: its table of events by thread becomes a list, so that the plan's tables run in reading order
(Section 107 keeps Table 254 alone, Section 108 holds Tables 255 to 260, claimed first) and Table 261 is free again; in
the plan and in section107_1.md; and the index row. Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).resolve().parent

OLD_REF = "the render thread, and the main thread (Table 261).\n"
NEW_REF = "the render thread, and the main thread, as listed below.\n"
OLD_TABLE = """*Table 261. What the engine writes into the event ring, by the thread that writes it (`engine/src/events.h`; writers in
`ingest.cpp`, `input_filter.cpp`, `output.cpp`, `passthrough.cpp`, `wasapi_stream.cpp`, `alsa_stream.cpp` and
`engine_main.cpp`).*

| Thread | Events | Index | Arguments |
|---|---|---|---|
| Capture, one per input | session start, gap, refused, discontinuity, position back, long gap, time mismatch, repeat dropped, time rebase, zero run, filter change, device lost | The input's sample index | The device position, the frames filled, dropped or missing, a zero run's channel and length, a filter change's generation and settling frames |
| Render | underrun, clipped, pass offset, pass missing, pass drift, device lost | The output's index | The frames skipped and the play position, the pass-through's offsets and drift |
| Main | volume changed, effects changed, device lost | The stream's index, or 0 | Mute and level, effect bits |
"""
NEW_LIST = """The writers and what each writes (`engine/src/events.h`; writers in `ingest.cpp`, `input_filter.cpp`, `output.cpp`,
`passthrough.cpp`, `wasapi_stream.cpp`, `alsa_stream.cpp` and `engine_main.cpp`):

- **Each input's capture thread** writes session start, gap, refused, discontinuity, position back, long gap, time
  mismatch, repeat dropped, time rebase, zero run, filter change and device lost. The index is the input's sample index,
  and the arguments are the device position, the frames filled, dropped or missing, a zero run's channel and length, or
  a filter change's generation and settling frames.
- **The render thread** writes underrun, clipped, pass offset, pass missing, pass drift and device lost. The index is
  the output's index, and the arguments are the frames skipped and the play position, or the pass-through's offsets and
  drift.
- **The main thread** writes volume changed, effects changed and device lost. The index is the stream's index, or 0,
  and the arguments are mute and level, or effect bits.
"""

for p in (root / "notes/framework/framework_plan.md", here / "section107_1.md"):
    t = p.read_text(encoding="utf-8")
    assert t.count(OLD_REF) == 1 and t.count(OLD_TABLE) == 1, p
    p.write_text(t.replace(OLD_REF, NEW_REF).replace(OLD_TABLE, NEW_LIST), encoding="utf-8")

readme = root / "notes/framework/scripts_archive/README.md"
r = readme.read_text(encoding="utf-8")
anchor = "| `event_ring/renumber_table107_1.py` |"
assert r.count(anchor) == 1 and "table107_1_to_list.py" not in r
e = r.index("\n", r.index(anchor)) + 1
r = r[:e] + ("| `event_ring/table107_1_to_list.py` | 107.1's table of events by thread turned into a list, so that the plan's "
             "tables run in reading order and Table 261 is free again; committed by `commit_list107_1.py`. Argument: the "
             "repository root. | Historical |\n") + r[e:]
r = r.replace("bad record costs; Table 255, now 261) as inserted.", "bad record costs; its table, first 255, then 261, "
              "is now a list) as inserted.")
readme.write_text(r, encoding="utf-8")
print("107.1's table is now a list")
