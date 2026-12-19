## 103. The lock-in's statistics kept in blocks instead of two passes over the history

The lock-in's snapshot gives each demodulator's mean and sample deviation over its statistics window ten times a second.
They came from two passes over the window's whole history, up to $2^{20}$ pairs of doubles per demodulator, so their
cost grew with the window and at the longest windows took a large share of the engine's processing thread
(performance_review.md, "Suggested optimizations", claim C18). The user chose to build statistics kept in blocks. This
section weighs four ways of keeping them, one diagram each, and records the one built and what it measured.

### 103.1 Two passes over the history read the whole window at every snapshot

For the $m$ outputs $(x_i, y_i)$ a demodulator holds in its window, the snapshot gives the mean and the sample deviation
of each part, $\bar x = \frac{1}{m}\sum_i x_i$ and $s_x = \big(\frac{1}{m-1}\sum_i (x_i - \bar x)^2\big)^{1/2}$, the
same for $y$. `lockin_stats` (`lockin.cpp`) took them in two passes over the history, the first for the means and the
second for the squared deviations (Figure 288). The history holds the window's outputs at the output rate $f_s/D$,
at most $n_w = \min\big(\mathrm{round}(T_w f_s/D),\ 2^{20}\big)$ of them (`stats_outputs`), for the window $T_w$ and the
decimation $D$, so a snapshot read up to $2 n_w$ pairs of doubles, 32 MiB, per demodulator; `live_lockin_snapshot`
asks for it every $f_s/10$ frames. At the defaults, 100 outputs a second and a window of 30 s, $n_w = 3000$ and the
passes cost little. With one output a frame at 48 kHz, which a short time constant asks for, a window of
$2^{20}/48\,000\ \mathrm{Hz} = 21.8$ s or more holds $n_w = 2^{20}$ outputs, and eight demodulators read
$8 \times 32\ \mathrm{MiB} \times 10\ \mathrm{s^{-1}} = 2.7$ GB/s. On the Linux test machine one snapshot of eight
such demodulators took 21.9 ms (Table 243).

![Figure 288](figures/framework_lockin_stats_twopass.png)

*Figure 288. Two passes over the history at every snapshot, as built before: exact to rounding, but both passes read the
whole history, so the cost grows with the window.*

### 103.2 Running sums are constant in cost but lose the deviation; Welford's removal drifts

Two ways make a snapshot's cost independent of the window and fail on accuracy. Running sums of the outputs and of their
squares, the leaving output subtracted (Figure 289), give the variance as the mean square less the square of the mean,
the "textbook one-pass algorithm" [T. F. Chan, G. H. Golub and R. J. LeVeque, Algorithms for computing the sample
variance: analysis and recommendations, The American Statistician 37(3), 242–247, 1983,
doi:10.1080/00031305.1983.10483115, Eq. (1.2), p. 242]. Its relative error can reach $N\kappa^2 u$ (their Table 1, p.
244), with $u = 2^{-53} = 1.1 \times 10^{-16}$ for doubles and the condition number $\kappa \approx \bar x/s$, the mean
over the deviation (their Eq. 2.2, p. 244). The outputs measured in Section 103.4 had means $2.7 \times 10^4$ to
$2.3 \times 10^5$ times their deviations; at $\kappa = 10^5$ and $N = 2^{20}$ the bound is
$1.05 \times 10^{6} \times 10^{10} \times 1.1 \times 10^{-16} = 1.2$, every digit lost, and the subtractions' rounding
adds up over the millions of outputs a window passes. Welford's update with the leaving output taken out again (Figure
290) is stable for outputs added, but each removal rounds too, the sum of squared deviations can turn slightly negative,
and a full pass over the history is needed now and then to bound the error, so the cost returns in bursts.

![Figure 289](figures/framework_lockin_stats_sums.png)

*Figure 289. Running sums of the outputs and their squares: constant cost, but the deviation cancels when the mean
dwarfs the spread.*

![Figure 290](figures/framework_lockin_stats_welford.png)

*Figure 290. Welford's update with the leaving output removed: limited, the removals' rounding builds up and needs a
full pass now and then.*

### 103.3 Blocks of the ring, each kept by Welford's update on shifted outputs and merged by Chan's rule

