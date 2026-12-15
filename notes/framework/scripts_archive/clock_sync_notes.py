r"""Plan Section 44 gains how audio hardware shares one sample clock (44.3) and what that means for the section's designs
(44.4), at the user's request; the choices become 44.5 with four more rows, the word-clock design's paragraph and
Figure 119's caption name the master clock and the card's PLL, and the references gain [CK1] to [CK3] and [U4]'s
sections on synchronisation and feedback. Run once, from the repository root, on a plan unchanged since the last
commit: it runs clock_sync_renumber.py --apply first (old Eqs. 148 and up +6, Tables 86 and up +1, Figures 120 and up
+1, and the references to them elsewhere), then inserts the new text with Eqs. 148 to 153, Table 86 and Figure 120.
Each anchor must occur once.
Run from the repository root:  python notes/framework/scripts_archive/clock_sync_notes.py
"""
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()
PLAN = ROOT / "notes/framework/framework_plan.md"
README = ROOT / "notes/framework/scripts_archive/README.md"
HERE = Path(__file__).resolve().parent

INTRO_OLD = ("can go, and the design that goes below a sample, for later; nothing of it is built.")
INTRO_NEW = ("can go, the design that goes below a sample, and how audio hardware shares a sample clock with what that means for\n"
             "the designs (Sections 44.3 and 44.4), for later; nothing of it is built.")

WC_OLD = ("A third design locks the card's sample clock itself to a GPS-disciplined reference through a word-clock input\n"
          "(Figure 119). The rate is then exact, but the start of the recording still needs a pulse or a time code, and only interfaces\n"
          "with a word-clock input can take it; it complements the time channel rather than replacing it.")
WC_NEW = ("A third design locks the card's sample clock itself to a GPS-disciplined reference through a word-clock input\n"
          "(Figure 119): a master clock makes the sample rate from the reference's frequency, and the card's own phase-locked loop\n"
          "locks its oscillator to that word clock. The rate is then exact, but the start of the recording still needs a pulse or a\n"
          "time code, and only interfaces with a word-clock input can take it; it complements the time channel rather than\n"
          "replacing it. Section 44.4 weighs it against the hardware of Section 44.3.")

CAP_OLD = ("*Figure 119. The sample clock locked to a GPS-disciplined word clock. Limited: it needs an interface with a word-clock\n"
           "input, and a pulse or a time code for the epoch.*")
CAP_NEW = ("*Figure 119. The sample clock locked to a GPS-disciplined word clock: the reference's frequency, a master clock that\n"
           "makes the sample rate from it, and the card's PLL that locks its own oscillator to it. Limited: it needs an interface\n"
           "with a word-clock input, and a pulse or a time code for the epoch.*")

CHOICES_HEAD_OLD = "### 44.3 Choices to make when it is built\n"

