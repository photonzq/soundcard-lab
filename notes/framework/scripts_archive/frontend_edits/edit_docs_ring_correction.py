"""interfaces.md Section 15.5: the ring's size rounded up to a power of two, and the stall the queue and the ring bridge
(the margin of a tenth of a second belongs to a start in the past only)."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)


rep(r"""1. The engine's ring holds the newest $T_\mathrm{ring}$ of the stream (10 s by default, the engine's `--ring-seconds`).
   The recorder copies the new frames every 30 ms (`--poll-ms`), so the ring has to bridge only the time between two
   copies. It takes $4\,n f_s T_\mathrm{ring}$ bytes for $n$ channels at the sample rate $f_s$, for a stereo stream at
   48 kHz $4 \times 2 \times 48\,000 \times 10 = 3.84$ MB, the same however long the recording.""",
    r"""1. The engine's ring holds the newest $C$ frames of the stream, $C = \mathrm{next\_pow2}(T_\mathrm{ring} f_s)$, the
   power of two at or above the frames of $T_\mathrm{ring}$ (10 s by default, the engine's `--ring-seconds`;
   `engine/src/engine_host.cpp`): at the sample rate $f_s = 48$ kHz, $C = 524\,288$ frames, 10.92 s. The recorder copies
   the new frames every 30 ms (`--poll-ms`), so the ring has to bridge only the time between two copies. It takes
   $4\,n\,C$ bytes for $n$ channels, for a stereo stream at 48 kHz $4 \times 2 \times 524\,288 = 4.19$ MB, the same
   however long the recording.""")
rep(r"""A disk that stalls is bridged for about $T_q + T_\mathrm{ring} - K/f_s - 0.1$ s, with $K$ the largest write of the
stream (the recorder keeps a tenth of a second of margin in the ring): some 70 s with the defaults. A recorder that
stalls itself, such as a frozen process, is bridged only by the ring.""",
    r"""A disk that stalls is bridged for

$$T_q + \frac{C - K}{f_s},$$

with $K$ the stream's largest write (its device buffer, in frames): while the queue is full the copy pauses, and then
the ring's whole slack $C - K$ applies. With the defaults and $K = 9600$ frames (a buffer of 0.2 s) at 48 kHz that is
$60 + (524\,288 - 9600)/48\,000 = 60 + 10.72 = 70.7$ s. A recorder that stalls itself, such as a frozen process, is
bridged only by the ring's slack, 10.72 s. The tenth of a second of margin that `record.py` keeps applies only to a
start in the past (`--pre`), which reaches back at most $(C - K)/f_s - 0.1$ s, 10.62 s here.""")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("interfaces.md Section 15.5: ring size and stall corrected")
