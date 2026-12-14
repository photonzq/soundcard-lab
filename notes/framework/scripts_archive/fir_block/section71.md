## 71. The FIR filters run over blocks, 32 outputs per pass with fused multiply-adds

The streaming generator sources (noise, sweeps, the pass-through) and the input filter run their FIR for every output
frame, so its cost is paid continuously on the render and capture threads. Plan Section 64 gave both filters a vector
dot product, one output at a time; the benchmark of performance_review.md ("The FIR filters' arithmetic, and further
ways to speed it up") then measured that computing many outputs per pass, each tap loaded once for all of them, is the
largest gain, and that fused multiply-add (FMA) pays inside that kernel and nowhere else. The user asked for it to be
built in both filters. This section describes the kernel (71.1), how the filters hand it blocks (71.2), why the values
do not depend on how the frames are cut (71.3), the gain in the engine's own timing on two computers (71.4), and the
checks (71.5).

### 71.1 The kernel

`vk_fir_block` in `engine/src/vector_kernels.cpp` computes a block of outputs

$$
y_j = \sum_{k=0}^{L-1} h_k\, x_{j-k}, \qquad j = 0, \dots, n-1, \tag{258}
$$

from a buffer that holds the $L - 1$ inputs before the block's first. A pass holds a group of consecutive outputs in
the lanes of eight accumulators, broadcasts one tap at a time and multiplies it into all of them: 32 outputs per pass
with AVX (eight accumulators of four doubles), 16 with SSE2 and with NEON (eight of two). Per tap a pass loads one
broadcast value and eight vectors of the signal for eight vector multiply-adds,

$$
\frac{\text{loads}}{\text{multiply-add}} = \frac{1 + 8}{8} = 1.125, \tag{259}
$$

where the dot product needs 2 (a tap vector and a signal vector), and its eight accumulators do not wait on each
other. The outputs past the last whole group take groups of four (AVX) or two (SSE2, NEON) and then one at a time.
The kind is chosen once at run time, as the other kernels are: AVX with FMA where the processor has both (the FMA3
instructions and the system's saving of the 32-byte registers, `have_fma`), AVX, then SSE2 on x86-64; NEON, whose
fused multiply-add every 64-bit ARM processor has; and the plain loop elsewhere. On the development laptop (Intel Core
i7-1185G7) it is AVX with FMA.

### 71.2 Both filters hand the kernel blocks

The render loop already works source by source over a block of frames. For a source with a streaming filter it now
collects the source's values for up to `kGfBlock` = 256 frames and filters them with `gf_stream_block`, then adds them to
the output channels; the stream source does the same with each frame's weights of the channels it fades between. The
capture thread's `write_range` now runs each channel over pieces of up to `kFilterBlock` = 256 frames: the frames'
samples of that channel into a buffer, the sections frame by frame, the FIR over the piece, and the outputs back into
the filtered ring. The sections stay a recursion, one frame after another.

Each filter keeps its FIR's inputs in a linear buffer, oldest first, with room after them: `kGfHistoryRoom` = 8192
frames for a generator stream (at most 1023 taps) and `kFilterHistoryRoom` = 4096 for an input channel (at most 255
taps). Only when a block would pass the buffer's end do the newest $L - 1$ inputs move to its start, once in at least
that many frames; for $L = 1023$ that moves $1022 \times 8\ \mathrm{B} \approx 8\ \mathrm{KiB}$ once in 8192 frames,
about 1 byte per frame. Before, each filter kept a doubled ring (each input written twice so that the newest $L$ were
contiguous). A cross-fade between two streaming filters runs the old one over the frames inside the fade only, and
the free response after a source's end is shaped frame by frame as before, so `gf_stream_block` gives exactly what the
per-frame formula of Section 31 gives (71.5).

No output waits for a later input, so the latency is unchanged: the render loop and the capture thread already hold
the whole block when they filter it.

### 71.3 The values do not depend on how the frames are cut

Every output adds its terms in tap order, $k = 0$ first, in every kind and in every part of a block (the whole groups,
the narrower groups and the last outputs one at a time). The kinds without FMA (the plain loop, SSE2, AVX) therefore
give the plain loop's values exactly, bit for bit; the kinds with it (AVX with FMA, NEON) all give the chain of fused
multiply-adds in tap order, the last outputs computed with the scalar fused multiply-add, so that the same input gives
the same output however it is cut into blocks and wherever an output falls in a block. A processor with FMA and one
without differ by rounding alone: FMA rounds once per term instead of twice. The vector dot product of Section 64 had
summed in another order (two partial sums per vector lane), so the filters' outputs now differ from Section 64's by
rounding, at the level of $10^{-16}$ of the sum of the terms' magnitudes. Outside MSVC, `gen_filter.cpp` and the two
check programs are compiled without contraction into fused multiply-adds (`-ffp-contract=off`, as `vector_kernels.cpp`
already was), so that the arithmetic is as written with every compiler.

### 71.4 The gain in the engine's own timing

TIMING_TABLE

### 71.5 The checks

CHECKS_TABLE

On the Linux test computer (Intel Core i7-7567U, GCC 13.3, Release) the engine and its diagnostics build without a
warning, with the AVX-with-FMA functions compiled under GCC's `target("avx,fma")` attribute as the AVX ones are under
`target("avx")`, and every check of Table 141 that runs without a sound card passes there as on the laptop: the
same 3744 exact cases with AVX with FMA chosen, no differing frame in the block checks, and the largest error of
$1.5 \times 10^{-8}$ in the uneven packets.