NEW_SECTIONS = r"""### 44.3 How audio hardware shares one sample clock

Both designs above rest on how a card makes its sample clock and how one device's clock reaches another: the time
channel measures the card's clock against GPS, the word clock replaces it with a reference. This subsection sets out
the hardware behind both; Section 44.4 weighs the designs with it.

**Each device samples on its own oscillator.** A card makes its sample rate $f_s$ from a crystal oscillator, in most
devices through a binary divider from a master clock $F_m = f_s \times 2^P$ with $P$ a whole number [U4, Section
5.12.4.2, p. 74]. Two devices that run on their own oscillators differ in rate by a fraction $\delta$, and one gains on
the other by

$$\Delta f = \delta\, f_s \tag{148}$$

samples a second. The Linux test machine's card ran $\delta = -19.1$ ppm against UTC (Section 41.5): against a device
with an exact clock at 48 kHz it falls behind by $19.1 \times 10^{-6} \times 48\,000\ \mathrm{s^{-1}} = 0.92$ samples a
second, $0.92 \times 86\,400 = 79\,000$ samples or 1.65 s a day. A stream that passes from one such device to another
fills or empties the buffer between them at that rate until it overflows or runs dry, unless the two devices share one
clock or the stream is resampled. The inputs and outputs of one card run from one oscillator, so the delay between them
holds still (Section 53.5).

**Four kinds of link carry a clock to another device** (Table 86).

*Word clock* is a square wave at the sample rate, ideally of 5 V, on coaxial cable with BNC connectors; to avoid loss
and reflections both the cable and the resistor that terminates the end of the chain should be of 75 Ω [CK1, Section
22.3, p. 48]. The interface taken as the example locks its input from 27 to 200 kHz at 1.0 to 5.6 Vpp, with a 75 Ω
termination that can be switched in, and its output drives 4.0 Vpp into 75 Ω [CK1, Section 22.1, p. 46, and Sections
39.4 and 39.5, p. 112].

*A digital audio signal* carries its clock in its own transitions. AES3 and S/PDIF are biphase coded, and a receiver
recovers the source's clock from the signal with a phase-locked loop: the receiver chip taken as the example derives its
system clock this way, with 50 ps of jitter on the recovered clock [CK2, Section 1, p. 1, and Sections 8.1 and 8.2,
p. 11]. The audio comes in frames of one sample period each, grouped in blocks of 192 frames that carry the channel
status [CK3, Section 17.2, p. 51]. ADAT carries 8 channels of 24 bits at up to 48 kHz over an optical connector, 4 at
96 kHz and 2 at 192 kHz, and its receiver too locks a PLL to the signal's bit clock [CK1, Section 39.4, p. 111].

*A network* carries time rather than a clock: devices agree on the time with the Precision Time Protocol, IEEE 1588,
whose accuracy Table 85 gives, and each makes its sample clock from that time. That is the route of network audio
interfaces, a class this project's cards do not belong to.

*USB* joins the card to the computer, and which side's clock rules is set by the endpoint's synchronisation type [U4,
Section 5.12.4.1, Table 5-12, p. 72]: a synchronous endpoint locks its sample clock to the bus's start-of-frame tick of
1 ms, an adaptive one to the rate of the data it receives, and an asynchronous one runs free on its own clock [U4,
Sections 5.12.4.1.1 to 5.12.4.1.3, pp. 72 and 73]. An asynchronous sink reports its rate to the host as $F_f$, the
samples per frame of 1 ms (full speed) or microframe of 125 µs (high speed), resolved to better than 1 Hz from a count
over $2^K$ (micro)frames, $K = 10$ or 13, which is 1.024 s at either speed; the value goes as a 10.10 number in a 10.14
field of three bytes at full speed and as a 12.13 number in a 16.16 field of four bytes at high speed [U4, Section
5.12.4.2, pp. 73 and 74]. The host varies the samples it sends in each (micro)frame so that their average matches
$F_f$. One hertz is 21 ppm of 48 kHz, so one report does not resolve an offset like the test card's 19 ppm; the
average of many does. Section 75 follows the E2x2's two endpoints this way.

*Table 86. How a sample clock reaches another device.*

| Link | What carries the clock | How the receiver follows | The examples' figures |
|---|---|---|---|
| Word clock | A square wave at the sample rate on 75 Ω coaxial cable, terminated at the end of the chain | A PLL locks the device's own oscillator to it | 27 to 200 kHz and 1.0 to 5.6 Vpp in, 4.0 Vpp into 75 Ω out [CK1] |
| AES3, S/PDIF | The transitions of the biphase-coded audio signal | A PLL recovers the clock from the signal | 50 ps of jitter on the recovered clock [CK2]; blocks of 192 frames [CK3] |
| ADAT | The optical audio signal's bit clock | A PLL on the bit clock | 8 channels at up to 48 kHz [CK1] |
| Network (PTP) | Time stamps, not a clock | Each device steers a local oscillator to the network's time | Table 85 |
| USB, synchronous | The bus's start-of-frame tick of 1 ms | The device's PLL locks to it | [U4, Table 5-12] |
| USB, adaptive | The rate of the data received | The device's PLL follows the data | [U4, Table 5-12] |
| USB, asynchronous | None: the device's own oscillator rules | The host follows the device's feedback $F_f$ | resolved to 1 Hz over 1.024 s [U4, Section 5.12.4.2] |

**A receiver follows the reference with a phase-locked loop, whose bandwidth decides what passes.** A PLL compares the
reference's phase $\theta_i$ with the phase $\theta_o$ of its own oscillator divided down, in a phase detector of gain
$K_d$; a loop filter $F(s) = (1 + s\tau_2)/(s\tau_1)$ steers the oscillator, whose phase integrates its control voltage
with the gain $K_o$. The open-loop gain is $G(s) = K_d K_o F(s)/s = K_d K_o (1 + s\tau_2)/(s^2\tau_1)$, and the output
follows the input through $H = G/(1 + G)$:

$$H(s) = \frac{\theta_o(s)}{\theta_i(s)} = \frac{2\zeta\omega_n s + \omega_n^2}{s^2 + 2\zeta\omega_n s + \omega_n^2} \tag{149}$$

with the loop's natural frequency $\omega_n = \sqrt{K_d K_o/\tau_1}$ and its damping $\zeta = \tau_2\omega_n/2$; the
oscillator's own phase noise reaches the output through $1 - H(s) = s^2/(s^2 + 2\zeta\omega_n s + \omega_n^2)$. Below
$\omega_n$, $H \to 1$: the output follows the reference's phase, its wander and jitter included. Above it,
$|H| \to 2\zeta\omega_n/\omega$, falling by 20 dB a decade: the reference's jitter is attenuated, and what remains is the
device's own oscillator's phase noise, high-passed by $1 - H$. A narrow loop with a quiet oscillator therefore cleans the
reference; the example interface specifies more than 50 dB of suppression of an external clock's jitter above 1 Hz [CK1,
Section 39.3, p. 111]. A wide loop locks fast and follows a reference that moves, and passes its jitter. The other way to
join two clocks keeps both: an asynchronous sample-rate converter computes the samples of one clock at the instants of
the other, as in the USB specification's example of an adaptive source, a CD player whose converter makes any rate in
its range [U4, Section 5.12.4.1.3, p. 73].

**Only the jitter at the converter's sampling instant reaches the samples.** A link's jitter does no harm while its
bits are read right and the samples are clocked into the converter by the converter's own clock; what degrades a
recording is jitter of the clock that times the converter. A full-scale sine $x(t) = A\sin(\omega t)$ with
$\omega = 2\pi f$, sampled at $t + \delta t$ instead of $t$, reads

$$x(t + \delta t) \approx A\sin(\omega t) + A\omega\cos(\omega t)\,\delta t,$$

an error of power $\tfrac{1}{2}A^2\omega^2\sigma_t^2$ for random jitter of rms $\sigma_t$, uncorrelated with the signal,
against the signal's $\tfrac{1}{2}A^2$. Their ratio bounds the signal-to-noise ratio:

$$\mathrm{SNR} = -20\log_{10}(2\pi f \sigma_t)\ \mathrm{dB}. \tag{150}$$

At $f = 20$ kHz and $\sigma_t = 1$ ns this is $-20\log_{10}(2\pi \times 2 \times 10^{4}\ \mathrm{s^{-1}} \times 10^{-9}\
\mathrm{s}) = -20\log_{10}(1.26 \times 10^{-4}) = 78$ dB; 100 ps gives 98 dB and 10 ps 118 dB (Figure 120). The
112 dB of the example interface's analog-to-digital converters [CK1, Section 39.1, p. 110] needs, at 20 kHz,
$\sigma_t \le 10^{-112/20}/(2\pi \times 2 \times 10^{4}\ \mathrm{s^{-1}}) = 2.5 \times 10^{-6}/(1.26 \times 10^{5}\
\mathrm{s^{-1}}) = 20$ ps, and the ideal 24-bit converter's $6.02 \times 24 + 1.76 = 146$ dB less than 1 ps.

![Figure 120](figures/framework_clock_jitter.png)

*Figure 120. The signal-to-noise ratio that a sampling clock's random jitter allows for a full-scale sine, Eq. (150),
against the sine's frequency, for rms jitter of 1 ns, 100 ps, 10 ps and 1 ps, with the ideal 16-bit and 24-bit
quantisation limits.*

A clock whose timing swings sinusoidally by a peak of $\Delta t$ at a frequency $f_j$ phase-modulates the sine with a
peak deviation $\beta = 2\pi f \Delta t$. For $\beta \ll 1$ the first sidebands, at $f \pm f_j$, have the amplitude
$J_1(\beta) \approx \beta/2$ of the Bessel function against the carrier's $J_0(\beta) \approx 1$, a level of

$$L_\mathrm{sb} = 20\log_{10}(\beta/2) = 20\log_{10}(\pi f \Delta t)\ \mathrm{dBc}. \tag{151}$$

At 10 kHz and 100 ps this is $20\log_{10}(\pi \times 10^{4}\ \mathrm{s^{-1}} \times 10^{-10}\ \mathrm{s}) =
20\log_{10}(3.1 \times 10^{-6}) = -110$ dBc, a spur that the spectrum and the harmonic meters would read.

A clock given by its single-sideband phase noise $\mathcal{L}(f_m)$, a ratio per hertz at the offset $f_m$ from its
frequency $f_0$, has for small deviations the phase's spectral density $S_\varphi(f_m) = 2\mathcal{L}(f_m)$. The phase's
variance $\sigma_\varphi^2$ is the integral of $S_\varphi$, and a phase of $2\pi$ is one period $1/f_0$, so the time
jitter is

$$\sigma_t = \frac{\sigma_\varphi}{2\pi f_0} = \frac{1}{2\pi f_0}\sqrt{2\int_{f_1}^{f_2} \mathcal{L}(f_m)\,df_m}, \tag{152}$$

integrated over the offsets $f_1$ to $f_2$ that put sidebands where they matter, the band of Eq. (151)'s $f_j$.

### 44.4 What the hardware means for this section's designs

The question for each design is what it needs and what it gives on the cards this project uses.

**The time channel needs only a spare input**, so it works on any card, the test cards included: the pulse passes
through the same converter on the same clock as the signal, and that clock's jitter (Eq. 150) affects both alike. Three
practical points follow from Section 44.3 and enter the choices (Table 87).

- *The pulse's edge.* A logic edge carries energy far above the audio band, and a delta-sigma converter samples its input
  at many times $f_s$ and narrows the band only afterwards, in a digital filter. An RC low-pass ahead of the attenuator,
  with its corner inside the band, gives the converter an edge of known, repeatable shape for the template of Section
  44.2, and a slower edge couples less into the signal's channel.
- *The pulse's width.* Only the rising edge is fitted, but a pulse of width $\tau$ well below $1/(2B)$ in a band $B$
  reaches the samples as a blip of about $2B\tau$ of its height rather than a step, and the SNR of Eq. (146) falls with
  it; at $B = 20$ kHz a pulse of 1 µs keeps $2 \times 2 \times 10^{4}\ \mathrm{s^{-1}} \times 10^{-6}\ \mathrm{s} = 0.04$
  of its height. A pulse of milliseconds arrives as a full step.
- *Isolation.* The receiver's ground meets the input's; a transformer or an isolated buffer keeps a ground loop's hum out
  of the signal's channel.

**The word-clock design needs three things that a card without a clock input lacks** (Figure 119).

- A card with a word-clock input, or one that takes its clock from an S/PDIF, AES3 or ADAT input, as the example
  interface does [CK1, Section 39.3, p. 111]. A card without such an input can be timed by the time channel but not
  locked.
- A master clock that makes the sample rate from the GPS reference. A GPS-disciplined oscillator gives a reference
  frequency, 10 MHz for example, and a pulse each second, not the sample rate. For 48 kHz the ratio is

  $$\frac{f_s}{f_\mathrm{ref}} = \frac{48\,000\ \mathrm{Hz}}{10\,000\,000\ \mathrm{Hz}} = \frac{3}{625}, \tag{153}$$

  so an integer synthesiser can multiply by 3, to 30 MHz, and divide by 625; the 44.1 kHz family needs
  $441/100\,000$, which takes a fractional-N or a direct digital synthesiser.
- The card's own PLL between the master clock and the converter. With the example's 50 dB of suppression above 1 Hz the
  converter keeps its own oscillator's short-term stability and takes from the reference only its rate over seconds and
  longer, which is what a time base needs: the reference's long-term accuracy is what the design buys, and its jitter
  matters little.

The design still leaves the start of a recording to a pulse or a time code (Section 44.2), so it adds to the time
channel rather than replacing it.

**Recordings from different computers** line up in two ways. With cards locked to one GPS reference, both run at one
rate and only the epoch differs, which each recording's time channel gives. With cards that cannot be locked, the time
channel of each recording gives its card's rate and epoch (Eq. 147), and one recording is resampled onto the other's time
base afterwards, the asynchronous rate conversion of Section 44.3 done offline, to within the edges' precision of 0.1 to
1 µs (Section 44.2). Network audio, every device on a PTP grandmaster (Table 85), would give both at once, but needs
interfaces of that class.

"""

