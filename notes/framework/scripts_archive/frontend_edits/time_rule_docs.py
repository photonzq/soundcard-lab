r"""The time rule's reference and exclusive event-driven capture in the notes: framework_plan.md Section 4 (the stale
buffers: the shift only when the position ran ahead, and the new paragraph on a reference that is off), Section 24.1
and 30.1 (the packet's fill by mode), Section 30.7 and Table 61 (the exclusive event-driven runs), and interfaces.md
(event 24 beside the time rule's counter). Raw strings; each anchor must occur once.
Run from the repository root:  python time_rule_docs.py .
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def patch(rel, edits):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in edits:
        if s.count(old) != 1:
            sys.exit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    for bad in ("\t", "\r", "\x08", "\x0c", "\x0b", "\x07"):
        if bad in s:
            sys.exit(f"{rel}: a control character {bad!r} would be written")
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))
    print("edited", rel)


REFERENCE = r"""

**A reference that is off.** The rule compares each packet with the last packet written, so a wrong reference would
fail every packet after it: a time stamp that is late, or a position that the device reports before its counting has
settled, makes the elapsed time and the position advance of every later packet disagree by a growing amount. Two
measures prevent this. The frames of a dropped packet are taken out of $o_s$ and $p_\mathrm{last}$ only when its position
ran ahead of the clock, $p - p_\mathrm{last} > f_s\,(t - t_\mathrm{last})$, which is the stale buffer above; a packet
whose clock ran ahead shifts nothing. And the thread keeps the packet it dropped last as a candidate: when the next
packet fails against the reference but agrees with the candidate within $\epsilon_\mathrm{tol}$, the reference is the
one that is off. The candidate then becomes the reference, the frames taken out for the dropped run are put back, the
packet is written, and the frames of the dropped packets become a gap of zeros; the session goes on, and the event
`EV_TIME_REBASE` (24) records the change. Consecutive stale packets never agree with each other, since their positions
advance and their time stamps hardly do, so a run of stale buffers is still dropped. The built-in microphone of the
computer used for Section 30 needed this in exclusive event-driven mode: its first packets advanced by 211 and 13 frames
in 485 and 475 frames of time, and with the reference shifted after the first of them the rule dropped every later
packet, by about 7 s and growing; with the candidate it drops two packets at the start, writes about 210 frames
of zeros in their place, and runs on (Section 30.7)."""

patch("notes/framework/framework_plan.md", [
    (r"""record with the flag `TIME_MISMATCH`. The session goes on: the thread subtracts the packet's $N$ frames from $o_s$ and
from $p_\mathrm{last}$, because the device position counted them and the clock did not.""",
     r"""record with the flag `TIME_MISMATCH`. The session goes on: when the position ran ahead of the clock, the thread
subtracts the packet's $N$ frames from $o_s$ and from $p_\mathrm{last}$, because the device position counted them and the
clock did not."""),
    (r"""$\epsilon_\mathrm{tol} = 5\ \mathrm{ms} \times 48\,000\ \mathrm{s^{-1}} = 240$ frames in the tests (Section 18).
""",
     r"""$\epsilon_\mathrm{tol} = 5\ \mathrm{ms} \times 48\,000\ \mathrm{s^{-1}} = 240$ frames in the tests (Section 18).""" +
     REFERENCE + "\n"),
    (r"""capture packet's fill adds up to one device period that $T_x$ does not hold, at least 4.6 ms on this computer
(Section 30.7); in exclusive timer-driven mode it adds none.
""",
     r"""capture packet's fill adds up to one device period that $T_x$ does not hold, at least 4.6 ms on this computer
(Section 30.7); in exclusive mode, event- or timer-driven, it adds none.
"""),
    (r"""settle it by mode: in shared mode at least 4.6 ms of the fill lies outside $T_x$, in exclusive timer-driven mode none.
""",
     r"""settle it by mode: in shared mode at least 4.6 ms of the fill lies outside $T_x$, in exclusive mode none.
