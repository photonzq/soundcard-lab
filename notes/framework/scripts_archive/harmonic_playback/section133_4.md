### 133.4 As built, the sum runs four to six times faster, the sources share a budget, and a slow block is named

The user chose cases A, B, E and F: four interleaved chains, a budget across the sources of 2047 harmonics a frame at
192 kHz, a console line naming the generator, and the AVX2 and fused multiply-add copy on the processors that have it,
the precision lost there being of no importance to the user (Figure 399).

- **The sum.** `engine/src/harmonic_sum.cpp` holds the four chains of Eq. 514 in portable code, and
  `harmonic_sum_avx2.cpp` the same with the four chains side by side in one 256-bit register, each group of four
  harmonics loaded and sorted into the chains at once, and fused multiply-add. The second is built only for x86-64,
  with AVX2 and FMA, and includes nothing the rest of the engine shares, so that no code built for AVX2 reaches a
  processor without it; `harmonic_sum.cpp` chooses it once at start when the processor has both and the system saves
  their registers. `harmonic_value` calls the chosen copy, and its fade weights now hold up to 2047, so that a lowered
  band never falls back to a cosine per harmonic and frame. The engine says which copy it uses when it starts
  ("harmonic playback: four chains, AVX2 and FMA").
- **The budget.** All the sources together play at most `kHarmonicsPerSecond` = $2047 \times 192\,000$ harmonics a
  second: 2047 a frame at 192 kHz, 4094 at 96 kHz and 8188 at 48 kHz. At each block `gen_render` counts each harmonic
  source's $K_s$ as `harmonic_value` will play it, at a modulated row's highest frequency and with its sidebands' room.
  When their sum exceeds the budget $B = 2047 \times 192\,000 / f_s$ a frame, each source plays its share

  $$
  K_s' = \max\left(1, \left\lfloor K_s \frac{B}{\sum_q K_q} \right\rfloor\right) ,
  \tag{515}
  $$

  its band lowered through the cut that amplitude modulation uses (Section 129), so that its top harmonics are faded as
  at 0.45 $f_s$. A source that starts or stops moves the others' shares at the next block, in one step.
- **The console line.** The render thread times each block it renders. A block that took longer than it lasts is
  counted, the longest kept with its harmonics a frame, and the engine's main loop says so at most once a second:
  "generator: N block(s) took longer to render than they last (the longest X % of its block, H harmonics a frame)".

Table 332 and Figure 400 give the render thread's time through `gen_render` itself, before the fix and as built, on
the Linux test computer, which takes the AVX2 and FMA copy (`scripts_archive/harmonic_playback/render_bench.cpp`,
HEAD's engine library against the changed one, both built by cmake alone). One square at 30 Hz, 2047 harmonics a frame,
took 130 % of real time before and takes 21 % now, 6.2 times less; two such squares took 261 % and, sharing 2046
harmonics by the budget, take 47 %. The time a harmonic takes fell from 3.3 ns to 0.53 to 0.82 ns, less than the 0.95 ns
of Table 331's scalar code built for AVX2, since the copy as built loads and sorts four harmonics at once. With the
budget's lowered bands more of a source's harmonics are faded, and the faded ones are gathered one by one, which is why
the two sources take 1.2 ns a harmonic; that part could be loaded four at a time too, if it is ever needed. The
portable copy was not timed inside the engine, since the test computer takes the other; Table 331 gives it 1.22 ns.

*Table 332. The render thread's time for 2 s of output at 192 kHz through `gen_render`, before the fix and as built, on
the Linux test computer (Intel Core i7-7567U, the AVX2 and FMA copy), the best of two rounds.*

| Sources | Harmonics a frame, before / as built | Before (s) | As built (s) | Share of real time, before / as built | Time a harmonic, before / as built |
|---|---|---|---|---|---|
| One square at 100 Hz | 864 / 864 | 1.101 | 0.273 | 55 % / 14 % | 3.32 / 0.82 ns |
| One square at 30 Hz | 2047 / 2047 | 2.603 | 0.418 | 130 % / 21 % | 3.31 / 0.53 ns |
| Two squares at 30 Hz | 4094 / 2046 | 5.218 | 0.944 | 261 % / 47 % | 3.32 / 1.20 ns |

![Figure 399](figures/framework_harmonic_fix_flow.png)

*Figure 399. The harmonic playback as built: the budget lowers the sources' bands at each block when together they
would play more than it, the sum runs by four chains with the AVX2 and FMA copy where the processor has it, and the
render thread times each block, which the console names when it is slow.*

![Figure 400](figures/framework_harmonic_render.png)

*Figure 400. The render thread's time for the harmonic playback at 192 kHz as a share of real time, before the fix and
as built (Table 332); above 100 % the thread no longer keeps up.*

The checks are `dsp_checks`' eight new ones: the portable copy and the copy in use against a long double sum of the
same harmonics, for 1 to 2047 harmonics with and without fade weights, within $10^{-13}$ of the sum of $|C_k|$ (the
largest differences were $6.9 \times 10^{-15}$, and the two copies $7.2 \times 10^{-17}$ apart); and the budget, one
30 Hz source at 192 kHz playing its 2047 unchanged, two sharing 2046 with their bands lowered, and two at 48 kHz playing
720 each in full. The checks that compare the played frames with references, among them the harmonic playback's
$-139$ dB and alias checks and `mod_checks`, pass unchanged. The whole build ran on the Linux computer with
`build.sh --run-checks`, from an export of commit f085562f with the ten changed and new files laid over it, in a
scratch home folder (`scripts_archive/harmonic_playback/linux_fix_run.sh`): 0 warnings, and its 11 engine diagnostics,
41 gateway check programs and 30 page checks all passed. On Windows, where the AVX2 and FMA copy is in use as well,
`dsp_checks` (966) and `mod_checks` passed.
