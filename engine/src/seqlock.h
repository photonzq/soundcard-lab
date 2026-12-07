// Sequence count for records that change in several fields at once, with one writer and any number of readers
// (framework plan, Eq. 8). The writer never waits; a reader copies again if its copy overlapped an update.
//
// The copy of the fields races with the writer by design, as in every seqlock; the sequence count tells the reader
// whether to keep it. ThreadSanitizer reports such copies, and the check runner accepts that.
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