CHOICES_ROWS_ANCHOR = ("| Naming the second | The computer's clock; the receiver's NMEA sentences; IRIG-B as audio | The computer's clock needs "
                       "only to be within half a second; NMEA and IRIG-B need no network |\n")
CHOICES_ROWS_NEW = (CHOICES_ROWS_ANCHOR +
    "| The pulse's edge | An RC low-pass ahead of the attenuator, its corner inside the band; the receiver's edge as it is | "
    "The RC gives an edge of known shape for the template and couples less into the signal's channel; the raw edge needs no "
    "parts (Section 44.4) |\n"
    "| The pulse's width | Milliseconds; a short pulse lengthened by a monostable; a short pulse as it is | A pulse well below "
    "$1/(2B)$ arrives as a blip of about $2B\\tau$ of its height, with the SNR of Eq. (146) lowered (Section 44.4) |\n"
    "| Isolation | The receiver's ground on the input's; a transformer or an isolated buffer | Direct is simplest; a ground "
    "loop's hum would enter the signal's channel, which isolation prevents |\n"
    "| Locking the rate as well | None, the card timed only; a word clock or a digital input from a master clock on the GPS "
    "reference | Locking needs a card with such an input and a master clock (Section 44.4); timing alone works on any card |\n")

U4_OLD = ("  125 µs). https://www.usb.org/document-library/usb-20-specification\n")
U4_NEW = ("  125 µs); Section 5.12.4.1, Table 5-12, p. 72 (the synchronisation types: asynchronous, free running, a sink giving\n"
          "  explicit feedback; synchronous, the sample clock locked to the start of frame; adaptive, locked to the sink or to the\n"
          "  data flow); Sections 5.12.4.1.1 to 5.12.4.1.3, pp. 72 and 73 (synchronous endpoints slave their sample clock to the\n"
          "  1 ms start-of-frame tick by a programmable PLL; an adaptive source's example, a CD player with a fully adaptive\n"
          "  sample-rate converter); Section 5.12.4.2, pp. 73 and 74 (feedback $F_f$ in samples per (micro)frame, resolved to\n"
          "  1 Hz or better over $2^K$ (micro)frames, $K = 10$ at full speed and 13 at high speed; $F_m = F_s \\times 2^P$; a 10.10\n"
          "  number in a 10.14 field of three bytes at full speed, a 12.13 number in a 16.16 field of four bytes at high speed).\n"
          "  https://www.usb.org/document-library/usb-20-specification\n")

