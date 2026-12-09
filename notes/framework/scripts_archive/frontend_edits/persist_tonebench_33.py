"""notes/tonebench_analysis.md, Section 3.3: what the engine does now that the engine's intensity grading is built."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
old = """Our engine already evaluates the trigger over all the data, in time order, and keeps only the newest record for the
page; the gateway forwards that record at the display rate, as a minimum-maximum pair per pixel column when the record
holds more than two samples per pixel (`framework/interfaces.md`, the `scope` message). So the arrangement of Figure 2
is what we would get by building the display in the page, with the same limit. The engine is the better place: it sees
every triggered record, can add each one to a hit buffer at once, and can publish a snapshot of the buffer at the
display rate for the gateway to forward as an image, which the page paints with the spectrogram's colour maps
(Figure 3). The page then only paints, and the counting no longer depends on how fast the page updates."""
new = """Our engine evaluates the trigger over all the data, in time order, and the page draws the newest record, which the
gateway forwards at the display rate as a minimum-maximum pair per pixel column when the record holds more than two
samples per pixel (`framework/interfaces.md`, the `scope` message). Building the display in the page would therefore
give the arrangement of Figure 2, with the same limit. The engine is the better place, and the suggestion is now built
there (`framework/interfaces.md`, Section 24): the scope keeps every accepted trigger in a queue until its
post-trigger frames have arrived, takes records that do not overlap (each must start at or after the end of the one
before, the rule assumed in Eq. 4's example), adds each record to a hit buffer per channel, and publishes a snapshot of
the buffer at the display rate, which the gateway forwards as an image and the page paints in the channel's colour or
with the spectrogram's colour maps (Figure 3). The page then only paints, and the counting no longer depends on how
fast the page updates: with the generator trigger on a 1 kHz tone and records of 2 ms, the engine counted 498.5
records a second against the 500 that the rule gives."""
assert s.count(old) == 1
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")
