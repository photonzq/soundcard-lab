"""performance_review.md, "Faster frame rates": the Linux computer's matrix over the cable and over Wi-Fi (table from
frame_rate_linux_table.py) and what limits it there, in place of the sentence that said it was run on Windows only.

    python frame_rate_linux_notes.py REPOSITORY_ROOT TABLE"""
import sys
from pathlib import Path

root = Path(sys.argv[1])
table = Path(sys.argv[2]).read_text(encoding="utf-8").strip()
p = root / "notes/framework/performance_review.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
old = """The matrix was run on the Windows computer only; on the Linux computer the engine's loop already kept its 2 ms, so
there only the pictures' schedule and the new option apply. What is left on the engine's"""
new = """### On the Linux computer

The same matrix with the engine and the gateway on the Linux computer and the page on the Windows one, each cell over
the cable, then over Wi-Fi. Two cable cases (30 passes, off and 32 traces at 10) were measured again, because another
program ran on the Windows computer during them; the table has the second measurement.

TABLE

The page drew 53 to 60 frames a second (51 in the heaviest case), and the pictures came as asked at 10 a second and at
about 18 of 20. Above that, pictures and scope traces stopped at about 40 to 56 a second whatever was asked: 23 to 27
pictures at 30, 37 to 44 at 60, 45 to 56 at 100, and 22 to 25 scope traces at 30 passes. The limit lies before the
network: a client on the Linux computer itself received 47 scope traces and 48 pictures a second from the gateway at 120
passes, and the engine published 42 of each a second, while its input brought about 189 blocks of samples a second. With
the scope's auto trigger a trace waits for a trigger in the input, and a picture for a new trace; the headset
microphone's noise on that computer gives about 42 to 47 triggers a second, where the Windows computer's microphone
gave 83 to 94, so there the input's triggers set the ceiling, not the engine's loop, the gateway or the link. This is
inferred from these counts: a tone with the generator trigger, which would make the rate exact, was not played, since it
would have played into the headset. The page's main thread was 13 to 38 % busy, 55 and 66 % in the two heaviest cases
over Wi-Fi (in the second the infinite persistence's pictures had grown to 60 kB: 3.3 MB/s and 51 drawn frames), less
than on Windows since the page received fewer frames. The engine used about 3.3 % of a core without persistence and 7.5
to 9.4 % at 60 or 100 pictures a second, the gateway 1.3 to 3.9 %. The spectrogram's intervals spread 3.5 to 17 ms, more
than the 4 ms of the earlier cable runs; that is not explained yet.

What is left on the engine's""".replace("TABLE", table)
assert s.count(old) == 1
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", p)
