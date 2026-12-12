"""The sidecar's `time` in the documents: interfaces.md Section 15.5, the recording guide's Section 11, and plan Section
41.7 with the checks' results. Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, s.count(o), o[:80]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


TIME_CONTRACT = """mean LR, LL, RR, and RL, respectively. These bits carry through to the filtered block log. The block record
size and discontinuity flags retain their existing meaning.

**Its absolute time.** `started_utc` is the recorder's wall clock, to the second, when it opened the files, and no
sample's time; the sidecar's `time` gives that. The block records' `qpc_100ns` are on the engine's packet clock
(`CLOCK_MONOTONIC` on Linux, the performance counter on Windows, in 100-ns units; `engine/src/platform_*.cpp`,
`plat_monotonic_100ns`), which counts from the machine's start and has no date. `time` holds `clock` (that clock's
name), `units` (`100 ns`), `utc_epoch` (`1601-01-01T00:00:00Z`: UTC is counted in 100-ns units from then, as a Windows
FILETIME and the engine's `plat_utc_100ns`), `synchronized` (whether the system keeps its clock synchronized, from
`adjtimex` on Linux; null on Windows, where it is not known), `anchors`, and the first frame's time:
`first_frame_clock_100ns` (on the packet clock), `first_frame_utc_100ns` and `first_frame_utc` (text to the
microsecond), and `first_frame_packets` (how many packets gave it).

- An anchor is `[clock, utc, half_gap]`: the packet clock and UTC read together, the clock's value the middle of two
  reads around the UTC read, and half the time between those two, the anchor's uncertainty; the best of five tries.
  The recorder takes one at the start, one every 60 s and one at the end, about 60 bytes of the sidecar each, 180 in
  three hours. One costs 0.3 µs on the Linux test machine and 0.4 to 1.8 µs on the Windows test computer
  (`gateway/checks/recorder_check.cpp`). On Linux the time service steers UTC and `CLOCK_MONOTONIC` alike, so their
  difference changes only when the clock is stepped, which the anchors show; on Windows the performance counter is
  never steered while UTC is, and the anchors follow the drift between them.
- The first frame's packet-clock time is the mean, over the first 100 packets that carry a time, of each packet's time
  less its frames from the first frame at the nominal rate: a hundred packets divide the packets' scatter by ten, while
  a rate 19 ppm off adds about 10 µs over that second. Its UTC is the nearest anchor's UTC plus the packet clock's
  difference from it. Any other frame's time follows from its index, with the block records near it or the rate.
- What it does not hold: the time between the sound at the converter and the packet's time, a few milliseconds and the
  device's own, which only a loopback measurement can find; and UTC itself is only as good as the time service, within
  a few milliseconds on the Linux test machine (plan Section 41.5). The integers of 100-ns UTC pass $2^{53}$, so a
  JavaScript reader takes `first_frame_utc`."""

patch("notes/framework/interfaces.md", [(
"""mean LR, LL, RR, and RL, respectively. These bits carry through to the filtered block log. The block record
size and discontinuity flags retain their existing meaning.""", TIME_CONTRACT)])

GUIDE = """`interfaces.md`, Section 15.1, so a recording of the input cannot yet say from its own files what was played.

## 11. The absolute time of a sample

`started_utc` says only to the second when the recorder began; the sidecar's `time` gives each sample's UTC
(`interfaces.md`, Section 15.5, "Its absolute time"). Frame $k$ of the file is engine index `first_index` $+ k$, and its
UTC, in 100-ns units since 1601, is about

$$u_k = u_0 + \\frac{k}{f_s} \\times 10^7,$$

with $u_0$ the sidecar's `first_frame_utc_100ns` and $f_s$ the `sample_rate`. Over a long recording the card's own
clock runs a few to tens of parts per million off (19 ppm slow on the Linux test machine, plan Section 41.5), so for a
frame far from the start take the packet clock's time from the block record that holds it, and the anchor nearest to
that time: UTC $=$ the anchor's UTC $+$ (the packet clock's time $-$ the anchor's clock). In Python:

```python
import json, datetime
side = json.load(open("NAME_input.json"))
t = side["time"]
u0, fs = t["first_frame_utc_100ns"], side["sample_rate"]
def utc_of_frame(k):  # k: the frame's position in the file
    u = u0 + k * 1e7 / fs
    return datetime.datetime(1601, 1, 1, tzinfo=datetime.timezone.utc) + datetime.timedelta(microseconds=u / 10)
print(t["first_frame_utc"], utc_of_frame(48000))
```

The time is that of the packet that carried the sample to the engine, not of the sound at the microphone: the
converter and the driver add a delay of their own, a few milliseconds, which only a loopback measurement finds. The
sidecar says whether the system's clock was synchronized (`synchronized`, on Linux); unsynchronized, UTC drifts with
the machine's crystal."""

patch("gateway/recorder/recording_guide.md", [(
"""`interfaces.md`, Section 15.1, so a recording of the input cannot yet say from its own files what was played.""",
GUIDE)])

PLAN = """folder refused with no folder made.

### 41.7 The absolute time of a recording

A recording said when it began only by `started_utc`, the recorder's wall clock to the second, taken when it opened
its files: its first frame can lie hundreds of milliseconds from it (the device's buffer, up to 200 ms here, and the
30 ms copy), and up to 10.6 s before it with a start in the past. The packets' times in the block records are precise,
but on a clock that counts from the machine's start. The sidecar now pairs that clock with UTC and gives the first
frame's UTC (interfaces.md, Section 15.5, "Its absolute time"; the recording guide, Section 11), at the user's
condition that the cost be low: an anchor costs 0.26 µs on the Linux test machine and 0.4 to 1.8 µs on the Windows
test computer, one a minute, and about 60 bytes of the sidecar; nothing changes in the engine.

`recorder_check` checks the fields against its synthetic engine, whose packets carry exactly 10 000 times their first
index, and finds the first frame's time exactly. `scripts_archive/recorder_limit/time_live_check.py` records the input
and the output for 130 s with the engine and passed 14 of 14 on each system: four anchors, each read within 0.1 µs;
UTC and the packet clock advancing alike between them to 0.01 ppm; the first frame's time against a straight line
through every packet of the block file within 54 µs (input) and 151 µs (output) on Linux, whose packets scatter by 606
µs and 67 µs rms, and within 0.3 µs and 2.4 µs on Windows, whose input packets scatter by 7.3 µs rms; and its UTC 0.27
to 0.93 s after `started_utc`'s whole second. What it leaves open is the delay inside the device, between the sound at
the converter and the packet's time."""

patch("notes/framework/framework_plan.md", [(
"""folder refused with no folder made.
""", PLAN + "\n")])
