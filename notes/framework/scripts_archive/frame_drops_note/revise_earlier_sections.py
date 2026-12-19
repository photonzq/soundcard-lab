r"""Brings the earlier sections of the frame-drops note (e2x2_frame_drops.md) into line with Section 11, at the user's
request that what was agreed in the critical second reading be written into the note itself: Section 1's points,
Section 4.5's heading and a closing sentence, the counts of Sections 7.1, 8.12 and 8.16 and Table 19, the decay's
reading in Sections 7.5 and 7.7, the xHCI bound of Section 8.3, the refill of Sections 6.5 and 8.4, the reference
code's open points in Section 8.5, the firmware claim of Section 8.11, the conclusions of Section 8.14, the
consequences of Sections 10.1 to 10.4 and 10.6 with Table 24, and Section 11's own statements about what was
revised. The archived texts beside this script (intro.md, windows.md, section10_6.md, section11.md) stay as they were
inserted; this script is the record of the revisions. Each old text must occur exactly once in the note, or nothing is
written. Keeps the note's line endings.

    python revise_earlier_sections.py           # writes the files
    python revise_earlier_sections.py --dry-run # only checks that every old text occurs once"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTE = HERE.parents[1] / "e2x2_frame_drops.md"

E = []  # (old, new) for the note

# ---- Section 1
E.append((r"""- **The silence is inserted inside the device.** On the USB wire the host's playback packets ran on unbroken through a
  slip (Section 4.5), and in the slip test the device's digital loop of the playback showed a run of exact zeros as
  long as each slip (Section 5.4). A host that fell behind would have left out at least ten packets, not two
  (Section 8.3).""",
r"""- **The device inserts the silence; what starves it is open.** The playback that the host submitted ran on unbroken
  through a slip (Section 4.5), and in the slip test the device's digital loop of the playback showed a run of exact
  zeros as long as each slip, with every sample kept (Section 5.4). On a host controller that schedules its
  transfers by frame number, a host that fell behind would have left out at least ten packets, not two (Section 8.3);
  on one that does not, a playback stream that resumes a few microframes late gives exactly the observed signature,
  and keeping every sample through repeated slips even requires that the host's packets reached the device later
  after each slip, unless the E2x2's FIFO is far larger than the reference's (Sections 11.2 and 11.3)."""))
E.append((r"""- **Two packets follow from the firmware's playback buffer.** XMOS's reference firmware, which the E2x2 runs with its
  names changed (Section 8.11), keeps about one packet of margin in its playback FIFO and, after an underflow, plays
  silence until it holds one packet of the largest size again: two packets of 24 frames at 192 kHz (Section 8.4,
  Eq. 7).""",
r"""- **Two packets fit the firmware's playback buffer.** XMOS's reference firmware, on which the E2x2's is built to
  judge by its descriptors (Section 8.11), keeps about one packet of margin in its playback FIFO and, after an
  underflow, plays silence until it holds one packet of the largest size again: two packets of 24 frames at 192 kHz
  if the FIFO ran dry while the packets came on time (Section 8.4, Eq. 7). A playback stream that falls two
  microframes behind gives the same two packets (Eq. 30)."""))
E.append((r"""  (Section 7.2) and thin out with a time constant of 6 to 7 minutes (Sections 7.7 to 7.9). A record of two hours,
  most likely started from the pages, held none (Sections 3 and 7.5), and the external power supply made no
  difference (Section 5.4).""",
r"""  (Section 7.2), and an opening's first later slip lowers the rate of further ones about tenfold, so that, averaged
  over the openings, the slips thin out over the first minutes (Sections 7.7 to 7.9 and 11.4). A record of two hours,
  most likely started from the pages, held none (Sections 3 and 7.5), and the external power supply made no
  difference (Section 5.4)."""))
E.append((r"""  8.13). The flag changes only how the playback begins (Section 8.14).""",
r"""  8.13). The flag changes how the playback begins and, with it, how far ahead the playback stays queued for the
  whole stream, about twelve transfers of 1 ms instead of about one (Sections 8.14 and 11.5); which of the two stops
  the slips is not established (Section 11.6)."""))
E.append((r"""- **What carries over to Windows is the device's part.** The FIFO's refill and its length are the firmware's and the
  same under any host; by XMOS's reference firmware, whose prefill is sized from 192 kHz, a packet may come four times
  as late at 44.1 or 48 kHz as at 192 kHz before the device inserts anything, and the silence then lasts five packets
  (Section 10.1). Delays in the host's software reach the device only as gaps of whole frames, under either system
  (Section 10.2). The trigger found under Linux, the way the driver starts the two streams, showed no sign under
  Windows, where none of the three steps had the device's size and the drops most likely come from the host's side
  (Sections 10.3 and 10.4).""",
r"""- **What carries over to Windows is the device's part.** The FIFO's refill is the firmware's and the same under any
  host; by XMOS's reference firmware, whose prefill is sized from 192 kHz, a packet may come four times as late at
  44.1 or 48 kHz as at 192 kHz before the device inserts anything (Section 10.1). Delays in the host's software reach
  the device only when they exceed the transfers queued ahead of the bus (Section 10.2). What the flag changes under
  Linux, the start and the queue's depth, has no counterpart in the Windows records, where none of the three steps
  had the size of the Linux slips and the drops most likely come from the host's side (Sections 10.3 and 10.4)."""))
