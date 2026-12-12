"""Adds Section 39 to ../framework_plan.md: radio reception below about 100 kHz, an idea the user set aside for later
(Eqs. 120 to 123, Figures 105 and 106, Table 79), and the references [R1] to [R10] at the end of the list.
Each anchor must occur exactly once; the file's line endings (LF) are kept. Run once:  python edit_plan_radio.py
"""
from pathlib import Path

PLAN = Path(__file__).resolve().parent.parent / "framework_plan.md"

SECTION = r"""## 39. Radio reception below about 100 kHz, an idea for later

The user has set this idea aside for later: nothing in this section is planned for building now. It records what an
audio interface can receive as a radio, what others do with one, and what the program would need, so that the idea can
be taken up again without searching anew.

An audio interface that samples at 96 or 192 kHz digitises whatever reaches its input up to nearly half that rate.
With a wire or a loop on the input it is therefore a direct-sampling receiver for the very-low-frequency band (VLF,
3 to 30 kHz) and the lower part of the low-frequency band (LF, 30 to 300 kHz). Listeners use it so: to follow the
ionosphere's response to solar flares through the navy's VLF transmitters [R4, R5], to hear the alternator station SAQ
[R2, R6, R7], and to decode the time signals on 60 and 77.5 kHz [R1]. The computer's side of such a receiver is
mostly built in the program, as Figure 105 shows; what is missing is the antenna's front end, which is hardware, and
a few readers.

![Figure 105](figures/framework_radio_direct.png)

*Figure 105. Direct sampling, the route that fits the program: an antenna with its protection and preselector outside
the program, the interface's input and converter, whose decimation filter is fixed digital hardware in the chip, then
the input filter (software the user controls) and the spectrum, the spectrogram and the recorder; the lock-in reads the
unfiltered samples. The zoom spectrum and a log of band power over hours are not built. Drawing:
`scripts_archive/fig_radio_routes.py`.*

### 39.1 How high an interface reaches on its own

The highest frequency the interface passes unchanged is set by the decimation filter in its converter, fixed digital
hardware in the chip (Table 47). If that filter is flat up to a fraction $\alpha$ of the sample rate $f_s$, the highest
station received directly lies at

$$
f_\mathrm{max} = \alpha\, f_s , \tag{120}
$$

and a station at the frequency $f$ needs $f_s \ge f/\alpha$. For the Scarlett 2i2's CS5381 at 48 kHz, $\alpha = 0.47$
within 0.1 dB [S4, p. 7] (Section 26). With that value Eq. (120) gives
$f_\mathrm{max} = 0.47 \times 48\ \mathrm{kHz} = 22.6$ kHz at 48 kHz, $0.47 \times 96\ \mathrm{kHz} = 45.1$ kHz at
96 kHz and $0.47 \times 192\ \mathrm{kHz} = 90.2$ kHz at 192 kHz. The rates that the sources chose agree with it. SAQ
on 17.2 kHz needs $f_s \ge 17.2\ \mathrm{kHz}/0.47 = 36.6$ kHz, and DL4YHF received it at 44.1 kHz [R2]. NAA on
24.0 kHz needs $f_s \ge 24.0\ \mathrm{kHz}/0.47 = 51.1$ kHz, and Schneider bought a 96 kHz interface because a 44 kHz
card could not reach the station [R5]. DCF77 on 77.5 kHz needs $f_s \ge 77.5\ \mathrm{kHz}/0.47 = 164.9$ kHz, and
Spectrum Lab decodes it with the antenna on the sound card's input at 192 kS/s [R1].

The value of $\alpha$ is one chip's figure at 48 kHz, and the top rate need not keep it. The Scarlett 2i2 at 192 kHz
was measured 0.45 dB down at 50 kHz and more than 5 dB down near 78 kHz (Table 46), well below the 90.2 kHz of
Eq. (120), so at the top rate the measured response, not Eq. (120), sets the limit. A loss of a few decibels does not
by itself stop a station: it lowers the station and the antenna's noise alike, and it costs signal-to-noise ratio only
where the interface's own noise, added after the loss, is the larger.

Table 79 lists the stations that the sources receive, with the rate that Eq. (120) asks for. Which of them are strong
enough depends on where the receiver is and on the time of day.

*Table 79. Stations received with a sound card, and the sample rate each needs by Eq. (120) with $\alpha = 0.47$.*

| Station | Frequency | What it serves | $f/\alpha$; lowest common rate | Received by |
|---|---|---|---|---|
| SAQ, the alternator station in Sweden | 17.2 kHz [R7] | Morse from an Alexanderson alternator, on occasional transmissions such as the one in [R7] | 36.6 kHz; 44.1 kHz | A wire into the microphone input at 44.1 kHz, with Spectrum Lab [R2]; 5 m of wire into the line input, with SM6LKM's program [R6] |
| NPM, NAA, NLK and NML, transmitters of the US Navy | 21.4, 24.0, 24.8 and 25.2 kHz [R4] | Sudden ionospheric disturbances from solar flares, seen in the power received [R4, R5] | 45.5 to 53.6 kHz; 48 kHz for NPM, 96 kHz for the others | Two loops into a sound card, with the band 23.6 to 24.4 kHz for NAA [R4]; one loop at 96 kHz [R5] |
| MSF (United Kingdom) and WWVB (United States) | 60.0 kHz [R1; R10, §2] | Time code; WWVB also keys its carrier's phase [R10, §2.1] | 127.7 kHz; 192 kHz | MSF decoded with the antenna on the input at 192 kS/s; Spectrum Lab has no WWVB decoder [R1] |
| DCF77 (Germany) | 77.5 kHz [R1] | Time code | 164.9 kHz; 192 kHz | Decoded with the antenna on the input at 192 kS/s [R1]; the Scarlett 2i2 is more than 5 dB down there at 192 kHz (Table 46) |
| Beacons near 137 kHz; long-wave broadcasting, such as 198 kHz | 137 to 198 kHz [R3; R8] | Beacons [R8], the slow coherent mode EbNaut [R3, §2], and broadcast carriers as frequency references [R3, §4] | above 192 kHz | Downconversion ahead of the interface (Section 39.3) [R8] |

### 39.2 What a station looks like to the program

The readers that are built show a station in three ways. The spectrum and the spectrogram show it as a line or a band;
the input filter of Section 27, software the user controls, can remove the mains hum and the audio band below the
stations with a high-pass, so that the display's range is spent on them. The recorder keeps the samples at the full
rate for later analysis. The lock-in, with its own reference set to the station's frequency, follows a carrier's
amplitude and phase against time on its strip chart (Section 22), from the unfiltered samples.

Few of these stations offer the steady carrier that the lock-in needs. The time stations key their carriers every
second [R1], and WWVB also inverts its carrier's phase by $180^\circ$ to send a binary one [R10, §2.1, p. 2], so the
lock-in's amplitude drops and its phase jumps with the code. The monitors of sudden ionospheric disturbances therefore
read the power in a band around each station, 800 Hz wide for NAA in [R4], and follow it against time. The program has
no such reading over a day: the Meters page's trend plot keeps an hour in the browser, and nothing is logged to disk
over hours (Table 41). A zoom spectrum, which would resolve one station finely without a long transform of the whole
band, is not built either (Table 29).

### 39.3 Stations above the converter's band

A station above the converter's band has to be moved down before the interface sees it (Figure 106). A mixer
multiplies the antenna's signal by a local oscillator at $f_\mathrm{LO}$, and a station at $f_\mathrm{RF}$ appears at
the intermediate frequency

$$
f_\mathrm{IF} = f_\mathrm{RF} - f_\mathrm{LO} . \tag{121}
$$

Koehler's receiver takes its oscillator from a 10 MHz crystal divided by 64, $f_\mathrm{LO} = 156.25$ kHz, and puts a
beacon on 137.781 kHz at $f_\mathrm{IF} = 137.781\ \mathrm{kHz} - 156.250\ \mathrm{kHz} = -18.469$ kHz, within the band
of any interface [R8]. The sign matters. A single mixer gives a real signal at 18.469 kHz, and a station on the other
side of the oscillator, at $156.250\ \mathrm{kHz} + 18.469\ \mathrm{kHz} = 174.719$ kHz, lands on the same frequency.
A quadrature mixer, as in the SoftRock receivers, gives the in-phase and quadrature parts I and Q on two channels, and
the complex spectrum of the pair tells the two sides apart over $\pm f_s/2$ around the oscillator [R9]. The program
treats its channels separately and has no complex spectrum of a pair; that reader would be the program's part of this
route.

![Figure 106](figures/framework_radio_downconvert.png)

*Figure 106. Downconversion, for stations above the converter's band: a quadrature mixer and a local oscillator outside
the program put the station into the audio band as I and Q on two inputs (Eq. 121), and the converter's decimation
filter, fixed digital hardware in the chip, follows as before; the complex spectrum of the pair is not built. Drawing:
`scripts_archive/fig_radio_routes.py`.*

### 39.4 The antenna and the clock

The front ends in the sources are simple. DL4YHF put some metres of wire on the microphone input, with an LC
preselector across it and two diodes to protect it [R2]. GM3YEH used 5 m of wire on the line input and saw the input
overloaded with a longer one [R6]. The monitors of the ionosphere use loops: two, for both polarisations, in [R4], and
an AM loop retuned near 25 kHz in [R5]. A short wire acts as a small capacitance $C_\mathrm{a}$ in series with the
voltage that the field induces in it, so the interface's input resistance $R_\mathrm{in}$ makes with it a high-pass
whose corner lies at

$$
f_\mathrm{c} = \frac{1}{2\pi R_\mathrm{in} C_\mathrm{a}} . \tag{122}
$$

For a station at 24 kHz to lie above the corner, the line input's $R_\mathrm{in} = 60$ kΩ (Table 46) needs
$C_\mathrm{a} > 1/(2\pi \times 60\ \mathrm{k\Omega} \times 24\ \mathrm{kHz}) = 110.5$ pF, and the instrument input's
1 MΩ needs $C_\mathrm{a} > 1/(2\pi \times 1\ \mathrm{M\Omega} \times 24\ \mathrm{kHz}) = 6.6$ pF. The capacitance of
the input and of the cable divides the voltage further. A short wire therefore wants the instrument input or a
high-impedance buffer at the antenna, while a loop, whose impedance is low at these frequencies, suits the line or the
microphone input.

The frequencies the program reads are on the interface's clock, whose accuracy its maker does not state (Table 46).
That does not matter for band power, but it does for coherent work over long times. A frequency error $\Delta f$ turns
into a phase error $\Delta\phi = 360^\circ\, \Delta f\, T$ over a time $T$, so a budget for the phase sets

$$
\Delta f = \frac{\Delta\phi}{360^\circ\, T} . \tag{123}
$$

For the slow coherent mode EbNaut on 8822 Hz, read over $T = 24\,320$ s with at most $\Delta\phi = 15^\circ$, Eq. (123)
gives $\Delta f = 15^\circ/(360^\circ \times 24\,320\ \mathrm{s}) = 1.71\ \mu\mathrm{Hz}$, or
$1.71\ \mu\mathrm{Hz}/8822\ \mathrm{Hz} = 1.94 \times 10^{-10}$ of the frequency, the values its source states; Spectrum
Lab meets them by measuring the sound card's rate against a GPS receiver's pulse per second [R3, §2]. The program has
no such reference.

### 39.5 What taking the idea up would need

Taking the idea up would need these parts, the first three for the direct route of Figure 105:

1. **An antenna and its front end**, outside the program: a loop, or a wire with protection, a preselector and a
   buffer (Section 39.4).
2. **A log of the power in chosen bands over hours**, written to disk, for the ionosphere (Table 41).
3. **A zoom spectrum** around one station (Table 29).
4. **For stations above the converter's band only:** a quadrature mixer outside the program and a complex spectrum of
   a channel pair in it (Section 39.3).
5. **For long coherent work only:** a reference for the interface's clock, such as a GPS receiver's pulse per second
   (Eq. 123).

Which stations, which route and which of these parts, if any, are the user's to decide when the idea comes up again.

"""