TS2_ANCHOR = ("  polling, sub-microsecond accuracy and stability of a few tens of nanoseconds might be possible).\n"
              "  https://chrony-project.org/faq.html\n")
CK_REFS = (TS2_ANCHOR +
    "- [CK1] RME, User's Guide Fireface UCX II (PDF of 26 February 2026): Section 22.1, p. 46 (the word-clock input high\n"
    "  impedance or terminated internally with 75 Ω; 4 Vpp into 75 Ω out); Section 22.3, p. 48 (ideally a 5 V square wave\n"
    "  at the sample rate; the cable and the terminating resistor at the end of the chain of 75 Ω, against loss and\n"
    "  reflections); Section 39.1, p. 110 (the analog-to-digital converters' SNR, 112 dB rms unweighted); Section 39.3,\n"
    "  p. 111 (clock sources internal, ADAT, AES, S/PDIF and word clock; jitter suppression of external clocks over 50 dB\n"
    "  above 1 Hz); Sections 39.4 and 39.5, pp. 111 and 112 (ADAT: 8 channels of 24 bits up to 48 kHz, 4 at 96 kHz, 2 at\n"
    "  192 kHz; word clock in: BNC, a switchable 75 Ω termination, 1.0 to 5.6 Vpp, locking from 27 to 200 kHz; word clock\n"
    "  out: 4.0 Vpp into 75 Ω). https://www.rme-audio.de/downloads/fface_ucx2_e.pdf\n"
    "- [CK2] Texas Instruments, DIR9001 96-kHz, 24-Bit Digital Audio Interface Receiver, SLES198A (December 2006, revised\n"
    "  May 2015): Section 1, p. 1 (clock recovery and data decoding from a biphase input; a low-jitter recovered system\n"
    "  clock, 50 ps); Section 8.1, p. 11 (the system clock derived by recovering the source's clock from the biphase input);\n"
    "  Section 8.2, p. 11 (the clock and data recovery: a preamble detector and a PLL of charge pump and VCO).\n"
    "  https://www.ti.com/lit/ds/symlink/dir9001.pdf\n"
    "- [CK3] Cirrus Logic, CS8416 192 kHz Digital Audio Interface Receiver, DS578F3 (2007): Section 17.2, p. 51 (a\n"
    "  channel-status block of about 192 frames). https://statics.cirrus.com/pubs/proDatasheet/CS8416_F3.pdf\n")