E.append((r"""and the slips' decay better described as a change of state after the first later slip.""",
r"""and the slips' decay better described as a change of state after the first later slip; the earlier sections have
been revised to agree with it."""))

# ---- Section 4.5
E.append((r"""### 4.5 The device inserts the silence: the host's playback ran on unbroken""",
r"""### 4.5 The device inserts the silence, and the playback that the host submitted ran on unbroken"""))
E.append((r"""because the silence passes the device's converters and comes back with their noise.""",
r"""because the silence passes the device's converters and comes back with their noise. The recording shows what the
host submitted, not the microframes in which the controller sent it: usbmon records the transfers at the driver, and
the analysis kept only the playback transfers' submissions and the capture transfers' completions (Sections 11.2 and
11.5)."""))

# ---- Section 6.5
E.append((r"""would start a re-prime and its two packets of silence; this is an inference from the reference firmware, not a
measurement.""",
r"""would start a re-prime, with as many packets of silence as the stream comes late (Eq. 30); this is an inference from
the reference firmware, not a measurement."""))

# ---- Section 7.1
E.append((r"""$-97$ frames on one input and one of $+95$ frames on the other two. These are one event each, of 96 frames: at 1 kHz
and 192 kHz a step of half the tone's period, 96 frames, turns the phase by $\pi$, which reads with either sign""",
r"""$-97$ frames on one input and one of $+95$ frames on the other two. These are one event each, of about half the
tone's period, 95 frames by their runs of zeros: at 1 kHz and 192 kHz a step of half the tone's period, 96 frames,
turns the phase by $\pi$, which reads with either sign"""))
E.append((r"""and four packets (96 frames, 2 events), and every one""",
r"""and four packets (95 frames, 2 events), and every one"""))

# ---- Section 7.5
E.append((r"""(Section 7.7 finds that the slips thin out with a time constant of about 7 minutes, at which rate the record would
have held about one slip; the differences below are then not needed to explain the record, though they remain
differences between the two ways of opening the device.)""",
r"""(Section 7.7 finds that the slips thin out over the first minutes, at which rate the record would have held about
one slip; the differences below are then not needed to explain the record, though they remain differences between the
two ways of opening the device. Section 11.4 describes the thinning instead as a lower rate after an opening's first
later slip, under which the record had a chance of 0.043 of none, so the differences may be needed after all.)"""))

# ---- Section 7.7
E.append((r"""### 7.7 Openings of 1200 s: the lattice holds to 1100 s, and the slips thin out with a time constant of about 7 min""",
r"""### 7.7 Openings of 1200 s: the lattice holds to 1100 s, and the slips thin out over the first minutes"""))
E.append((r"""26.1, $p = 3 \times 10^{-7}$; Figure 8).""",
r"""26.1, $p = 3 \times 10^{-7}$; Figure 8). It describes the rate averaged over the openings. Within an opening, the
first later slip lowers the rate of further slips about tenfold, and that change of state alone makes the averaged
rate fall in this way, $\tau$ then measuring how fast the openings reach their first lattice slip (Section 11.4,
Eq. 32)."""))
E.append((r"""chance of none of 0.04, or 0.31 at the ends of its interval. Either way the record without a slip is no longer
surprising: it began about four minutes after the streams opened and ran almost entirely in the quiet part of an
opening.""",
r"""chance of none of 0.04, or 0.31 at the ends of its interval. Either way the record without a slip is no longer
surprising under the decay: it began about four minutes after the streams opened and ran almost entirely in the quiet
part of an opening. Under the change of state of Section 11.4 its chance is 0.043 (0.007 to 0.14), mildly
surprising, so the record does not decide between the two descriptions."""))

