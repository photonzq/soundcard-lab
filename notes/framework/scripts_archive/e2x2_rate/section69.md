## 69. Packets lost or inserted below ALSA: a chopped output and the two-packet slip

On the Linux computer of Section 65 the E2x2's loops twice came back wrong while the program's own output ring held a
clean sine and none of its counters, ALSA's state or the kernel's log reported anything. Once, a third of the USB
packets were lost and the signal came back chopped; and in a clean connection, two packets of silence were inserted into
the playback once, which is the 48-frame slip of Sections 24.6 and 65.4. Both happen below the program, where it cannot
see them, and both change what it measures. This section records how they were found, so that the same probes can tell
next time.

### 69.1 The probes look at both rings and at ALSA's pointers

`scripts_archive/e2x2_rate/e2x2_chop_probe.py` starts the engine on the interface in exclusive mode (as the user's run
script did: `--capture-device E2x2 --render-device E2x2 --rate 192000`), plays 1 kHz at $-10$ dBFS on output 1 (the
cabled analog loop) and output 3 (the device's digital loop), and records for a set time what the engine wrote to its
output ring and what came back on inputs 1 to 3, with the streams' counters, every block record that carries a flag, the
engine's events and ALSA's status of both PCMs every 20 ms. `e2x2_chop_analyse.py` demodulates every whole cycle of the
tone (192 frames at 192 kHz) and reports the cycles whose amplitude falls below half or whose phase moves by more than
0.05 rad, lasting phase steps in frames, and runs of exact zeros. `e2x2_rate_probe.py` counts over 15 s how fast each
stream's write count and ALSA's hardware pointer of each PCM advance against the monotonic clock. Their records are in
`research_records/e2x2_link/`.

### 69.2 A bad connection lost a third of the packets without a trace

After the interface had been unplugged and plugged back into the computer's USB-C port, the output ring held every one
of its 60 000 cycles at $-10.00$ dBFS, while every input came back chopped: at 192 kHz 21 % of the cycles of input 1
fell below half amplitude and 88 % moved in phase by more than 0.05 rad, input 1 held 6389 runs of exactly 24 zero
frames (one packet at 192 kHz, Eq. 253), and the digital loop of input 3 read $-14.6$ instead of $-10.0$ dBFS. The same
happened at 48 kHz (17 % and 95 %) and at 96 kHz (17 % and 94 %), so it was not a matter of the bus's bandwidth.
Table 134 shows where the frames went.

*Table 134. How fast the E2x2's streams advanced at 192 kHz, over 10 or 15 s, in frames per second and in per cent of
192 000.*

| Connection and streams | ALSA capture pointer | ALSA playback pointer | Engine's measured capture rate |
|---|---|---|---|
| Bad connection, both streams | 130 306 (67.9 %) | 191 955 (99.98 %) | 130 140 Hz |
| Bad connection, capture alone | 137 933 (71.8 %) | none | 139 602 Hz |
| Bad connection, playback alone | none | 191 952 (99.97 %) | none |
| Bad connection after one more replug | 140 485 (73.2 %) | 191 966 (99.98 %) | 138 422 Hz |
| After the cable was changed and the first one plugged in again | 192 004 (100.00 %) | 192 004 (100.00 %) | 191 998 Hz |

The capture's pointer advanced at 68 to 73 % of the nominal rate, with or without the playback, while the playback's
advanced at the full rate. About a third of the device's capture packets therefore never reached ALSA, and the digital
loop's zeros show that playback packets were lost on their way into the device as well. Isochronous transfers carry no
retry: a link that corrupts packets loses them silently, while control and bulk transfers (enumeration, the HID channel
of Section 66) retry and work, so the device looks healthy. ALSA counts no xrun because the capture simply delivers fewer
frames, and the engine's counters flag only what the stream reports. The engine's time rule compares each packet's
position advance with the time since the previous packet (`engine/src/ingest.cpp`, with the 5 ms tolerance set in
`engine/apps/engine_main.cpp`), so a steady loss of a third of the frames, about 0.7 ms on packets about 2 ms apart,
never reached it. The kernel's log held nothing either; the lines
"xHCI host controller not responding, assume dead" and "HC died" that it held came 0.06 to 12 s after each unplugging,
when the Thunderbolt firmware takes the USB-C port's controller off the PCI bus because nothing is plugged in. Unplugging
and plugging the same cable into the same port did not help; changing to another cable and back to the first one did,
so the fault lay in the connection, the plug's seating or its orientation, not in the program or the controller's state.

Only the engine's measured rate showed it: 130 140 Hz against 192 000 Hz. A warning when a stream's measured rate
departs from its nominal rate would have shown the fault at once; the threshold (a crystal's 100 ppm, 0.1 % or 1 %) is
the user's choice, and nothing of it is built.

### 69.3 In a clean connection, two packets of silence were inserted into the playback

In the first 30 s recording after the connection was clean, both pointers advanced at 100.00 % and the digital loop
read exactly $-10.00$ dBFS, but at 23.33 s after the capture started input 3 returned exactly 48 zero frames, two
packets, and from that instant every input lagged by exactly 48.00 frames: the phase of each cycle stepped by
$-1.5708$ rad on inputs 1, 2 and 3 alike and stayed there (Figure 169). The sine resumed after the zeros at the sample
value where it had stopped, so no data was lost: two packets of silence were inserted into the playback between ALSA's
buffer and the device's converter, and everything after them reached the converter 250 µs later. The output ring held a
whole sine, ALSA's playback pointer did not move differently, and the engine's counters and block records flagged
nothing. This is the slip of Section 65.4 and of the gain-stability run of Section 24.6, now with its mechanism: the
alignment of output and input changes because silence enters the playback path below the program, not because the
capture loses frames.

![Figure 169](figures/framework_e2x2_slip.png)

*Figure 169. The two-packet slip on the E2x2 at 192 kHz. Top, the samples of input 3, the device's digital loop of
output 3, around the 48 zero frames (shaded); bottom, the phase of each 1 kHz cycle of inputs 1 and 3 from 2 s before
to 2 s after, which steps by $-\pi/2$ rad, a delay of 48 frames (Eq. 252), and stays there. Script:
`scripts_archive/e2x2_rate/fig_slip.py`; data: `research_records/e2x2_link/slip_window_192k.npz`.*

Five openings in a row with the clean connection, each recorded by the same probe from about 1.9 s after the capture
started (Table 135), slipped twice: by 48 frames at 23.33 s and by 72 frames, three packets, at 3.59 s after the capture
started. Each slip was a run of exact zeros of whole packets on the digital loop followed by a lasting phase step of the
same number of frames on every input; no opening slipped more than once, and none later than 23.3 s within its record.

*Table 135. Five openings of the E2x2's streams at 192 kHz in a row with the clean connection, each with the probe of
Section 69.1.*

| Opening | Recorded, seconds after the capture started | Slip |
|---|---|---|
| 1 | 1.86 to 31.86 | 48 frames (two packets) at 23.33 s |
| 2 | 1.89 to 61.89 | None |
| 3 | 1.85 to 61.85 | 72 frames (three packets) at 3.59 s |
| 4 | 1.86 to 61.86 | None |
| 5 | 1.86 to 61.86 | None |

### 69.4 Where the slips came from, and what would tell

Of the runs on the two controllers so far, the two slips before this section came on the chipset's USB-A port (the FRA
run of Section 65.4 and the gain-stability run of Section 24.6), the 2.15 h record of Section 67 on the USB-C port had
none, and the slip of Section 69.3 came on the USB-C port; every slip seen came within about a minute of the streams
opening. The E2x2's playback takes its packet sizes from its capture (implicit feedback, Section 65.1), so the host's
USB audio driver and the device's own buffer both hold the playback's timing; whether the two packets of silence came
from the driver or from the device is not yet told apart. A recording
of the USB traffic during a slip (`usbmon` on the computer, which needs administrator rights) would show whether the host
sent the two packets as zeros. A digital loop channel, as on the E2x2, shows a slip exactly and at once; a program that
reserves one loop channel for a timing pilot could detect every slip and correct its alignment, which is a choice for the
user.