REFS = r"""- [R1] DL4YHF, Spectrum Lab, "Time Signal Decoder" (page modified 2020-10-23): decoders for MSF on 60.0 kHz, HBG on
  75.0 kHz (off the air) and DCF77 on 77.5 kHz, none for WWVB on MSF's frequency; a receiver in CW mode, or the antenna
  directly on the sound card's input at 192 kS/s with the centre frequency at 60 000 or 77 500 Hz.
  https://qsl.net/dl4yhf/speclab/timesigs.htm
- [R2] DL4YHF, "Using a PC with soundcard as a VLF receiver" (24 May 2001), sections "Basic principle", "Required
  'hardware'" and "Operation of Spectrum Lab": 44 100 Hz; some metres of wire on the microphone input with an LC
  preselector and two protection diodes; SAQ on 17.2 kHz with the oscillator at 16 550 Hz.
  https://www.qsl.net/dl4yhf/vlf_rcvr.html
- [R3] DL4YHF, Spectrum Lab, "Audio File Recorder for EbNaut" (page modified 2015-12-14), §2: 8822 Hz over 24 320 s
  with at most 15° of phase error needs a relative stability of 194 × 10⁻¹² and 1.7 µHz, and a GPS receiver's pulse
  per second removes the sound card's drift of rate; §4: an LF time signal or a long-wave carrier such as BBC Radio 4
  on 198 kHz as a reference. https://qsl.net/d/dl4yhf/speclab/EbNaut_Rcvr.htm
- [R4] N. Towne, sidmon5.net, wiki page Home: two polarisations from loop antennas through a sound card (Features); the
  lowest sample rate the card supports that puts the Nyquist frequency above the highest frequency observed
  (Utilities, audio.py); NPM 21 400, NAA 24 000, NLK 24 800 and NML 25 200 Hz, and the band 23 600 to 24 400 Hz for NAA
  (Configuration files). https://sourceforge.net/p/sidmon5-net/wiki/Home/
- [R5] D. Schneider, "Detect Solar Flares and Gamma-Ray Bursts for Less Than \$100", IEEE Spectrum, online
  19 January 2022: a USB audio interface at 96 kHz, since a 44 kHz card cannot take NAA on 24 kHz; an AM loop antenna
  retuned near 25 kHz; Spectrum Lab. https://spectrum.ieee.org/detect-solar-flares-and-gamma-ray-bursts-for-less-than-100
- [R6] GM3YEH, "Receiving SAQ transmissions": SM6LKM's VLF program for the sound card, 5 m of wire on the line input; a
  longer antenna overloaded the input (Conclusions). https://sites.google.com/site/gm3yeh/receiving-saq-transmissions
- [R7] ARRL News, "SAQ Reports 'an Incredible Number' of Listeners for July 4 Transmissions", 19 August 2021: the
  Alexanderson alternator station SAQ in Sweden transmits on 17.2 kHz; 524 listener reports.
  https://www.arrl.org/news/saq-reports-an-incredible-number-of-listeners-for-july-4-transmissions
- [R8] L. Koehler (K0LR), "A LowFER Receiver Using a 'Software' IF": a downconverter ahead of the sound card; for
  137 kHz an oscillator near 150 kHz, with 10 MHz / 64 = 156.25 kHz putting the beacon on 137.781 kHz at
  −18.469 kHz. https://www.qsl.net/k0lr/SW-RX/sw-rx.htm
- [R9] Northern Utah WebSDR, "Narrowband 'SoftRock' receivers", section "SoftRock receivers": quadrature sampling
  detectors whose I and Q outputs go to a sound card, digitised up to half the sample rate on both sides of the
  oscillator; modified SoftRocks for the 2200 m and 630 m bands on a page of their own.
  https://sdrutah.org/info/rx_softrock.html
- [R10] J. Lowe, "Enhanced WWVB Broadcast Format", NIST, revision 1.01, 6 November 2013: §1, p. 1, the amplitude and
  pulse-width code kept and phase modulation added; §2, p. 2, legacy receivers with a crystal filter at 60 kHz and an
  envelope detector; §2.1, p. 2, antipodal binary phase-shift keying, a binary one as a 180° reversal of the
  carrier's phase. https://www.nist.gov/document/nist-enhanced-wwvb-broadcast-format-101-2013-11-06pdf
"""


def main():
    raw = PLAN.read_bytes()
    if b"\r\n" in raw:
        raise SystemExit("the plan has CRLF line endings; this script expects LF")
    text = raw.decode("utf-8")
    if "## 39. " in text or "- [R1] " in text:
        raise SystemExit("Section 39 or [R1] is already in the plan")
    anchor = "\n## References\n"
    if text.count(anchor) != 1:
        raise SystemExit(f"anchor '## References' found {text.count(anchor)} times")
    text = text.replace(anchor, "\n" + SECTION + "## References\n", 1)
    if not text.endswith("\n"):
        text += "\n"
    text += REFS
    PLAN.write_bytes(text.encode("utf-8"))
    print("Section 39 and [R1]-[R10] written;", len(text.splitlines()), "lines")


if __name__ == "__main__":
    main()