# ---- Section 8.3
E.append((r"""### 8.3 A host that falls behind would leave ten packets out, so the two-packet slip is the device's own""",
r"""### 8.3 A host that falls behind leaves ten packets out only where the controller schedules by frame number"""))
E.append((r"""converters (Section 4.5). The slip therefore happens inside the device while the host's packets arrive on time.""",
r"""converters (Section 4.5). Where the controller schedules by frame number, the slip therefore happens inside the
device while the host's packets arrive on time. The controller does so only if it reports the Contiguous Frame ID
capability; otherwise every transfer goes out as soon as the controller can send it, and a transfer that reaches an
empty ring can resume the playback a few microframes late with every sample kept, which gives the slips' signature
(Section 11.2)."""))

# ---- Section 8.4
E.append((r"""held, because the FIFO was empty when the silence began. That fits Section 7.6, where openings that slipped in their
first seconds slipped later as often as those that did not.""",
r"""held, because the FIFO was empty when the silence began. With every sample kept, that holds only if the host's packets
reached the device correspondingly later after the slip; with the packets on time, the FIFO would keep each silence
(Eqs. 28 to 30, Section 11.3). It fits Section 7.6, where openings that slipped in their first seconds slipped later
as often as those that did not; a later slip, by contrast, lowers the rate of further slips about tenfold (Section
11.4)."""))

# ---- Section 8.5
E.append((r"""  either: with the level constant, the margin at the closest phase is the same in every cycle.""",
r"""  either: with the level constant, the margin at the closest phase is the same in every cycle. Section 11.4 finds the
  thinning to be a change of state after an opening's first later slip, which needs a slip to leave more margin than
  there was before: a FIFO that keeps the silence (Eq. 29), or a host stream restarted with a larger lead (Section
  11.6)."""))

# ---- Section 8.11
E.append((r"""### 8.11 Starting the playback first removed the slips, and the E2x2 runs XMOS's reference code with its names changed""",
r"""### 8.11 Starting the playback first removed the slips, and the E2x2's descriptors follow XMOS's reference code with its names changed"""))
E.append((r"""What the flag changes in the device is therefore when the
first playback packets arrive, and in what phase to the device's own cycle; how that phase then keeps the FIFO's
margin small for minutes, with the lattice of Section 7.2 and the decay of Section 7.7, the reference code does not
show.""",
r"""What the flag changes in the device is therefore when the
first playback packets arrive, and in what phase to the device's own cycle, and, for the whole stream, how far ahead of
the bus the playback stays queued (Section 8.14); which of the two stops the slips, and how either keeps the FIFO's
margin small for minutes, with the lattice of Section 7.2 and the thinning of Section 7.7, the reference code does not
show (Section 11.6)."""))
E.append((r"""Topping changed only the names, its own and the output channels' (from
"Playback 1");""",
r"""In its strings Topping changed only the names, its own and the output channels' (from
"Playback 1"), and what else it changed in the firmware the descriptors do not show;"""))

# ---- Section 8.12
E.append((r"""8 of the 11 are steps of about two packets, the others of three, four and minus three
packets, each with a run of zeros on the inputs;""",
r"""8 of the 11 are steps of about two packets, the others of three, four and five
packets, the last read by the test as minus three packets ($-71 \equiv 121$ frames modulo 192) and 121 frames long by
its run of zeros (Section 11.1), each with a run of zeros on the inputs;"""))

