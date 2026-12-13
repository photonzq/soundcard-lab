## 65. A Topping E2x2 as the test setup for exclusive rates up to 192 kHz

The exclusive-mode rate choice (`interfaces.md`, Section 17.6), the linked reopening of both directions on one card
and the measurement band above DC's main lobe (`interfaces.md`, Section 18) needed an interface that runs at 192 kHz
with a loopback. A Topping E2x2 served as that test setup. This section records how it was cabled, what the program
measured through it at 48 and 192 kHz, and what limits those readings, so that later checks have a reference. It is
a test setup, not a recommendation of the device; Section 66 describes its control channel.

### 65.1 The setup is one cabled analog loop and four digital ones

Line output 1 (balanced) is split to input 1 (balanced) and input 2 (line input); output 2 is not cabled. USB
channels 3 to 6 return in both directions without a cable: output channel $k$ comes back on input channel $k$ at
0.0 dB (Table 127). These are the device's own loopback channels, whose sources its mixer chooses (Section 66.2).

The computer ran Linux with PipeWire. The engine opened the E2x2 in exclusive ALSA mode (`hw:CARD=E2x2`) with six
channels each way in 32-bit containers (the capture carries 24 bits). The Rate lists offered 44.1, 48, 88.2, 96,
176.4 and 192 kHz. The descriptors show a high-speed device whose two streaming endpoints are isochronous and
asynchronous and send one packet in every 125 µs microframe (`bInterval` 1 [U4]). The capture endpoint is the
playback's implicit feedback, so the device holds both directions to one rate, and a new rate reopens both (codes 60
and 64). The browser check `frontend/checks/loopback_page_check.py` (Section 65.5) started the engine on the
computer's own sound card, chose the E2x2 and the rate in the main page's lists, measured as a user would, and chose
the computer's own card again at the end.

### 65.2 At 48 and 192 kHz the analog loop is flat and the digital loops are exact

Each tone played at $-10$ dBFS on every output. The measurements used the band from 20 Hz to 20 kHz, an 8192-point
FFT and no averaging. The stepped FRA ran from output 1 to input 1 at $-10$ dBFS with 31 points, unnormalised, from
20 Hz to the top frequency in the table. The 7-term Blackman-Harris readings come from the same tone after the window
was changed in the FFT dialog; the flat-top readings used SciPy's flat top, the default when these runs were made
(HFT144D since Section 63).

*Table 127. The E2x2 test setup through the program's pages at 48 and 192 kHz. Two values are inputs 1 and 2; a
range covers repeated runs.*

| Quantity | 48 kHz | 192 kHz |
|---|---|---|
| Loop gain at 1 kHz, inputs 1 and 2 | $-19.8$, $-20.0$ dB | $-19.82$, $-19.97$ dB |
| Gain of the digital loops (inputs 3 to 6) | 0.0 dB | 0.0 dB |
| FRA: gain spread from 100 Hz to 20 kHz | 0.135 dB | 0.060 dB |
| FRA: gain at the top | $-19.94$ dB at 20 kHz | $-20.41$ dB at 46.0 kHz, $-21.73$ dB at 80 kHz |
| FRA: smallest signal-to-noise ratio, 100 Hz to 20 kHz | 111.6 dB | 110.2 dB |
| Analog THD+N, flat top | $-73.2$, $-75.1$ dB | $-76.4$, $-76.4$ dB |
| Analog THD+N, 7-term Blackman-Harris | $-74.2$, $-76.5$ dB | $-75.4$ to $-77.8$, $-75.9$ to $-76.8$ dB |
| Analog noise in band, 7-term Blackman-Harris | $-104.0$, $-106.5$ dBFS | $-106.9$ to $-108.9$, $-107.2$ dBFS |
| Digital THD+N (inputs 3 to 6), flat top | $-80.9$ dB | $-82.0$ dB |
| Digital THD+N, 7-term Blackman-Harris | $-144.6$ dB | $-152.6$ to $-153.8$ dB |
| Digital noise in band, 7-term Blackman-Harris | $-153.9$ dBFS | $-159.1$ to $-159.2$ dBFS |
| Gaps, discontinuities, clipped samples over each run | 0 | 0 |

The tones at 15 kHz (48 kHz) and at 40 and 80 kHz (192 kHz) were found as the largest line within two bins on both
analog inputs, measured in a band up to $0.45 f_s$. The logs of the 192 kHz run with the alignment slip of
Section 65.4, of the 48 kHz run and of a 192 kHz run with the FRA page's received results recorded are in
`research_records/e2x2_loopback/`.

### 65.3 The window's sidelobes, not the path, set the digital loops' flat-top readings

Two things limited the first readings, and neither is the signal path.

