// Sequence count for records that change in several fields at once, with one writer and any number of readers
// (framework plan, Eq. 8). The writer never waits; a reader copies again if its copy overlapped an update.
//
// The protocol is the seqlock of H.-J. Boehm, "Can seqlocks get along with programming language memory models?",
// Proceedings of the 2012 ACM SIGPLAN Workshop on Memory Systems Performance and Correctness (MSPC '12), pp. 12-20,
// 2012, https://doi.org/10.1145/2247684.2247688 (read in the authors' version, whose pages are cited). The reader is
// his Figure 6 (p. 5), the "seqlock reader with acquire fence": load the count with acquire, copy the fields, an
// acquire fence, load the count again with relaxed order, and keep the copy only if both loads saw the same even count
// (seq_read_begin and seq_read_valid below). The writer is the Linux kernel's seqcount writer (Linux v6.12,
// include/linux/seqlock.h, GPL-2.0: do_raw_write_seqcount_begin, lines 405-410, increments the count and then issues
// smp_wmb(); do_raw_write_seqcount_end, lines 426-431, issues smp_wmb() and then increments it), with a release fence
// and a release store in place of the two smp_wmb(); the kernel's reader likewise loads the count with acquire
// (__seqprop_sequence, lines 209-212) and, after the copy, issues smp_rmb() before comparing (do_read_seqcount_retry,
// lines 385-389). Unlike the kernel's read_seqcount_begin, which waits while the count is odd, seq_read_begin returns
// an odd count at once and seq_read_valid then refuses the copy, so that a reader never spins inside these functions.
// The 64-bit count does not wrap in practice: at 10^9 updates a second, 2^63 updates take 9.2e9 s, 292 years.
//
// The copy of the fields races with the writer by design, as in every seqlock; the sequence count tells the reader
// whether to keep it. ThreadSanitizer reports such copies, and the check runner accepts that. Formally the race is
// undefined behaviour: the fields are copied with plain loads while the writer may store to them, and the C++
// standard makes any data race between two conflicting accesses, at least one of them not atomic, undefined (C++20
// draft N4861, [intro.races] paragraph 21). Boehm's Figure 6 avoids it by reading the fields as relaxed atomics,
// which also gives the reader's acquire fence an atomic read through which it synchronizes with the writer (N4861,
// [atomics.fences] paragraph 2); his Figure 1 (p. 2) is the version with plain loads, which his Section 2 (p. 2)
// shows to be incorrect under that rule. Here a torn copy is always refused by the count, and the copied fields are
// plain so that they can be copied whole; making them relaxed atomics would remove the formal race at the cost of a
// field-by-field copy.
#pragma once

#include <atomic>
#include <cstdint>

// Writer: before changing the fields (the count becomes odd).
inline void seq_write_begin(std::atomic<uint64_t>* seq) {
    uint64_t v = seq->load(std::memory_order_relaxed);
    seq->store(v + 1, std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_release);
}

// Writer: after changing the fields (the count becomes even again).
inline void seq_write_end(std::atomic<uint64_t>* seq) {
    uint64_t v = seq->load(std::memory_order_relaxed);
    seq->store(v + 1, std::memory_order_release);
}

// Reader: load the count before copying.
inline uint64_t seq_read_begin(const std::atomic<uint64_t>* seq) { return seq->load(std::memory_order_acquire); }

// Reader: after copying, true if the copy is consistent (Eq. 8: the count was even and did not change).
inline bool seq_read_valid(const std::atomic<uint64_t>* seq, uint64_t begin) {
    std::atomic_thread_fence(std::memory_order_acquire);
    return (begin & 1) == 0 && seq->load(std::memory_order_relaxed) == begin;
}