# ---- Section 8.14
E.append((r"""### 8.14 The playback-first flag was made for streams that would not start, and changes only how the playback begins""",
r"""### 8.14 The playback-first flag was made for streams that would not start, and changes how the playback begins and how far ahead it stays queued"""))
E.append((r"""**What the E2x2 can feel of it.** The queue matters only to a host that falls behind, and a late host would leave at
least ten packets out, while every sample the host sent reached the converters (Section 8.3). The lag of the copies
moves the playback FIFO's level by about one frame (Section 8.5). What remains is the start: when the first playback
packets reach the device relative to its capture stream, and their sizes.""",
r"""**What the E2x2 can feel of it.** The queue matters only to a host that falls behind. Where the controller schedules
by frame number, a late host would leave at least ten packets out, while every sample the host sent reached the
converters (Section 8.3); where it does not, a host that falls a few microframes behind gives the slips' signature,
and the queue's depth then matters for the whole stream (Section 11.2). The lag of the copies moves the playback
FIFO's level by about one frame (Section 8.5). What remains is the start, when the first playback packets reach the
device relative to its capture stream and their sizes, and possibly the queue."""))
E.append((r"""  whole opening, as the flag's start did, and a slip does not protect what follows, as Section 7.6 found.""",
r"""  whole opening, as the flag's start did, and an early slip does not protect what follows, as Section 7.6 found,
  while a later slip does, about tenfold (Section 11.4)."""))
E.append((r"""**What follows.** Whatever the flag does acts at the start: its openings never had an underflow, so the state they
began in lasted 500 s, and 1200 s in each of the 14 openings of Section 8.16. Without the flag the openings slip
again after a refill, so neither their start nor a refill
leaves enough margin at the lattice's worst phase. In lib_xua v3.5.1 the flag's start would fill the FIFO with two
packets of 24 frames, as a refill does, and could not differ from it. The E2x2's firmware must therefore start its
playback differently from the reference, in a way that favours playback packets arriving with the capture's over
packets that follow them by 2 or 3 ms. That is an inference; the firmware is not public.""",
r"""**What follows.** Whatever the flag does acts from the start: its openings never had an underflow, so the state they
began in lasted 500 s, and 1200 s in each of the 14 openings of Section 8.16. Without the flag an opening slips again
after an early refill as often as before it, so neither the start nor an early refill leaves enough margin at the
lattice's worst phase, while after its first later slip an opening slips about ten times less often (Section 11.4).
In lib_xua v3.5.1 the flag's start would fill the FIFO with two packets of 24 frames, as a refill does, and could not
differ from it. Either the E2x2's firmware starts its playback differently from the reference, in a way that favours
playback packets arriving with the capture's over packets that follow them by 2 or 3 ms, or what protects the flag's
openings is the deeper queue that the flag keeps for the whole stream (Section 11.6). Both are inferences; the
firmware is not public."""))
E.append((r"""Not in the silicon either: the same chip plays 500 s without a slip when the playback
starts first, and rarely slips under Windows (Section 6). Most likely in the firmware: the device inserts the silence
while every packet of the host arrives on time, and whether it does depends on how the host's first playback packets
arrive, which a robust playback buffer should not care about; lib_xua's history shows weaknesses of this kind fixed
after the version the E2x2's firmware is likely built on. Linux works as designed: copying the capture's sizes, and
waiting for the capture's first packets to have sizes to copy, is a legitimate reading of implicit feedback that most
devices run with. Linux is, however, where a remedy is at hand, as it was for the Behringer interfaces (Section 8.8):
the flag set now, and an entry for 152a:8752 in the kernel's quirk table for good. A firmware from Topping built on a
newer lib_xua would remove the cause.""",
r"""Not in the silicon either: the same chip plays 500 s without a slip when the playback
starts first, and rarely slips under Windows (Section 6). Between the host's scheduling and the firmware the records
do not decide. The device inserts the silence, but with every sample kept the host's packets must have reached it
later after each slip, unless its FIFO is far larger than the reference's (Section 11.3); on a host controller that
does not schedule by frame number, a playback queued only about one transfer ahead can fall a few microframes behind
when a capture completion comes late (Sections 11.2 and 11.5); and the firmware's small margin, about one packet at
192 kHz (Section 10.1), is what lets such a delay through. lib_xua's history shows weaknesses at the start of a
stream fixed after the version the E2x2's firmware is likely built on. Linux works as designed: copying the capture's
sizes, and waiting for the capture's first packets to have sizes to copy, is a legitimate reading of implicit feedback
that most devices run with. Linux is, however, where a remedy is at hand, as it was for the Behringer interfaces
(Section 8.8): the flag set now, and an entry for 152a:8752 in the kernel's quirk table for good. Whether a newer
firmware from Topping would remove the cause depends on which side the cause lies, which the observations of Section
11.6 would settle."""))

