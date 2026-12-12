## 44. A time channel: a GPS pulse recorded beside the signal (planned)

A recording now gives each sample's UTC through the computer's clock (Section 41.7), to about a millisecond. Some
measurements need more: lining up recordings made on different computers to within a sample, timing an event against a
GPS-timed instrument, or following the card's rate second by second. This section notes how far the computer's clock
can go, and the design that goes below a sample, for later; nothing of it is built.

The unit of the comparison is one sample period,

$$T_s = \frac{1}{f_s} = \frac{1}{48\,000\ \mathrm{s^{-1}}} = 20.8\ \mathrm{\mu s}, \tag{145}$$

at the rate $f_s$ of 48 kHz (5.2 µs at 192 kHz).

### 44.1 How precisely the computer's clock gives a sample's time

A sample's UTC goes through three links (Figure 117): from the sound at the converter to the packet's time on the
engine's packet clock, from that clock to the computer's clock, and from the computer's clock to UTC.

**The computer's clock against UTC** is as good as the way it is kept (Table 85). The Linux test machine runs Ubuntu's
default, `systemd-timesyncd`, a simple time client that does no filtering, against public servers: a few milliseconds,
2.9 ms of jitter at its last poll (Section 41.5).

*Table 85. How closely the computer's clock follows UTC, by how it is kept; typical values.*

| How the clock is kept | Typical accuracy | What limits it |
|---|---|---|
| `systemd-timesyncd` to public servers (the test machine) | a few ms (2.9 ms of jitter, Section 41.5) | no filtering; network paths of unequal delay, which no time client can see |
| chrony to public servers | a few ms; 2 to 3 ms most of the time, with excursions to about 8 ms, in chrony's test [TS1, Section 1] | the same paths |
| chrony to a stratum-1 server on the local network, software timestamps | stable to about 2 µs, with a constant error of about 5 µs, in chrony's example [TS1, Section 2] | software timestamps of unequal delay |
| the same with hardware timestamps in the network cards (`hwtimestamp`) | stable to a few tens of ns; about 250 ns against the server's reference if the PCIe latency's error stays below 100 ns [TS1, Section 3]; sub-microsecond "might be possible" [TS2, Section 2.7] | the PCIe bus between the CPU and the network card |
| PTP (IEEE 1588) with hardware timestamps throughout | tens to hundreds of ns | the hardware |
| a GPS PPS wired to the computer (kernel PPS and chrony) | about a microsecond | interrupt latency |

**The sample against the packet's time** is the harder link, and no time service improves it. The packets' times scatter
about a straight line by 7.3 µs rms for the input on the Windows test computer and by 606 µs (input) and 67 µs (output)
on the Linux test machine, where the engine takes them in software when its thread wakes (Section 41.7); a fit over many
packets averages that down. Two fixed offsets do not average: the instant a driver's time refers to (the transfer, or
the buffer's edge), which belongs to the driver, and the converter's own delay, the group delay of a delta-sigma
converter's digital filter and of its analog filters, which audio converters' datasheets give as tens of sample periods
and which is not known for the test machines' cards. Both are the same in every recording of a device at a rate, so a
loopback measurement against a reference calibrates them once.

So the computer's clock itself can be held to a few microseconds of a stratum-1 server on the local network, and well
below with hardware timestamps; with the time service of today it is a few milliseconds. A sample's UTC through that
clock is then limited by the other link: the packets' scatter, averaged, and the driver's time and the converter's
delay, which only a calibration against a reference removes. Even with a perfect clock it does not go reliably below a
sample without that calibration, and the calibration holds only for that device at that rate.

![Figure 117](figures/framework_time_clock.png)

*Figure 117. A sample's UTC through the computer's clock, as built (Section 41.7): the converter, the driver's packet
time, the recorder's anchors and the computer's clock kept by NTP. Limited: the converter's delay and the driver's time
stay unknown.*

### 44.2 The time channel

