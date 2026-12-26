"""framework_plan.md, Section 160: under ASIO the pass-through already runs in the driver's callback, and only its
margin is left to remove (Eqs. 556 and 557, Table 381, Figure 472); and a sentence after Section 30.3's remark that the
pass-through would move into the ASIO callback unchanged, pointing to it. The numbers are those printed by
asio_pass_numbers.py in this folder. The plan's line endings are kept. Each anchor must occur exactly once, Section
159 must be the plan's last section, and no Section 160 may exist yet.

Run:  python notes_passthrough_asio.py <repository root>
"""
import re
import sys
from pathlib import Path

PLAN = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"

POINTER_OLD = "the pass-through source would move into\nthat callback unchanged."
POINTER_NEW = POINTER_OLD + (" Section 160 finds that it has, since ASIO was built, and that only the pass-through's"
                             " margin is left to remove.")

SECTION = r"""
## 160. Under ASIO the pass-through already runs in the driver's callback, and only its margin is left to remove

Section 30.3 put off the one path shorter than the pass-through's design in the render thread, the full-duplex callback
of an ASIO driver, which receives the input buffer and fills the output buffer of the same period, until the engine
supported ASIO, and expected the pass-through source to move into that callback unchanged. ASIO is now built: the
engine runs both its streams on one ASIO driver (Section 110.18), chosen as a device in the Settings dialog (Section
110.20). The user asked whether the callback can now shorten the pass-through's latency from input jack to output
jack. It already does whenever the engine runs on an ASIO driver, because the callback ingests the input half before
it renders the output half and the pass-through is one of the render's sources: the waits of the capture and the render
threads and the engine's output queue of Eq. (83) are gone (Section 160.1). What is left is the driver's round trip,
which no program reaches, and the pass-through's margin, which the callback does not need (Section 160.2). Section
160.3 sets out the cases for the margin and the buffer, and Section 160.4 the check that would measure the result. The
numbers come from `scripts_archive/asio_passthrough/asio_pass_numbers.py` and the figure from
`scripts_archive/fig_passthrough_asio.py`. Nothing is built or measured here.

### 160.1 In the callback the pass-through's offset comes out at its margin

The ASIO stream's core works in a fixed order at each buffer switch (Section 110.17). It hands the input half just
filled, the frames at the positions $p$ to $p + N - 1$ for a buffer of $N$ frames, to `ingest_packet`, which writes
them to the raw ring and runs the input filter of Section 27 on them into the filtered ring (`filter_feed`,
`engine/src/ingest.cpp`, lines 381 to 383). Only then does it call `output_render` for the output half whose first frame
has the index $p$, the half that sounds next. The rings and the output count the same positions from the same first
switch (Section 110.17), so when the render runs, every input frame up to $p + N - 1$ is in both rings.

The pass-through chooses its offset $L$ of Eq. (84) by the rule of Section 30.1, which was written for two threads. At
each render of the output frames $n_0$ to $n_0 + n - 1$ it takes the shortfall $s = n_0 + n - w$, with $w$ the number
of frames that every ring it reads has published (`need`, `engine/src/passthrough.cpp`, line 284); it keeps the largest
shortfall over the first second (`kPassMeasureSeconds`, `engine/src/passthrough.h`, line 47) and adds the margin $T_m$,
$L = \max s + T_m f_s$ (`passthrough.cpp`, line 318), with $f_s$ the rate. In the callback the last render of a half
ends at $n_0 + n = p + N = w$, and the half's earlier renders end sooner, so $\max s = 0$ in every callback and

$$
L = T_m f_s, \qquad T_\mathrm{pass} = \frac{L + D}{f_s} = \frac{D}{f_s} + T_m, \tag{556}
$$

where $T_\mathrm{pass}$ is the latency from input jack to output jack and $D$ the ASIO stream's round trip in frames,
$D = L_\mathrm{in} + L_\mathrm{out}$ by Eq. (447), the driver's input and output latencies, or the loop as measured
where those latencies are off (Section 110.17). Eq. (556) is Eq. (84) with the loopback offset $\Delta$ of Eq. (14)
equal to $D$: the input frame taken while output frame $n$ sounds has the index $n + D$ (Section 110.17), which is what
$\Delta$ means. Were the rings' and the output's counts to start $c$ frames apart, the shortfall would be $c$ in every
callback and $\Delta$ would be $D - c$, so that $L + \Delta$, and with it Eq. (556), would stay as they are. The margin
$T_m$ is set on the Generator page as 0.5, 1, 2 or 5 ms, 2 ms by default
(`frontend/web/generator.html`, the select `d-pmargin`), and the engine takes any margin above 0 (`interfaces.md`,
code 44). Of the terms of Eq. (83), the capture thread's wait beyond the input half, the wait $T_r$ for the render
thread and the engine's queue within $T_q$ are gone; the buffering that remains is the driver's, inside $D$, and the
margin. The first second's measurement still runs, finds the shortfall 0 and starts the playback after it.

### 160.2 The driver's round trip sets the floor, and the margin is the one part the program can remove

The E2x2's driver follows two rules in time for its latencies, the same at 48 and at 192 kHz (Section 110.16):

$$
L_\mathrm{in} = N + 1.5\ \mathrm{ms} \cdot f_s, \qquad
L_\mathrm{out} = \begin{cases} 3.5\ \mathrm{ms} \cdot f_s, & N/f_s \le 4/3\ \mathrm{ms}, \\
N + 2.5\ \mathrm{ms} \cdot f_s + N/8, & N/f_s > 4/3\ \mathrm{ms}. \end{cases} \tag{557}
$$

At 64 frames and 48 kHz, a buffer of 1.333 ms, they give $L_\mathrm{in} = 64 + 0.0015 \times 48\,000 = 136$ frames and
$L_\mathrm{out} = 0.0035 \times 48\,000 = 168$ frames, so $D = 304$ frames, 6.333 ms, and Eq. (556) gives
$T_\mathrm{pass} = 6.333 + 2 = 8.333$ ms with today's default margin, 6.833 ms with 0.5 ms and 6.333 ms with none. At
256 frames and 192 kHz the analog loop measured with noise, 1163.29 frames or 6.059 ms (Section 110.17), gives 8.06,
6.56 and 6.06 ms, 0.27 ms below what the driver's latencies give. Table 381 lists the sizes, and Figure 472 draws
$T_\mathrm{pass}$ against the buffer's length.

*Table 381. The pass-through's latency $T_\mathrm{pass}$ of Eq. (556) on the E2x2's ASIO driver, with the round trip $D$
of Eq. (557) from the driver's latencies, for three margins; the row marked measured takes the analog loop measured at
256 frames and 192 kHz (Section 110.17) in place of $D$.*

| Rate | $N$ (frames) | Buffer (ms) | $L_\mathrm{in}$, $L_\mathrm{out}$ (frames) | $D/f_s$ (ms) | $T_\mathrm{pass}$, $T_m$ = 2 ms | $T_m$ = 0.5 ms | $T_m$ = 0 |
|---|---|---|---|---|---|---|---|
| 48 kHz | 32 | 0.667 | 104, 168 | 5.667 | 7.67 | 6.17 | 5.67 |
| 48 kHz | 64 | 1.333 | 136, 168 | 6.333 | 8.33 | 6.83 | 6.33 |
| 48 kHz | 128 | 2.667 | 200, 264 | 9.667 | 11.67 | 10.17 | 9.67 |
| 48 kHz | 256 | 5.333 | 328, 408 | 15.333 | 17.33 | 15.83 | 15.33 |
| 192 kHz | 32 | 0.167 | 320, 672 | 5.167 | 7.17 | 5.67 | 5.17 |
| 192 kHz | 256 | 1.333 | 544, 672 | 6.333 | 8.33 | 6.83 | 6.33 |
| 192 kHz, measured | 256 | 1.333 | (loop 1163.29) | 6.059 | 8.06 | 6.56 | 6.06 |
| 192 kHz | 2048 | 10.667 | 2336, 2784 | 26.667 | 28.67 | 27.17 | 26.67 |

![Figure 472](figures/framework_passthrough_asio.png)

*Figure 472. The pass-through's latency from input jack to output jack on the E2x2's ASIO driver, Eq. (556), against
the buffer's length, with the round trip of Eq. (557), for the margins of 2 ms (the default), 0.5 ms (the least the
Generator page offers) and 0 (Section 160.3). The squares mark the sizes the driver offers, powers of two from 32
frames: from 0.167 ms at 192 kHz and from 0.667 ms at 48 kHz, where a size has the length of the 192 kHz size four times
as many frames long. The step at 1.333 ms is that of the output latency in Eq. (557). The star is the analog loop
measured at 256 frames and 192 kHz. Drawing: `scripts_archive/fig_passthrough_asio.py`.*

Four things follow. First, the driver's own buffering sets the floor: beyond its two halves it adds 3.7 to 9.3 ms
(Section 110.16), so the round trip is never below 5.167 ms, at 32 frames and 192 kHz, and 5.667 ms at 48 kHz. Up to
1.333 ms the buffer adds little, because the output latency stays at 3.5 ms there: from 32 to 256 frames at 192 kHz the
round trip rises only from 5.167 to 6.333 ms. Above that length $D/f_s = 2.125\,N/f_s + 4.0$ ms, one buffer in each
direction and an eighth more. Second, near the floor the margin is a large share: at 64 frames and 48 kHz today's
default of 2 ms is $2/8.333 = 24$ % of the latency, and the least offered, 0.5 ms, is $0.5/6.833 = 7.3$ %. Third, the
pass-through's own filters add their delay in every backend: the input filter (Section 27) and the row's filter box
(Section 31), an infinite-impulse-response filter by its group delay, which changes with frequency, and a linear-phase
finite-impulse-response filter by half its length; a filter of minimum phase keeps this small. Only an interface's own
direct monitoring, where it has one, returns an input faster, and without the program's processing. Fourth, the only
pass-through measured under WASAPI, on the laptop's built-in device in exclusive event-driven mode with a 10 ms buffer,
took 134.6 and 137.6 ms (Table 61), most of it the reserve of that driver below WASAPI (Section 110.11). The E2x2's own
path under WASAPI has not been measured, so how much of the difference is ASIO's and how much the interface's is not
known.

The duplex thread built for WASAPI's exclusive event-driven mode (Section 110.14) serves capture and render in one
thread too, but it does not give what the callback gives here. The phase between the two endpoints' events stays, from
zero to one period and different at every start, and their order can change from one period to the next (Section
110.12), so the shortfall $s$ varies there and the margin is still needed.

### 160.3 The cases for the margin and the buffer

The margin and the buffer are settings of the software, so they are stated as cases with what each does; the choice is
the user's.

- **(A) As built.** The margin the user chooses, at least 0.5 ms on the page, gives $T_\mathrm{pass} = D/f_s + T_m$.
  Nothing changes.
- **(B) A margin of 0 allowed on an ASIO stream.** The page offers 0 ms when the pass-through's input and output are one
  ASIO stream, the gateway passes it, and the engine accepts 0 there and refuses it elsewhere, as it does now. The
  latency is $D/f_s$, the least the driver allows. In the callback the shortfall is 0 by construction: a jump of the
  driver's position moves input and output on together, since the ingest fills the input's gap with zeros and
  `output_skip` moves the output's index by the same frames (Section 110.17); a late callback is late for both; and a
  restart begins new sessions in both, after which the pass-through measures its offset again. A frame therefore cannot
  go missing for the threads' timing, which is what the margin guards against (Section 30.4), and the drift check sees
  no drift. It costs the engine's range check of the margin, an option on the page and the check of Section 160.4.
- **(C) The margin left out on an ASIO stream.** The engine uses $L = \max s$, 0 in the callback, whatever the margin,
  and reports it; under WASAPI and ALSA the margin keeps its meaning. The latency is that of (B) without a new option,
  but the setting then does nothing in one case, which its information would have to say.

For the buffer, the smallest that runs without late callbacks gives the shortest loop, and on the E2x2 little is gained
below 1.333 ms: 64 frames at 48 kHz come within $6.333 - 5.667 = 0.667$ ms of that rate's floor, and 256 frames at
192 kHz within $6.333 - 5.167 = 1.167$ ms of the floor, while at 32 frames and 192 kHz the callback's work already took
up to 70 and 89 % of its half with silent outputs and no fast path (Section 110.17).

### 160.4 The cable check of Section 30.6 would measure the result

Section 30.6's check gives $T_\mathrm{pass}$ directly: the generator plays noise on output 1, cabled to input 1; the
pass-through plays input 1 on output 2, cabled to input 2; and the cross-correlation of the two inputs gives $L + D$.
The E2x2 is cabled from output 1 to input 1 and from output 2 to input 2 already (Section 110.17), so the check needs no
new cabling, only the pass-through row of input 1 crossed to output 2 and no tone on output 2. At 256 frames and
192 kHz Eq. (556) with the measured loop predicts 8.06 ms with the default margin and 6.06 ms with none. The check has
not been run.
"""


def main():
    raw = PLAN.read_bytes()
    crlf = b"\r\n" in raw
    t = raw.decode("utf-8").replace("\r\n", "\n")
    if t.count(POINTER_OLD) != 1:
        raise SystemExit(f"{t.count(POINTER_OLD)} matches for the pointer's anchor")
    heads = re.findall(r"^## (\d+)\. ", t, flags=re.M)
    if heads[-1] != "159":
        raise SystemExit(f"the plan's last section is {heads[-1]}, not 159: place Section 160 by hand")
    if "160" in heads:
        raise SystemExit("a Section 160 exists already")
    t = t.replace(POINTER_OLD, POINTER_NEW)
    t = t.rstrip("\n") + "\n" + SECTION
    if crlf:
        t = t.replace("\n", "\r\n")
    PLAN.write_bytes(t.encode("utf-8"))
    print("edited", PLAN.name)


if __name__ == "__main__":
    main()
