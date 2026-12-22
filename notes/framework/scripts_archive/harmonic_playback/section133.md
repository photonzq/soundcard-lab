## 133. The harmonic playback outruns its frame below 56 Hz at 192 kHz: the measurements and the cases for a fix

The performance review found, beside its claim C14, that the generator's harmonic playback cannot keep up at 192 kHz
on the Linux test computer when a wave needs more than about 1550 harmonics a frame, while its cap allows 2047
(performance_review.md, C14). The user asked to fix it. This section measures where the time goes, sets out the cases,
and leaves the choice to the user; nothing in it is built yet.

### 133.1 One source at the cap needs more than a frame, and the cap holds per source

A filtered wave, an angle-modulated wave, an amplitude-modulated wave with a known band and a cycle table all play by
`harmonic_value` (`engine/src/generator.cpp`), which sums the harmonics below $0.45 f_s$ at the frequency of the moment,
at most `kMaxCycleHarmonics` = 2047 of them. A wave of fundamental $f_0$ plays
$K = \min(\lfloor 0.45 f_s / f_0 \rfloor, 2047)$ harmonics: 1728 at 50 Hz and 192 kHz, and the full 2047 below
$86\,400 / 2047 = 42.2$ Hz. The render thread has one frame's time for all it plays, $1/f_s$, 5.21 µs at 192 kHz, so
with a harmonic taking $t_h$ it can play at most

$$
H = \frac{1}{f_s\, t_h}
\tag{513}
$$

harmonics a frame before anything else it renders. The cap of 2047 holds for each source and frame, and up to eight
generator rows may each play such a source, so it does not bound the frame. When the frame's work exceeds the frame,
the output runs out and the engine logs the frames skipped as an underrun ("output: N frames skipped"), without naming
the generator as the cause.

### 133.2 The sum is one chain of dependent steps, and interleaved chains run 2.7 times faster

`harmonic_value` sums $\mathrm{Re}\sum_{k=1}^{K} C_k z^k$, with $C_k$ the harmonics' complex amplitudes and
$z = e^{i 2\pi \phi}$ at the phase $\phi$, by Horner's rule: each step multiplies the running sum by $z$ and adds the
next $C_k$, so it waits for the step before. The engine is built for the processors' common base (SSE2, no fused
multiply-add), so a step is a multiplication, a subtraction and an addition in a row; at about four cycles each that is
about 12 cycles, 3.4 ns at the test computer's 3.5 GHz, which accounts for the time the review measured. Splitting the
harmonics by their number modulo $M$ gives $M$ chains that do not wait for each other,

$$
\sum_{k=1}^{K} C_k z^k = \sum_{r=1}^{M} z^r \sum_{j \ge 0} C_{r + jM} \left(z^M\right)^j ,
\tag{514}
$$

each inner sum by Horner's rule in $w = z^M$, so that the processor works on the $M$ chains at once.
`scripts_archive/harmonic_playback/harmonic_bench.cpp` times both on the Linux test computer (Intel Core i7-7567U),
built as the engine is, with g++ 13.3 and `-O3`, and also with AVX2 and fused multiply-add, for $K$ = 864, 1728 and
2047 over 192 000 frames (Table 331, Figure 398). One chain takes 3.30 to 3.38 ns a harmonic, the review's figure; four
chains take 1.22 to 1.26 ns, 2.7 times less, and eight are slower than four, since SSE2's sixteen registers no longer
hold eight chains. The difference from a long double reference stays at 2 to 4 parts in $10^{15}$ of the sum of the
amplitudes for every method, so the interleaving changes the waveform only in the last bits. With AVX2 and fused
multiply-add four chains take 0.95 ns, 1.29 times less again, but fused multiply-add rounds differently, so the played
waveform would then differ in its last bits from one processor to another.

*Table 331. The time a harmonic takes in the harmonic playback's sum, by method, on the Linux test computer, and the
harmonics a frame at 192 kHz that Eq. 513 allows from it.*

| Method | Built for | $K$ = 864 (ns) | $K$ = 1728 (ns) | $K$ = 2047 (ns) | Harmonics a frame at 192 kHz | Largest difference from the reference |
|---|---|---|---|---|---|---|
| One chain, as built | SSE2 | 3.363 | 3.304 | 3.384 | 1555 | $3.6 \times 10^{-15}$ |
| Two chains | SSE2 | 1.738 | 1.801 | 1.714 | 2974 | $3.9 \times 10^{-15}$ |
| Four chains | SSE2 | 1.259 | 1.223 | 1.220 | 4221 | $3.9 \times 10^{-15}$ |
| Eight chains | SSE2 | 1.447 | 1.420 | 1.473 | 3600 | $3.9 \times 10^{-15}$ |
| One chain | AVX2 and FMA | 3.292 | 3.244 | 3.251 | 1597 | $3.6 \times 10^{-15}$ |
| Four chains | AVX2 and FMA | 0.956 | 0.957 | 0.953 | 5452 | $3.9 \times 10^{-15}$ |

![Figure 398](figures/framework_harmonic_budget.png)

*Figure 398. The harmonics a frame the render thread could play at 192 kHz on the Linux test computer by Eq. 513, for
one Horner chain as built and for two, four and eight interleaved chains, built as the engine is and with AVX2 and
fused multiply-add, beside what one 50 Hz wave, one source at the cap and two sources at the cap ask for.*

### 133.3 The cases for a fix

The cases can be combined.

- **A. Four interleaved chains (Eq. 514).** The sum runs 2.7 times faster on every processor, the band-limit and the
  cap stay as they are, and the waveform changes only in its last bits, the same on every computer. One source at the
  cap then takes 2.5 µs of the 5.21 µs frame at 192 kHz on the test computer, and two take 5.0 µs, about the whole
  frame. The checks that compare played frames bit for bit would be given the new frames as their reference.
- **B. A budget for the frame across the sources.** The harmonics all the sources play in a frame are kept below a
  total, the highest of each source dropped in proportion when they would exceed it. It holds the frame on any
  computer whatever the number of sources, but a source then plays fewer harmonics, and is band-limited lower, when
  others play too. The total would be a fixed number per second, so that the waveform does not depend on the computer.
- **C. A cap per second instead of per frame.** The review's case: $K f_s \le 2047 \times 96\,000$, 1023 harmonics at
  192 kHz, so that a 50 Hz wave stops at 51 kHz instead of 86 kHz, still above the audio band but no longer
  band-limited at $0.45 f_s$. With A it is no longer needed for one source.
- **D. A cap from a cost measured when the engine starts.** It fits each computer, but the played waveform then depends
  on the computer.
- **E. A log line naming the generator.** The render thread times its rendering of each block and, when it takes longer
  than the block lasts, logs the time with the harmonics a frame and the sources that played them, as the engine
  logs its other stalls (a stalled render thread, an ASIO callback, the zoom's feed). It fixes nothing by itself but
  tells the user what an underrun came from.
- **F. AVX2 and fused multiply-add on the processors that have them.** A further 1.29 times with four chains, at the
  cost of a build that chooses its code at run time and of a waveform whose last bits depend on the processor.

A suggestion, for the user's decision: A and E now, which make one source at the cap fit at 192 kHz with half the frame
to spare and name the cause when the frame is still exceeded; B later, if several sources at the cap at 192 kHz turn
out to be needed.