# ---- Section 8.16 and Table 19
E.append((r"""All 177
events of the Linux runs without the flag""",
r"""All 175
events of the Linux runs without the flag"""))
E.append((r"""*Table 19. Every run of the slip test on the E2x2 at 192 kHz, with its events sorted by the path their zeros came
from; an early opening is one whose first event came within 10 s.*""",
r"""*Table 19. Every run of the slip test on the E2x2 at 192 kHz, with its events sorted by the path their zeros came
from, steps on different inputs that agree modulo the tone's period counted as one event (Section 11.1); an early
opening is one whose first event came within 10 s.*"""))
E.append((r"""| Cleared | 64, 500 s | 32 000 | 60 | 96 | 31 | 0 |""",
r"""| Cleared | 64, 500 s | 32 000 | 60 | 94 | 31 | 0 |"""))

# ---- Sections 10.1 to 10.6 (the same edits go into windows.md and section10_6.md below)
W = []  # (old, new) shared by the note and windows.md
W.append((r"""must arrive before it plays (Eq. 25, with the prefill of 604 bytes of Eq. 24), the silence an underflow inserts
(Eq. 26) and the lateness a packet may have once it plays (Eq. 27).""",
r"""must arrive before it plays (Eq. 25, with the prefill of 604 bytes of Eq. 24), the silence an underflow inserts
when the FIFO runs dry while the packets come on time (Eq. 26; when the host falls behind, the silence is its delay,
Eq. 30) and the lateness a packet may have once it plays (Eq. 27)."""))
W.append((r"""*Figure 13. The lateness a playback packet may have before the E2x2's FIFO runs dry (blue) and the silence an
underflow then inserts (red),""",
r"""*Figure 13. The lateness a playback packet may have before the E2x2's FIFO runs dry (blue) and the silence an
underflow then inserts while the packets come on time (red),"""))
W.append((r"""- A slip at 48 kHz would last 30 frames, five packets, and not the 12 frames that Section 2.1 expected for two packets
  of 6 frames. The zero-run rule of Section 9.1, more than 10 exact zeros, catches it all the same.""",
r"""- A slip at 48 kHz from a FIFO that runs dry while the packets come on time would last 30 frames, five packets, and
  not the 12 frames that Section 2.1 expected for two packets of 6 frames; a host stream that falls behind by more
  than the four packets of margin would leave a silence as long as its delay (Eq. 30). The zero-run rule of Section
  9.1, more than 10 exact zeros, catches either."""))
W.append((r"""- Openings at 48 kHz under Linux without the playback-first flag test both points at once: few or no slips, and any
  slip a step of 30 frames with a run of 30 zeros on a digital loop, if the firmware follows the reference; steps of
  12 frames would show that it sizes its prefill from the rate in use.""",
r"""- Openings at 48 kHz under Linux without the playback-first flag test both points at once and tell the two pictures
  of Section 11.6 apart: a FIFO that runs dry while the packets come on time gives steps of 30 frames with runs of 30
  zeros on a digital loop, if the firmware follows the reference, and steps of 12 frames would show that it sizes its
  prefill from the rate in use; a host stream two microframes behind gives few slips or none."""))
