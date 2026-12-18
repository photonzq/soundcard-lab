"""interfaces.md Section 6 after RACE-3 (race_audit.md): a paragraph on an urgent stop and the starts around it.
Usage: python notes_race3_interfaces.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes/framework/interfaces.md"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")
anchor = ("(read by code 43), and for each tone its phase reference under a sequence count (read by the generator trigger).\n"
          "\n## 7. Atomic operations from Python: the helper library\n")
if s.count(anchor) != 1:
    raise SystemExit(f"{s.count(anchor)} matches for the end of Section 6")
s = s.replace(anchor,
              "(read by code 43), and for each tone its phase reference under a sequence count (read by the generator trigger).\n"
              "\n"
              "**An urgent stop and the starts around it.** An urgent stop silences every tone and source at the render thread's\n"
              "next block. Until the render thread has applied it, codes 20 and 40 and the FRA's starts are refused with \"Stop\n"
              "still settling. Try again.\". A tone or source start that the command thread took before the stop, and that would\n"
              "be posted after it (a long sequence takes up to about 100 ms to build), is refused with \"Stopped while starting.\".\n"
              "As a backstop, every change the command thread posts carries the stop the render thread had applied when the\n"
              "command was taken, and the render thread drops a tone start, a source start or rebuild, or an FRA start whose\n"
              "stop is older than the one it has applied since, so that nothing taken before a stop plays after it, whatever the\n"
              "timing (race_audit.md, RACE-3). The engine's console says how many starts a stop dropped this way.\n"
              "\n## 7. Atomic operations from Python: the helper library\n")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("interfaces.md: Section 6, the urgent stop and the starts around it")