The reference goes into the audio itself (Figure 118): a GPS receiver's pulse per second (PPS), attenuated to an input's
level, on a spare input channel beside the signal. Both channels pass through the same converter on the same clock, so
the converter's delay, the driver's time, the operating system and the time service all drop out of the signal's time
against the pulse. What is left is the delay between the two channels, nothing for a converter that samples both at
once, and measurable by feeding one signal to both inputs; and the GPS receiver's own accuracy against UTC, tens of
nanoseconds in a timing receiver's specification.

Each pulse's edge is found finer than a sample by fitting the channel's known response to an edge (its step response,
differentiated by the input's AC coupling, which the template includes) to the recorded samples. For a known waveform in
white noise, the delay's standard deviation is about

$$\sigma_t \approx \frac{1}{2\pi\,\beta\,\mathrm{SNR}}, \tag{146}$$

with $\beta$ the edge's rms bandwidth, below the band's upper limit, and SNR the ratio of its amplitude to the noise's rms.
With $\beta = 10$ kHz and an SNR of $10^3$ (60 dB),

$$\sigma_t \approx \frac{1}{2\pi \times 10^4\ \mathrm{s^{-1}} \times 10^3} = 16\ \mathrm{ns},$$

$1/1300$ of a sample at 48 kHz. Mismatch between the template and the real edge will set the real limit, likely 0.1 to
1 µs, still 20 to 200 times finer than a sample. The edges also give the card's rate each second, from the fractional
sample indices $n_k$ and $n_{k+1}$ of two consecutive edges one second apart:

$$f_\mathrm{card} = \frac{n_{k+1} - n_k}{1\ \mathrm{s}}, \qquad \frac{\sigma_f}{f_\mathrm{card}} \approx \frac{\sqrt{2}\,\sigma_t}{1\ \mathrm{s}} = \sqrt{2} \times 16\ \mathrm{ns} / 1\ \mathrm{s} = 0.023\ \mathrm{ppm}, \tag{147}$$

against the 19 ppm offset and its drift that Section 41.5 found. A pulse marks where a second begins, not which one: the
computer's clock, within milliseconds, names it, or a time code does (the GPS receiver's NMEA sentences on a serial
port, or IRIG-B recorded as audio).

The sidecar would carry a list of the edges: each edge's fractional index in the recording and the UTC second it begins,
with the channel and the fit's residual. Any sample's UTC then follows by interpolating between the edges around it, and
the card's drift between them is in the data.

![Figure 118](figures/framework_time_pps.png)

*Figure 118. The time channel, planned: a GPS receiver's PPS, attenuated, on a spare input beside the signal, through the
same converter on the same clock; each pulse's edge fitted in the recording, the second named by the computer's clock,
the edges with their UTC seconds in the sidecar. The converter's delay cancels between the two channels.*

A third design locks the card's sample clock itself to a GPS-disciplined reference through a word-clock input
(Figure 119). The rate is then exact, but the start of the recording still needs a pulse or a time code, and only interfaces
with a word-clock input can take it; it complements the time channel rather than replacing it.

![Figure 119](figures/framework_time_wordclock.png)

*Figure 119. The sample clock locked to a GPS-disciplined word clock. Limited: it needs an interface with a word-clock
input, and a pulse or a time code for the epoch.*

### 44.3 Choices to make when it is built

*Table 86. The time channel's open choices.*

| Choice | Cases | What follows from them |
|---|---|---|
| The channel | One input of a stereo pair; a channel of a multichannel interface | A stereo card keeps one channel for the signal |
| The pulse's level | A resistive attenuator from the receiver's 3.3 V or 5 V logic to a line input at about −20 dBFS | A margin below clipping; a microphone input, with its bias, does not suit |
| Finding the edge | A template of the channel's response, fitted; or a threshold crossing, interpolated | The template reaches the bound of Eq. (146); the crossing is simpler and coarser |
| Where it is found | The recorder, as the recording runs; an export step afterwards | Live, the sidecar carries the edges at once; afterwards, the fit can be changed and run again |
| Naming the second | The computer's clock; the receiver's NMEA sentences; IRIG-B as audio | The computer's clock needs only to be within half a second; NMEA and IRIG-B need no network |