INDEX_ANCHOR = "| `fig_time_channel.py` |"
INDEX_NEW_ROWS = (
    "| `clock_sync_notes.py` | Plan Section 44 gains 44.3, how audio hardware shares one sample clock (Eqs. 148 to 152, Table 86, Figure 120), and 44.4, what that means for the time channel and the word-clock design (Eq. 153); the choices become 44.5 with four rows; Figure 119's paragraph and caption, [U4]'s sections on synchronisation and feedback, [CK1] to [CK3]. Runs `clock_sync_renumber.py --apply` first. Run once from the repository root. | Historical |\n"
    "| `clock_sync_renumber.py` | Shifts the plan's Eqs. 148 and up by 6, Tables 86 and up by 1 and Figures 120 and up by 1 for Section 44's new subsections, with the references to them in the plan (not its References), in the other notes where a line names the plan, in the code's comments (not those citing Heinzel's paper, whose equations stay), in this index and the figure scripts; rows on earlier renumberings kept as written. Without `--apply` it lists every change and skip for review. | Historical |\n"
    "| `fig_clock_jitter.py` | Figure 120 of the plan (Section 44.3): the SNR a sampling clock's rms jitter allows for a full-scale sine against its frequency, for 1 ns, 100 ps, 10 ps and 1 ps, with the ideal 16- and 24-bit limits. Run: `python fig_clock_jitter.py`. | Reusable |\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    raw = path.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def write(path, text, crlf):
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def once(text, old, new, name):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{name}: anchor found {n} times: {old[:70]!r}")
    return text.replace(old, new)


def main():
    if subprocess.run(["git", "diff", "--quiet", "--", str(PLAN)], cwd=ROOT).returncode != 0:
        raise SystemExit("the plan has uncommitted changes: not touched")
    before = sha(PLAN)
    r = subprocess.run([sys.executable, str(HERE / "clock_sync_renumber.py"), str(ROOT), "--apply"],
                       capture_output=True, text=True)
    print(r.stdout.strip().splitlines()[-1])
    if r.returncode != 0:
        raise SystemExit(r.stderr)
    t, crlf = read(PLAN)
    t = once(t, INTRO_OLD, INTRO_NEW, "intro")
    t = once(t, WC_OLD, WC_NEW, "word-clock paragraph")
    t = once(t, CAP_OLD, CAP_NEW, "Figure 119's caption")
    t = once(t, CHOICES_HEAD_OLD, NEW_SECTIONS + "### 44.5 Choices to make when it is built\n", "Section 44.3 heading")
    t = once(t, CHOICES_ROWS_ANCHOR, CHOICES_ROWS_NEW, "choices' last row")
    t = once(t, U4_OLD, U4_NEW, "[U4]")
    t = once(t, TS2_ANCHOR, CK_REFS, "[TS2]")
    if sha(PLAN) == before:
        raise SystemExit("the renumbering did not change the plan")
    write(PLAN, t, crlf)
    s, crlf2 = read(README)
    s = once(s, INDEX_ANCHOR, INDEX_NEW_ROWS + INDEX_ANCHOR, "index")
    write(README, s, crlf2)
    print("done: the plan's Section 44 and the index")


if __name__ == "__main__":
    main()
