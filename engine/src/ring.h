// Single-producer, single-consumer ring of interleaved samples with 64-bit absolute frame counts.
//
// Design (notes/Soundcard_measurement_apps_survey.md, Section 13.13):
//  - The write count is the number of frames since the stream started, so the index of a sample is the count at which
//    it was written. The capture thread keeps it equal to the device position: a gap reported by the device is filled
//    with zero frames (ring_write_zeros) before the next packet is written.
//  - The capture thread never waits and never overwrites unread frames: if a packet does not fit, ring_write refuses it
//    and the caller records the loss. The next packet's device position then shows the gap, which is zero-filled as
//    soon as the reader has made room, so the count catches up with the device index again.
//  - Counts are published with release ordering and read with acquire ordering.
//  - Storage is allocated once, at initialisation; no call after that allocates.
#pragma once

#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstring>
#include <vector>

static_assert(std::atomic<uint64_t>::is_always_lock_free, "64-bit frame counts must be lock-free");

#ifdef _MSC_VER
#pragma warning(push)
#pragma warning(disable : 4324)  // padding from alignas is intended: the two counts sit on separate cache lines
#endif
struct SampleRing {
    std::vector<float> data;  // capacity * channels samples, interleaved
    uint64_t capacity = 0;    // frames; a power of two
    uint64_t mask = 0;        // capacity - 1
    uint32_t channels = 0;
    alignas(64) std::atomic<uint64_t> write_count{0};  // written by the capture thread only
    alignas(64) std::atomic<uint64_t> read_count{0};   // written by the lossless reader only
};
#ifdef _MSC_VER
#pragma warning(pop)
#endif

// Prepare the ring. capacity_frames must be a power of two. start is the index of the first frame (normally 0; the
// checks start near 2^32 to exercise counts above 32 bits).
inline bool ring_init(SampleRing* r, uint64_t capacity_frames, uint32_t channels, uint64_t start = 0) {
    if (capacity_frames == 0 || (capacity_frames & (capacity_frames - 1)) != 0 || channels == 0) return false;
    r->capacity = capacity_frames;
    r->mask = capacity_frames - 1;
    r->channels = channels;
    r->data.assign(static_cast<size_t>(capacity_frames * channels), 0.0f);
    r->write_count.store(start, std::memory_order_relaxed);
    r->read_count.store(start, std::memory_order_relaxed);
    return true;
}

// Writer: room left before unread frames would be overwritten.
inline uint64_t ring_free(const SampleRing* r) {
    uint64_t w = r->write_count.load(std::memory_order_relaxed);
    uint64_t rd = r->read_count.load(std::memory_order_acquire);
    return r->capacity - (w - rd);
}

// Writer: copy n_frames interleaved frames in, or refuse (return false, write nothing) if they do not fit.
inline bool ring_write(SampleRing* r, const float* frames, uint64_t n_frames) {
    if (n_frames > ring_free(r)) return false;
    uint64_t w = r->write_count.load(std::memory_order_relaxed);
    uint64_t slot = w & r->mask;
    uint64_t first = std::min(n_frames, r->capacity - slot);
    std::memcpy(&r->data[slot * r->channels], frames, static_cast<size_t>(first * r->channels) * sizeof(float));
    if (n_frames > first)
        std::memcpy(&r->data[0], frames + first * r->channels,
                    static_cast<size_t>((n_frames - first) * r->channels) * sizeof(float));
    r->write_count.store(w + n_frames, std::memory_order_release);
    return true;
}

// Writer: append n_frames zero frames (to fill a gap reported by the device), or refuse if they do not fit.
inline bool ring_write_zeros(SampleRing* r, uint64_t n_frames) {
    if (n_frames > ring_free(r)) return false;
    uint64_t w = r->write_count.load(std::memory_order_relaxed);
    uint64_t slot = w & r->mask;
    uint64_t first = std::min(n_frames, r->capacity - slot);
    std::memset(&r->data[slot * r->channels], 0, static_cast<size_t>(first * r->channels) * sizeof(float));
    if (n_frames > first)
        std::memset(&r->data[0], 0, static_cast<size_t>((n_frames - first) * r->channels) * sizeof(float));
    r->write_count.store(w + n_frames, std::memory_order_release);
    return true;
}

// Reader: frames that can be read now.
inline uint64_t ring_available(const SampleRing* r) {
    return r->write_count.load(std::memory_order_acquire) - r->read_count.load(std::memory_order_relaxed);
}

// Reader: index of the next frame to read.
inline uint64_t ring_read_index(const SampleRing* r) { return r->read_count.load(std::memory_order_relaxed); }

// Reader: copy up to max_frames frames out, return how many were copied, and release their slots to the writer.
inline uint64_t ring_read(SampleRing* r, float* out, uint64_t max_frames) {
    uint64_t n = std::min(max_frames, ring_available(r));
    if (n == 0) return 0;
    uint64_t rd = r->read_count.load(std::memory_order_relaxed);
    uint64_t slot = rd & r->mask;
    uint64_t first = std::min(n, r->capacity - slot);
    std::memcpy(out, &r->data[slot * r->channels], static_cast<size_t>(first * r->channels) * sizeof(float));
    if (n > first)
        std::memcpy(out + first * r->channels, &r->data[0],
                    static_cast<size_t>((n - first) * r->channels) * sizeof(float));
    r->read_count.store(rd + n, std::memory_order_release);
    return n;
}