**The band started inside DC's lobe.** The spectrum removes each segment's mean, and the window spreads what is left
of DC over its main lobe, bins 0 to $h$. The band began at bin $\max(1, \lceil f_\mathrm{lo}/\Delta f \rceil)$; at
192 kHz with 8192 points ($\Delta f$ = 23.4 Hz) a band from 20 Hz therefore took DC's lobe in as noise, and the
digital loops read a THD+N of $-42.5$ dB (at 48 kHz, where only the lobe's edge fell inside, $-80.5$ dB). The band now
starts at $\max(h+1, \lceil f_\mathrm{lo}/\Delta f \rceil)$ in the gateway and in the check library alike
(`interfaces.md`, Section 18). The stored test signal of `sweep_check` shows the size of the change: with $10^{-5}$
rms of white noise added to a tone, its noise reading went from $-61.1$ dBFS, which was DC's lobe, to $-97.8$ dBFS,
which is that noise in the band from 93.75 Hz (bin 8 of 4096 points at 48 kHz) to 19 992 Hz: its power
$10^{-10}$ spread evenly over 24 kHz gives, referred to a full-scale sine of power $1/2$,
$10\log_{10}[2 \times 10^{-10} \times (19\,992 - 93.75)/24\,000] = -97.8$ dBFS.

**The window's own floor.** An ideal tone at $-10$ dBFS, measured as the main page measures it, reads the THD+N of
Table 128 (`scripts_archive/e2x2_rate/window_floor.py`; eight phases of the tone, smallest to largest). SciPy's flat
top leaves about $-81$ dB whatever the samples' precision, which is what the digital loops read with it in Table 127.
With the 7-term Blackman-Harris window the digital loops read $-144.6$ dB at 48 kHz and $-152.6$ to $-153.8$ dB at
192 kHz, between a tone rounded to 24 bits and one held in single precision: the path through the device, the engine,
the gateway and the page adds nothing visible at the precision the program carries. The loopback check now requires
at least 120 dB below the tone on such a loop.

*Table 128. THD+N of an ideal 1 kHz tone at $-10$ dBFS in the main page's measurement (one 8192-point segment, the
mean removed, band 20 Hz to 20 kHz), by window and by the samples' precision.*

| Window | Samples | THD+N at 48 kHz | THD+N at 192 kHz |
|---|---|---|---|
| SciPy's flat top | 24-bit, 32-bit or float32 | $-81.0$ to $-80.9$ dB | $-81.9$ to $-80.8$ dB |
| 7-term Blackman-Harris | rounded to 24 bits | $-139.3$ to $-139.2$ dB | $-142.1$ to $-141.9$ dB |
| 7-term Blackman-Harris | rounded to 32 bits | $-153.8$ dB | below what the measurement resolves |
| 7-term Blackman-Harris | 32 bits held in float32 | $-158.6$ to $-151.6$ dB | $-158.6$ dB |

### 65.4 The output-to-input alignment can slip by two USB packets

In one of four stepped FRA runs at 192 kHz every point's phase carried an extra delay of the same 48 frames, while
the gain was unchanged. A delay of $N$ frames at the sampling rate $f_s$ turns the phase at frequency $f$ by

$$
\Delta\varphi(f) = -360^\circ \, \frac{f N}{f_s} . \tag{252}
$$

With $N = 48$ and $f_s = 192$ kHz, Eq. (252) gives $-86.3^\circ$ at 959.4 Hz, where the run read $94.55^\circ$ against
$-179.11^\circ$ in the other runs, a difference of $273.66^\circ \equiv -86.34^\circ$. At 80 kHz it gives
$-7200^\circ$, twenty whole turns, and the 80 kHz point read $127.14^\circ$ in every run. The gain-stability run of
Section 24.6 stepped by about $-90^\circ$ at 1 kHz, which Eq. (252) also turns into $N = 48$ at 192 kHz.

Each streaming endpoint sends one packet per 125 µs microframe, so a packet holds

$$
N_\mathrm{packet} = f_s \cdot 125\ \mu\mathrm{s} \tag{253}
$$

frames: $192\,000 \times 125 \times 10^{-6} = 24$ frames at 192 kHz, and 6 at 48 kHz. The 48-frame slip is two
packets, 250 µs. In both runs the engine's counters (gaps, discontinuities, position corrections, timestamp errors)
stayed at 0, so the slip happened where the engine does not see it: in the USB stack or in the device, with the
playback moving two packets against the capture that clocks it. In the FRA run either the slip came after the pilot fixed
the alignment and before the first step, or the pilot's alignment was itself two packets off; in the lock-in run
the step came 26.8 s into the run. The cause is open. Three
observations would narrow it: repeated offset measurements (Section 24.5) on a digital loop over an hour, where a
step shows without the analog path; the same at 48 kHz, where two packets are 12 frames; and the kernel's log of the
USB audio driver at the time of a step. Section 67 analyses a lock-in record of 2.15 h at 192 kHz in which
the alignment held. Section 69 catches a slip in the act: whole packets of silence
inserted into the playback below the program.

### 65.5 Running the check

`frontend/checks/loopback_page_check.py` refuses to start while another engine runs, plays sound on the interface's
outputs only, and takes the interface's name, the rate and the expected loop gain:

```
python frontend/checks/loopback_page_check.py --device E2x2 --rate 192000 --out DIR
python frontend/checks/loopback_page_check.py --device E2x2 --rate 48000 --high-freq 15000 --high 20000 --out DIR
```

`SCM_ENGINE_BIN` and `SCM_GATEWAY_BIN` name other builds; `--shared` starts the engine on PipeWire's default devices
instead of the computer's own card.