"""),
    (r"""| Exclusive, timer-driven, buffer 53.3 ms | 2 | 8032 | 193.0 | 154.6 | 32.5 | 5.9 |
""",
     r"""| Exclusive, timer-driven, buffer 53.3 ms | 2 | 8032 | 193.0 | 154.6 | 32.5 | 5.9 |
| Exclusive, event-driven, buffer 10 ms | 1 | 6171 | 134.6 | 103.7 | 25.0 | 5.9 |
| Exclusive, event-driven, buffer 10 ms | 2 | 5646 | 137.6 | 103.7 | 26.0 | 7.9 |
"""),
    (r"""supposed. In exclusive timer-driven mode the rest is 5.9 to 6.4 ms, so $L_c + T_r$ is 3.9 to 4.4 ms, within the two
polls of 2 ms; the packet's fill lies inside $T_x$ there, and Eq. (83) with a whole device period for $L_c$ is an upper
bound. Which part of the fill the time stamps leave out therefore depends on the mode, and $D/f_s$, which the engine
reports once $\Delta$ is measured, is the latency to rely on.
""",
     r"""supposed. In exclusive mode the rest is 5.9 to 6.4 ms timer-driven and 5.9 to 7.9 ms event-driven, so $L_c + T_r$ is
3.9 to 5.9 ms, less than one device period; the packet's fill lies inside $T_x$ there, and Eq. (83) with a whole device
period for $L_c$ is an upper bound. Which part of the fill the time stamps leave out therefore depends on the mode, and
$D/f_s$, which the engine reports once $\Delta$ is measured, is the latency to rely on. On the best measured row of
Table 27, exclusive event-driven with a 10 ms buffer, $T_q + T_x$ came out at 128.7 and 129.7 ms against the 129.5 ms of
Table 27, and the pass-through's latency at 134.6 and 137.6 ms, 16 to 19 ms below the 153.5 ms that Eq. (83) gave in
Table 58 with a whole period for the packet's fill and for the render pass.
"""),
    (r"""Exclusive event-driven mode, the best row of Table 27, could not be measured on this computer: its input dropped every
packet as a time mismatch (the ingest's rule that a packet's position and time stamp agree within 5 ms), with the two
apart by about 7 s and growing, and the pass-through then counted every frame as missing and reported the drift, as
designed. The timer-driven exclusive input with a buffer of 10.7 ms lost about 20 packets a second as gaps; with
53.3 ms it ran clean. The cable check of Section 30.6, which gives $D$ without the room, waits for the user's cabling.
""",
     r"""Exclusive event-driven mode first failed on this computer for a reason outside the pass-through: the input's first
packets advanced their positions by 211 and 13 frames in 485 and 475 frames of time, the time rule of Section 4 dropped
them, and with its reference shifted after the first of them it dropped every later packet as well, with the two apart
by about 7 s and growing; the pass-through counted every frame as missing and reported the drift, as designed. With the
rule's reference corrected (Section 4, a reference that is off) the input runs at 48 000 frames a second after two
packets dropped and about 210 frames of zeros at its start, and the two rows above were measured. In this mode the
microphone also delivers about 43 copies of a packet a second, 0.2 ms after it, which the repeat rule of Section 4
drops without a gap. The timer-driven exclusive input with a buffer of 10.7 ms lost about 20 packets a second as gaps;
with 53.3 ms it ran clean. The cable check of Section 30.6, which gives $D$ without the room, waits for the user's
cabling.
"""),
])

patch("notes/framework/interfaces.md", [
    (r"""packets dropped by the capture's time rule) to the stream status after `clipped_samples`;""",
     r"""packets dropped by the capture's time rule; a packet that the rule writes after finding its reference off counts
  as none, and gives the event 24, `EV_TIME_REBASE`, with `arg0` its disagreement with the old reference in frames,
  signed, and `arg1` the stale frames put back; framework plan, Section 4) to the stream status after
  `clipped_samples`;"""),
])