W.append((r"""Under Linux a transfer submitted to an empty ring starts at least 10 microframes later (Section 8.3 [U18]).""",
r"""Under Linux a transfer submitted to an empty ring starts at least 10 microframes later where the controller schedules
by frame number (Section 8.3 [U18]), and as soon as the controller can send it where it does not (Section 11.2)."""))
W.append((r"""Under either system the device then goes without playback for whole frames of packets, ten or more under Linux and
up to eight for each frame of 1 ms under Windows, not for two packets. The two-packet slips of the
E2x2, with every sample kept, cannot come from the host's software falling behind (Section 8.3), and that conclusion
does not depend on the system.""",
r"""Under Windows, and under Linux with frame-number scheduling, the device then goes without playback for whole frames
of packets, ten or more under Linux and up to eight for each frame of 1 ms under Windows, not for two packets, and
under Windows the late packets' samples are lost. Under Linux without frame-number scheduling the playback can instead
resume a few microframes late with every sample kept, the signature of the E2x2's slips (Sections 11.2 and 11.3), so
whether those slips come from the host's software falling behind depends on the controller."""))
W.append((r"""What differs between the systems is the lead. Linux's driver keeps two to four transfers of 1 ms queued without the
playback-first flag and about twelve with it (Section 8.14).""",
r"""What differs between the systems is the lead. Linux's driver keeps about twelve transfers of 1 ms queued with the
playback-first flag and, by the loop delay of the recorded slips, about one without it (Sections 8.14 and 11.5),
where Section 8.14 had reckoned two to four from frame-number scheduling."""))
W.append((r"""### 10.3 What sets the slips off under Linux is the start of the playback, and Windows shows no sign of it""",
r"""### 10.3 What the flag changes under Linux, the start and the queue, has no counterpart in the Windows records"""))
W.append((r"""Under Linux the slips depend on how the playback begins: with the playback-first flag, which changes only the start
(Section 8.14), none came in 8 openings of 500 s and 14 of 1200 s, and without it 8 of 8 openings slipped on the
same evening (Sections 8.11, 8.12 and 8.16).""",
r"""Under Linux the slips depend on what the playback-first flag changes, how the playback begins and how far ahead it
stays queued (Section 8.14): with the flag none came in 8 openings of 500 s and 14 of 1200 s, and without it 8 of 8
openings slipped on the same evening (Sections 8.11, 8.12 and 8.16)."""))
W.append((r"""(Section 6.2), and none of the three steps had the size of the device's refill, two packets (Section 6.3). In 3300 s of
openings the device's own mechanism therefore did not show under Windows at all.""",
r"""(Section 6.2), and none of the three steps had the size of the Linux slips, two packets (Section 6.3). In 3300 s of
openings the mechanism of the Linux slips therefore did not show under Windows at all."""))
W.append((r"""- The driver queues several milliseconds of playback from the first packet on. That is the other part of what the
  flag changes under Linux, and Section 8.14 found it to matter only to a host that falls behind; it is listed for
  completeness.""",
r"""- The driver queues several milliseconds of playback from the first packet on. That is the other part of what the
  flag changes under Linux, and it protects against a host that falls behind, which on a controller without
  frame-number scheduling can cause the Linux slips (Section 11.2)."""))
