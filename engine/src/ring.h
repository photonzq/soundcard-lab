// Ring of interleaved frames with 64-bit absolute frame counts, on memory supplied by the caller (normally the stream
// mapping of shm_layout.h, so that other processes can read it).
//
// Framework plan (notes/framework/framework_plan.md):
//  - Section 4: the write count is the index of the next frame, and the capture thread keeps it equal to the device's
//    index. While the lossless reader (the recorder) holds the writer back, a packet that does not fit is refused,
//    never waited for and never overwritten. Without a hold, the ring overwrites its oldest frames.
//  - Section 5, Eq. (7): readers that the writer does not wait for copy a range, load the write count again, and keep
//    only the frames that cannot have been overwritten during the copy. largest_write is K, the most frames the writer
//    publishes at once; the writer must never publish more than K frames in one step.
//  - Counts are published with release ordering and loaded with acquire ordering. Nothing here allocates.
#pragma once

#include <atomic>
#include <cstdint>
#include <cstring>

#include "sample.h"

static_assert(std::atomic<uint64_t>::is_always_lock_free, "64-bit frame counts must be lock-free");
static_assert(std::atomic<uint32_t>::is_always_lock_free, "32-bit flags must be lock-free");

// The counts of a ring, each on its own cache line. They live in the stream mapping.
struct RingCounts {
    alignas(64) std::atomic<uint64_t> write_count;  // written by the capture thread only
    alignas(64) std::atomic<uint64_t> read_count;   // written by the lossless reader, or set by the writer at a hold
    std::atomic<uint32_t> hold;                     // 1 while the lossless reader holds the writer back
    uint32_t reserved;
};

// A process-local view of a ring.
struct Ring {
    RingCounts* counts;
    sample_t* data;     // capacity * channels samples
    uint64_t capacity;  // frames, a power of two
    uint64_t mask;      // capacity - 1
    uint32_t channels;
    uint32_t reserved;
};

inline bool is_pow2(uint64_t x) { return x != 0 && (x & (x - 1)) == 0; }

// Make a view. Fails unless capacity is a power of two and channels is not zero.
inline bool ring_view(Ring* r, RingCounts* counts, sample_t* data, uint64_t capacity, uint32_t channels) {
    if (!is_pow2(capacity) || channels == 0 || counts == nullptr || data == nullptr) return false;
    r->counts = counts;
    r->data = data;
    r->capacity = capacity;
    r->mask = capacity - 1;
    r->channels = channels;
    r->reserved = 0;
    return true;
}

// Writer, before any reader exists: start counting at `start` (normally 0), with no hold.
inline void ring_reset(Ring* r, uint64_t start) {
    r->counts->write_count.store(start, std::memory_order_relaxed);
    r->counts->read_count.store(start, std::memory_order_relaxed);
    r->counts->hold.store(0, std::memory_order_release);
}

// ---- writer -----------------------------------------------------------------------------------------------------

inline uint64_t ring_write_count(const Ring* r) { return r->counts->write_count.load(std::memory_order_relaxed); }

// Frames the writer may write now without overwriting frames the lossless reader still holds.
inline uint64_t ring_space(const Ring* r) {
    if (r->counts->hold.load(std::memory_order_acquire) == 0) return r->capacity;
    uint64_t w = r->counts->write_count.load(std::memory_order_relaxed);
    uint64_t rd = r->counts->read_count.load(std::memory_order_acquire);
    return r->capacity - (w - rd);
}

// Address of the frame with the given index, and the number of frames from it to the end of the storage.
inline sample_t* ring_frame(const Ring* r, uint64_t index) { return r->data + (index & r->mask) * r->channels; }
inline uint64_t ring_contiguous(const Ring* r, uint64_t index) { return r->capacity - (index & r->mask); }

// Make the frames below new_write_count visible to readers.
inline void ring_publish(Ring* r, uint64_t new_write_count) {
    r->counts->write_count.store(new_write_count, std::memory_order_release);
}

// Copy n frames in and publish them, or refuse (return false, write nothing) if they do not fit.
inline bool ring_write(Ring* r, const sample_t* frames, uint64_t n) {
    if (n > ring_space(r)) return false;
    uint64_t w = ring_write_count(r);
    uint64_t first = n < ring_contiguous(r, w) ? n : ring_contiguous(r, w);
    std::memcpy(ring_frame(r, w), frames, static_cast<size_t>(first * r->channels) * sizeof(sample_t));
    if (n > first)
        std::memcpy(r->data, frames + first * r->channels,
                    static_cast<size_t>((n - first) * r->channels) * sizeof(sample_t));
    ring_publish(r, w + n);
    return true;
}