The history's ring is cut into blocks of $B$ outputs at fixed positions (Figure 291), as Chan, Golub and LeVeque
recommend for data split into parts: each part's sum of squares on its own, combined by their Eq. (1.5) (Section 4,
p. 247). Each block keeps its count $n$, a shift $d$, the mean $\tilde\mu$ of its outputs less $d$ and their sum of
squared deviations $M$, for X and for Y, seven doubles. The shift is the block's first output: shifting by one of the
data's own values keeps the condition number of the shifted data small, $\tilde\kappa^2 < 1 + n$ at worst and
$E[\tilde\kappa^2] = 2$ for a value drawn from the data (their Eqs. 3.4 and 3.5, p. 246), so the update's error,
$n\tilde\kappa u$ (Table 1, p. 244), no longer grows with the mean. An output written into the ring updates its block
by Welford's rule [B. P. Welford, Note on a method for calculating corrected sums of squares and products,
Technometrics 4(3), 419–420, 1962, doi:10.1080/00401706.1962.10490022; in the form of Chan, Golub and LeVeque,
Eqs. 1.3a and 1.3b, p. 242] on the shifted value $\tilde x = x - d$, for X as for Y:

$$
n' = n + 1, \qquad \delta = \tilde x - \tilde\mu, \qquad \tilde\mu' = \tilde\mu + \frac{\delta}{n'}, \qquad
M' = M + \delta\,(\tilde x - \tilde\mu') .
\tag{415}
$$

Since $\tilde x - \tilde\mu' = \delta\,(n'-1)/n'$, the last term is $\delta^2 (n'-1)/n'$, the increment of their Eq.
(1.3b), and never negative. A block is emptied when the ring's write position enters it, before its first output is
overwritten, so it never has to take an output out: the block holding the write position covers only its outputs written
since, and in a full ring its outputs from the write position on, the oldest still in the window, are summed directly at
the snapshot into a block of their own. A snapshot merges the blocks two at a time by Chan's rule, their Eq. (1.5b), p.
243, from Chan, Golub and LeVeque's earlier report, written with means:

$$
n = n_a + n_b, \qquad \delta = \bar x_b - \bar x_a, \qquad \bar x = \bar x_a + \delta\,\frac{n_b}{n}, \qquad
M = M_a + M_b + \delta^2\,\frac{n_a n_b}{n} ,
\tag{416}
$$

and the deviation is $s = \sqrt{M/(m-1)}$ as before. The merged sums keep the shift of the first block, and each further
block's mean enters in that frame, $\bar x_b - d_a = (d_b - d_a) + \tilde\mu_b$: $d_a$ and $d_b$ are outputs of one
window, within a factor of two of each other when the mean dominates, and the difference of two such doubles is exact,
so $\delta$ never rounds at the mean's scale and nothing cancels. A turn of the phase (Auto phase rotates the history's
outputs) and a new window (which keeps the newest outputs) rebuild the blocks from the history, once per event; every
reset empties them.

![Figure 291](figures/framework_lockin_stats_blocks.png)

*Figure 291. Blocks of the ring, each kept by Welford's update on its outputs less its first and emptied before it is
written again, merged by Chan's rule at a snapshot: built.*

**The block size.** A snapshot of a full window merges $\lceil n_w/B \rceil$ blocks and sums at most $B$ outputs
directly, so its work is

$$
C(B) = \left\lceil \frac{n_w}{B} \right\rceil + B, \qquad \text{least at } B = \sqrt{n_w} ,
\tag{417}
$$

against $2 n_w$ outputs read by two passes. For the largest window, $n_w = 2^{20}$, $B = 2^{10} = 1024$ gives
$C = 1024 + 1024 = 2048$ steps against $2 \times 2^{20} = 2\,097\,152$ reads, 1024 times fewer; the blocks take
$7 \times 8\ \mathrm{bytes} \times 1024 = 56$ KiB beside the history's 16 MiB. At the defaults' $n_w = 3000$ the same
$B$ gives three blocks and at most 1024 outputs, against 6000. `kStatsBlock` in `lockin.h` is 1024. It is a constant of
the arithmetic, not a setting: another value only trades the merges against the direct sum.

**The results move by rounding only, and the blocks are the more accurate where it matters.** The blocks sum in another
order than the two passes did, so the means and the deviations differ from the old ones in their last digits. Plain two
passes in double have the bound $Nu + N^2\kappa^2u^2$ (Table 1, p. 244); for $N = 2^{20}$ and $\kappa = 10^7$ the second
term is $(1.05 \times 10^{6} \times 10^{7} \times 1.1 \times 10^{-16})^2 = 1.3 \times 10^{-6}$, while the shifted blocks
stay near $B\,\tilde\kappa\,u$. Section 103.4 measures both against a compensated reference.