W.append((r"""disturbances of the tone 8 to 14 ms apart (Section 6.3). None has the device's two-packet size.""",
r"""disturbances of the tone 8 to 14 ms apart (Section 6.3). None has the two-packet size of the Linux slips."""))
W.append((r"""established. The step of $+24$ frames has the size of one packet, which the device's refill at 192 kHz, two packets,
does not give either.""",
r"""established. The step of $+24$ frames has the size of one packet, which a FIFO running dry while the packets come on
time does not give at 192 kHz, though a host stream one microframe behind would (Eq. 30)."""))
W.append((r"""at 192 kHz (Table 23 for other rates) and Windows' discard of late packets [FD5]; the last column says where each was
seen.*""",
r"""at 192 kHz (Table 23 for other rates) and Windows' discard of late packets [FD5]; the last column says where each was
seen, or may have been.*"""))
W.append((r"""| The device's FIFO runs dry while the host's packets arrive on time, and refills | Device firmware (Section 10.1) | Every packet, on time | A lasting step of $+n$ packets ($+48$ frames at 192 kHz), every sample kept; on a digital loop a run of exactly as many zeros | Linux, 26 slips in 23 openings of 100 s (Section 5.4) and many more in the longer runs (Section 7) |""",
r"""| The device's FIFO runs dry while the host's packets arrive on time, and refills | Device firmware (Section 10.1) | Every packet, on time | A lasting step of $+n$ packets ($+48$ frames at 192 kHz), every sample kept; on a digital loop a run of exactly as many zeros; the FIFO then holds the silence (Eq. 29) | The Linux slips, if the E2x2's FIFO is far larger than the reference's (Section 11.3) |
| The host's stream falls $k$ microframes behind and stays behind, after its ring ran empty, on a controller without frame-number scheduling | Host controller (Section 11.2) | Every packet, $k$ microframes late | A lasting step of $+k$ packets, every sample kept; on a digital loop a run of exactly as many zeros (Eq. 30) | The Linux slips, if the controller lacks the capability (Sections 11.2 and 11.3) |"""))
W.append((r"""which each mechanism of Table 24 acts and the mark it leaves. Only the device's own refill keeps every sample and
inserts a fixed number of packets of silence; the host-side mechanisms lose whole transfers or move frames.""",
r"""which each mechanism of Table 24 acts and the mark it leaves. A refill keeps every sample and inserts a whole number of
packets of silence, whether the FIFO ran dry with the packets on time or the host's stream fell a few microframes
behind; the other mechanisms lose whole transfers or move frames."""))
W.append((r"""exactly $n$ packets with every sample kept points at the device's refill, which under Windows did not show in these
tests and at 44.1 or 48 kHz needs a packet four times as late as at 192 kHz (Section 10.1). The working principle of
Sections 2 to 9 thus carries over in its device part, the FIFO's refill and its sizes, and in its USB part, the host
controller's timing and the lattice it could produce; the trigger found under Linux, the order in which the driver
starts the two streams, does not, as far as the 33 openings show.""",
r"""a whole number of packets with every sample kept points at the device's refill, whatever starved it, which under
Windows did not show in these tests and at 44.1 or 48 kHz needs a packet four times as late as at 192 kHz (Section
10.1). The working principle of Sections 2 to 9 thus carries over in its device part, the FIFO's refill, and in its USB
part, the host controller's timing and the lattice it could produce; what the flag changes under Linux, the start of
the two streams and the queue's depth, has no counterpart in the 33 openings under Windows."""))
S106 = []  # (old, new) shared by the note and section10_6.md
S106.append((r"""Only the driver's flag, a module option that
the administrator sets, changes the start;""",
r"""Only the driver's flag, a module option that
the administrator sets, changes the start, and with it the queue's depth;"""))
S106.append((r"""6.3), so the driver's own start already leaves the device its margin, whatever that start is, and the steps that did""",
r"""6.3), so the driver's own start and queue already leave the device its margin, whatever they are, and the steps that did"""))
# windows.md holds Section 10.6 too, so the 10.6 edits also apply there
S11 = []  # (old, new) shared by the note and section11.md
S11.append((r"""1200 s; 11 in 8 (8) of the control; 15 in 8 (8) of the capture-first start (`stats_counts.py`). The recount corrects
three statements of this note:""",
r"""1200 s; 11 in 8 (8) of the control; 15 in 8 (8) of the capture-first start (`stats_counts.py`). The recount corrected
three statements of this note, which now read accordingly:"""))
S11.append((r"""- Table 19 and Section 8.16 count 177 events.""", r"""- Table 19 and Section 8.16 counted 177 events."""))
S11.append((r"""Merged, the count is 175. The two
  events are 95 frames by their zero runs, not 96 as Section 7.1 has it.""",
r"""Merged, the count is 175, as they now give. The two
  events are 95 frames by their zero runs, not 96 as Section 7.1 had it."""))
S11.append((r"""which Section 8.12 calls a step of minus three packets""", r"""which Section 8.12 called a step of minus three packets"""))
S11.append((r"""Section 8.14's conclusion that the device inserts the silence "while every packet of the host arrives on time" is
therefore not supported by the records.""",
r"""Section 8.14's former conclusion that the device inserts the silence "while every packet of the host arrives on
time" is therefore not supported by the records, and Section 8.14 now leaves the question open."""))
S11.append((r"""These findings change the reading of several earlier statements, which this note leaves as they were written:""",
r"""These findings changed the reading of several earlier statements, which have since been revised to agree with them:"""))


def apply(path, pairs):
    raw = path.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    bad = []
    for old, new in pairs:
        n = text.count(old)
        if n != 1:
            bad.append(f"{path.name}: {n} times: {old[:80]!r}")
            continue
        text = text.replace(old, new)
    return bad, (path, text.replace("\n", nl).encode("utf-8"))


def main():
    jobs = [(NOTE, E + W + S106 + S11)]
    results = [apply(p, pairs) for p, pairs in jobs]
    bad = [b for r in results for b in r[0]]
    if bad:
        sys.exit("nothing written; these old texts do not occur exactly once:\n" + "\n".join(bad))
    print(f"{len(E) + len(W) + len(S106) + len(S11)} edits to the note; all old texts found once in every file")
    if "--dry-run" in sys.argv:
        return
    for _, (path, data) in results:
        path.write_bytes(data)
        print("wrote", path.name)


if __name__ == "__main__":
    main()
