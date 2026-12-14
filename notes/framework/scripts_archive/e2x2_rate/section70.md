## 70. A slip test anyone can run: how often an interface's alignment slips, and under which conditions

Section 69 found that the E2x2 inserts whole packets of silence into its playback soon after its streams open, which
moves the output-to-input alignment by 48 or 72 frames at 192 kHz. How often that happens, and whether it depends on
the conditions, such as the power supply, the port, the cable, the rate or the host's load, needs many openings under
each condition. `frontend/checks/loopback_slip_test.py` repeats the probe of Section 69.1 for any interface, decides in
each opening whether it slipped, and keeps every opening, labelled with its condition, as one line of a results file
that a summary compares.

### 70.1 One opening is recorded and searched for slips, zero runs and dips

The test starts the engine in exclusive mode on the interface whose name contains `--device`, at the rate given, plays
one tone (1 kHz at $-10$ dBFS peak by default) on the outputs given (1 and 3 by default: the cabled analog loop and the
E2x2's digital loop) and records the inputs given (1 to 3) and the engine's output ring for `--seconds` (100 by
default), from about 0.5 s after the streams opened. It then searches each channel:

- every whole cycle of the tone (192 frames at 1 kHz and 192 kHz) is demodulated, and a cycle whose amplitude falls
  below half the channel's median or whose phase moves by more than 0.05 rad from the previous one belongs to an
  event; each event carries its lasting phase step, the median phase over 50 cycles after it minus that over 50
  cycles before it, turned into frames by Eq. (255), positive for a longer delay;
- every run of two or more exact zeros with signal on both sides is listed with its length in frames and in USB packets
  of 125 µs [U4];
- a slip is a lasting step of a whole, non-zero number of frames (within 0.05 frame), merged across inputs that step
  within 0.1 s of each other, and it is listed with its time after the streams started, its size in frames and packets,
  the inputs that carry it and the longest zero run at the same time;
- the engine's counters over the opening, the events of its output ring and, on Linux, the kernel's USB and power
  messages during the opening are kept with it.

A first trial of two openings of 10 s on the E2x2 at 192 kHz found one slip, of 48 frames (two packets) at 1.54 s after
the streams started, on inputs 1 to 3 together and with 48 zero frames on the digital loop; the output ring and the
engine's counters held nothing. Slips therefore also come within the first two seconds, which the probe of Section 69
did not record.

### 70.2 Conditions are compared by their share of openings that slipped

Each run appends its openings to a results file (`slip_results.jsonl` by default) under its label, and `--summary`
reports for each label the openings, the share that slipped with its 95 % interval (Clopper and Pearson's, from the
beta distribution), the slips' times and sizes, how many came with a zero run, the zero runs, the events of the output
ring and the increments of the engine's counters, and for each pair of labels the two-sided p of Fisher's exact test of
the share that slipped:

```
python frontend/checks/loopback_slip_test.py --openings 30 --label "supply A"
python frontend/checks/loopback_slip_test.py --openings 30 --label "supply B"
python frontend/checks/loopback_slip_test.py --summary slip_results.jsonl
```

An opening of 100 s takes about 115 s with the engine's start and stop, its analysis and the pause between openings, so 30
openings take close to an hour. The test prints a line when each opening starts and one when it ends, with its result
and the line of the results file it was appended as, and between them a status line with the seconds recorded, the
tally so far and the time left in the series; the results file's full path is printed when the run starts. Thirty openings per condition tell a share of 40 % from one of 10 % (12 of 30 against 3 of 30 gives
$p = 0.015$) but not from one of 20 % (12 of 30 against 6 of 30 gives $p = 0.16$), and the 95 % interval of 12 of 30
runs from 23 to 59 %.

### 70.3 What the test cannot see

- A slip in the first 0.5 s after the streams open is not recorded.
- One tone gives a step only modulo its period: at 1 kHz and 192 kHz the period is 192 frames, so a slip of 192 frames
  leaves the phase unchanged and one of 144 frames reads as $-48$ frames. A zero run on a digital loop still shows such
  a slip with its true length, and a second run at another frequency (`--freq 750` gives 256 frames a cycle at 192 kHz)
  tells the cases apart.
- A real change of what lies in the loop that equals a whole number of frames would be called a slip; with a cable or a
  digital loop in the loop that does not arise.