### 103.4 What was built and measured

`lockin.cpp` keeps the blocks in `hblk`, seven doubles a block, allocated with the history: `stats_blocks`,
`blk_add` (Eq. 415 on the outputs less the block's first), `blk_merge` (Eq. 416 in the first block's frame),
`stats_rebuild` and `stats_clear`. The push into the history in `lockin_feed` updates the output's block and empties the
next block when the write position enters it; `lockin_stats` merges the blocks and sums the oldest outputs of the block
being written again; `turn_demod` (Auto phase) and `lockin_set_stats` (a new window) rebuild the blocks, and `choose_D`,
`reset_demod` and the statistics' reset empty them; `kStatsBlock` in `lockin.h` is 1024 (commit 5ac243fe). `dsp_checks`
gains two checks. `check_lockin_stats_blocks` compares the blocks with two passes over the history through the filling
and wrapping of a window of 5000 outputs (four blocks of 1024 and one of 904) at one output per frame, an Auto phase,
a window of 700 outputs (less than one block) and one of 3000, and a restart: all within $3 \times 10^{-15}$ of their
size. `check_lockin_stats_precise` compares them with a compensated (Kahan) two-pass reference for outputs whose mean is
$2.3 \times 10^5$ times their deviation over the window: the deviation within $1.7 \times 10^{-16}$, where plain two
passes come within $6.8 \times 10^{-16}$. On the Linux test machine an export of main and the same with the change were
both built with the release options; with the change, all fourteen of the engine's diagnostic programs and the
gateway's lock-in, lock-in record and main checks passed, with no compiler warning in the engine. The gateway's one
warning, an unused function in `zoom.cpp`, is in both builds.

*Table 243. One snapshot's statistics, `lockin_stats` for every demodulator as `live_lockin_snapshot` asks for them ten
times a second, and the feed of one second of frames with the histories full, before and after the blocks, on the Linux
test machine; the mean of two rounds' medians. From `scripts_archive/opt_triage/opt_bench_lockin.cpp`.*

| Case | Before (ms) | After (ms) | Ratio |
|---|---|---|---|
| Snapshot, eight demodulators of $2^{20}$ outputs | 21.90 | 0.076 | 287 |
| Snapshot, one demodulator of $2^{20}$ outputs | 2.55 | 0.0093 | 274 |
| Snapshot, eight demodulators, the defaults' 3000 outputs | 0.048 | 0.041 | 1.19 |
| Feed of 1 s, eight demodulators at one output a frame | 9.47 | 10.56 | 0.90 |
| Feed of 1 s, eight demodulators at the defaults | 4.56 | 4.53 | 1.01 |

At ten snapshots a second the eight demodulators' statistics took $21.90\ \mathrm{ms} \times 10\ \mathrm{s^{-1}} = 219$
ms a second, 22 % of a core, and now take $0.076\ \mathrm{ms} \times 10\ \mathrm{s^{-1}} = 0.76$ ms a second, 0.08 %
(Figure 292). The blocks' upkeep in the feed adds $10.56 - 9.47 = 1.1$ ms per second of eight demodulators' outputs at
48 kHz, $1.1\ \mathrm{ms} / (8 \times 48\,000) = 2.8$ ns an output, 0.11 % of a core; at the defaults the difference is
within the rounds' spread. In the benchmark's accuracy case, a window of $2^{20}$ outputs whose mean is
$2.7 \times 10^4$ times their deviation, the plain two passes' mean was off by $8.6 \times 10^{-10}$ of the deviation
and their deviation by $4.0 \times 10^{-14}$ of itself, against the compensated reference; the blocks' mean agreed with
it to the last digit printed and their deviation within $4.9 \times 10^{-16}$.

![Figure 292](figures/framework_lockin_stats_bench.png)

*Figure 292. One snapshot's statistics on the Linux test machine before (grey, two passes over the history) and after
(blue, the blocks), for eight demodulators and for one with a window of $2^{20}$ outputs, and for eight with the
defaults' window of 3000; the means of two rounds' medians of Table 243, on a logarithmic axis.*

Built on the user's word (claim C18 of the performance review); nothing is left open.