// Append n zero frames and publish them, or refuse if they do not fit.
inline bool ring_write_zeros(Ring* r, uint64_t n) {
    if (n > ring_space(r)) return false;
    uint64_t w = ring_write_count(r);
    uint64_t first = n < ring_contiguous(r, w) ? n : ring_contiguous(r, w);
    std::memset(ring_frame(r, w), 0, static_cast<size_t>(first * r->channels) * sizeof(sample_t));
    if (n > first) std::memset(r->data, 0, static_cast<size_t>((n - first) * r->channels) * sizeof(sample_t));
    ring_publish(r, w + n);
    return true;
}

// Writer thread, between packets: let the lossless reader hold the writer back from `from_index` on. The index must
// still be in the ring (from_index + capacity >= write count).
inline bool ring_hold_from(Ring* r, uint64_t from_index) {
    uint64_t w = ring_write_count(r);
    if (from_index > w || w - from_index > r->capacity) return false;
    r->counts->read_count.store(from_index, std::memory_order_relaxed);
    r->counts->hold.store(1, std::memory_order_release);
    return true;
}

// ---- lossless reader --------------------------------------------------------------------------------------------

inline uint64_t ring_available(const Ring* r) {
    return r->counts->write_count.load(std::memory_order_acquire) -
           r->counts->read_count.load(std::memory_order_relaxed);
}

inline uint64_t ring_read_index(const Ring* r) { return r->counts->read_count.load(std::memory_order_relaxed); }

// Copy up to max_frames frames out, return how many, and give their slots back to the writer.
inline uint64_t ring_read(Ring* r, sample_t* out, uint64_t max_frames) {
    uint64_t avail = ring_available(r);
    uint64_t n = max_frames < avail ? max_frames : avail;
    if (n == 0) return 0;
    uint64_t rd = ring_read_index(r);
    uint64_t first = n < ring_contiguous(r, rd) ? n : ring_contiguous(r, rd);
    std::memcpy(out, ring_frame(r, rd), static_cast<size_t>(first * r->channels) * sizeof(sample_t));
    if (n > first)
        std::memcpy(out + first * r->channels, r->data,
                    static_cast<size_t>((n - first) * r->channels) * sizeof(sample_t));
    r->counts->read_count.store(rd + n, std::memory_order_release);
    return n;
}

// The lossless reader is done: the writer may overwrite again.
inline void ring_release_hold(Ring* r) { r->counts->hold.store(0, std::memory_order_release); }

// ---- readers the writer does not wait for (Eq. 7) -----------------------------------------------------------------

struct LossyCopy {
    uint64_t first_index;  // index of the first valid frame, now at out[0]
    uint64_t frames;       // valid frames copied
    uint64_t missed;       // frames from `from` that were no longer in the ring
    uint64_t write_count;  // the write count seen before the copy
};

// Oldest frame that is certainly intact while the write count is w: the writer may already be writing up to K frames
// beyond w, which overwrites the frames below w + K - capacity.
inline uint64_t ring_oldest_intact(const Ring* r, uint64_t w, uint64_t largest_write) {
    return (w + largest_write > r->capacity) ? w + largest_write - r->capacity : 0;
}

// Copy the frames from index `from` on, at most max_frames, into out; keep only those valid after the copy.
inline LossyCopy ring_copy_lossy(const Ring* r, uint64_t from, uint64_t max_frames, uint64_t largest_write,
                                 sample_t* out) {
    LossyCopy res = {0, 0, 0, 0};
    uint64_t w1 = r->counts->write_count.load(std::memory_order_acquire);
    res.write_count = w1;
    uint64_t s = from;
    uint64_t oldest1 = ring_oldest_intact(r, w1, largest_write);
    if (s < oldest1) s = oldest1;
    if (s > w1) s = w1;
    uint64_t end = (w1 - s > max_frames) ? s + max_frames : w1;
    uint64_t n = end - s;
    if (n > 0) {
        uint64_t first = n < ring_contiguous(r, s) ? n : ring_contiguous(r, s);
        std::memcpy(out, ring_frame(r, s), static_cast<size_t>(first * r->channels) * sizeof(sample_t));
        if (n > first)
            std::memcpy(out + first * r->channels, r->data,
                        static_cast<size_t>((n - first) * r->channels) * sizeof(sample_t));
    }
    // The copy above may race with the writer by design; the second load decides which part to keep. The fence keeps
    // the copy's loads before the second load of the count.
    std::atomic_thread_fence(std::memory_order_acquire);
    uint64_t w2 = r->counts->write_count.load(std::memory_order_relaxed);
    uint64_t valid = s;
    uint64_t oldest2 = ring_oldest_intact(r, w2, largest_write);
    if (valid < oldest2) valid = oldest2;
    if (valid > end) valid = end;
    if (valid > s)
        std::memmove(out, out + (valid - s) * r->channels,
                     static_cast<size_t>((end - valid) * r->channels) * sizeof(sample_t));
    res.first_index = valid;
    res.frames = end - valid;
    res.missed = valid > from ? valid - from : 0;
    return res;
}
