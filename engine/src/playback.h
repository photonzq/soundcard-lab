// The playback ring of a streaming source (SRC_STREAM; framework plan, Section 48.2; interfaces.md, Section 12.1):
// frames that a client writes ahead of the output, such as a long WAV file the gateway reads from disk, and that the
// render thread plays at the output's rate, one frame per output frame.
//
// The client creates the mapping (a fresh name for each start), writes the header below, sets the ring's hold so that
// it never overwrites frames the render thread has not read, fills it ahead, and sends CMD_STREAM_OPEN (code 47) with
// the mapping's name; the engine opens it on its command thread and keeps its own view, and CMD_SOURCE_SET with kind
// SRK_STREAM (14) starts a source that reads it. Only the client moves the write count and only the render thread moves
// the read count (ring.h, the lossless reader). The client's controls (play or pause, the gain, end of file, a flush for
// a seek) and the render thread's state are atomics in the header, each written by one side.
//
// Each of the ring's channels (up to 8) plays on its own outputs with its own gain, both in the header, so that the
// client can route and level every channel while it plays (the render thread fades a changed routing and a changed gain
// over one block). The client fills the channels from one file or from several (a two-channel file, or two one-channel
// files played together): they start in the same output frame and share the pause, the seek and the end of file.
//
// A view is never unmapped while a source reads it: `users` counts the sources built on it (the command thread adds
// one when it builds a source, the render thread or the command thread takes it away when the source's memory is
// handed back, gen_commands.cpp), and the engine closes a view only once no source uses it and a newer view has
// replaced it in its slot, or at exit.
#pragma once

#include <atomic>
#include <cstdint>
#include <cstring>

#include "ring.h"
#include "shm.h"

constexpr char kPlaybackMagic[8] = {'S', 'C', 'M', 'P', 'L', 'Y', '0', '1'};
// 2: `eof` carries the number of the flush it was written after (playback_eof_mark; race_audit.md, RACE-1)
constexpr uint32_t kPlaybackVersion = 2;
// Up to 8 channels in one ring, a design choice (framework_plan.md, Section 48.2, Table 92).
constexpr uint32_t kPlaybackMaxChannels = 8;
// The ring's capacity C in frames: the smallest power of two that holds T_r = 4 s at the output's rate, within
// 2^12 <= C <= 2^22 (plan Section 48.2, Eq. 180; playback_capacity_for below, which the gateway calls with
// kRingSeconds = 4.0 in gateway/src/stream_play.cpp). At 48 kHz 4 s are 192 000 frames, so C = 2^18 = 262 144 frames
// (5.46 s), 2 MiB for a stereo ring. The cap 2^22 = 4 194 304 frames holds 4 s up to 4 194 304 / 4 = 1 048 576 Hz,
// so that it binds only above that rate, and the largest ring takes 2^22 x 8 channels x 4 bytes = 128 MiB; the floor
// 2^12 = 4096 frames holds 4 s only below 1024 Hz, so that it binds only there. The plan states both bounds without
// a reason: they are design choices.
constexpr uint64_t kPlaybackMinFrames = uint64_t{1} << 12;
constexpr uint64_t kPlaybackMaxFrames = uint64_t{1} << 22;

// What the client asks for (PlaybackHeader::command).
enum PlaybackCommand : uint32_t { PLAY_RUN = 0, PLAY_PAUSE = 1 };
// What the render thread reports (PlaybackHeader::state).
enum PlaybackState : uint32_t {
    PLAY_WAITING = 0,   // no source plays the ring yet
    PLAY_PLAYING = 1,   // frames are played
    PLAY_PAUSED = 2,    // ramped out on the client's pause, or a flush: the read count stands still
    PLAY_STARVED = 3,   // ramped out because the client had not written enough frames ahead, or waiting for the
                        // first frames after a flush; resumes by itself once there are enough
    PLAY_ENDED = 4,     // the end of the file has been played: the source ends
};

// The header: the fields the client writes once at creation, then the client's controls and the render thread's
// state, each group starting on its own 64-byte boundary (alignas(64)), and the frames after the header at the next
// 64-byte boundary (playback_data_offset; plan Section 48.2, Table 97). 64 bytes is the cache line of the x86-64
// processors (Intel 64 and IA-32 Architectures Software Developer's Manual, order number 325462-093, Vol. 3A,
// Chapter 14, Table 14-1, p. 14-2: a 64-byte line for the L1 data cache of the Core i7, Core 2 and Atom processors),
// so that a line holds the fields of one writer only, and the client's stores and the render thread's stores do not
// pull the same line back and forth between their cores.
struct PlaybackHeader {
    char magic[8];         // kPlaybackMagic
    uint32_t version;      // kPlaybackVersion
    uint32_t channels;     // 1 to kPlaybackMaxChannels interleaved samples per frame
    uint64_t capacity;     // frames, a power of two
    uint32_t sample_rate;  // the rate the client prepared the frames for (Hz), for information
    uint32_t data_offset;  // bytes from the mapping's start to the frames
    // ---- written by the client ----
    alignas(64) std::atomic<uint32_t> command;  // PlaybackCommand
    std::atomic<uint32_t> eof;                  // 0, or playback_eof_mark(flush_request) once the file has been
                                                // read: no frame follows the ones written since that flush
    std::atomic<uint64_t> flush_request;        // raised by one for each flush (a seek)
    std::atomic<uint32_t> gain_bits[kPlaybackMaxChannels];  // each channel's gain as float bits, linear (1: as written)
    std::atomic<uint32_t> out_mask[kPlaybackMaxChannels];   // each channel's outputs (bit c: output c + 1; 0: none)
    // ---- written by the render thread ----
    alignas(64) std::atomic<uint32_t> state;    // PlaybackState
    std::atomic<uint32_t> reserved2;
    std::atomic<uint64_t> flush_done;           // equals flush_request once the ring has been emptied for it
    std::atomic<uint64_t> underruns;            // times the ring ran too low while playing (PLAY_STARVED entered)
    std::atomic<uint64_t> starved_frames;       // output frames played as zeros because no frame was there
    std::atomic<uint64_t> start_index;          // the output index of the first frame played (UINT64_MAX: none yet)
    RingCounts counts;                          // write_count by the client, read_count by the render thread
};

// The end of file, tagged with the flush it belongs to (race_audit.md, RACE-1). The client stores
// playback_eof_mark(its flush_request) once it has written the file's last frame, so a file played without a seek
// stores 1 and an end of file written before a seek carries the old flush's number. The render thread takes the end
// of file only for the last flush it has done: a seek's flush empties the ring, and before the client has seen the
// flush done and cleared `eof`, an untagged flag would read as "end of file, ring empty" and end the playback.
// Zero is no end of file, so an end of file written after the (2^32 - 1)-th seek of one playback would not count.
inline uint32_t playback_eof_mark(uint64_t flush_request) { return 1u + static_cast<uint32_t>(flush_request); }
inline bool playback_eof_holds(uint32_t eof, uint64_t flush_done) {
    return eof != 0 && eof == playback_eof_mark(flush_done);
}

inline uint32_t playback_data_offset() { return static_cast<uint32_t>((sizeof(PlaybackHeader) + 63) / 64 * 64); }
inline uint64_t playback_bytes(uint64_t capacity, uint32_t channels) {
    return playback_data_offset() + capacity * channels * sizeof(float);
}

// The smallest power of two of at least `seconds` at `sample_rate`, within the limits above (plan Eq. 180).
inline uint64_t playback_capacity_for(double seconds, double sample_rate) {
    const double want = seconds * sample_rate;
    uint64_t c = kPlaybackMinFrames;
    while (c < kPlaybackMaxFrames && static_cast<double>(c) < want) c <<= 1;
    return c;
}

// Each channel's gain travels as the 32 bits of a float in an atomic integer, copied with memcpy, so that the render
// thread reads a whole value the client wrote, without a lock. Relaxed order suffices for the gains and the routings:
// each is one value that depends on no other field, and the render thread fades from the old value to the new one
// over one block whenever it changes.
inline float playback_gain(const PlaybackHeader* h, uint32_t c) {
    const uint32_t b = h->gain_bits[c].load(std::memory_order_relaxed);
    float g;
    std::memcpy(&g, &b, sizeof(g));
    return g;
}
inline void playback_set_gain(PlaybackHeader* h, uint32_t c, float g) {
    uint32_t b;
    std::memcpy(&b, &g, sizeof(b));
    h->gain_bits[c].store(b, std::memory_order_relaxed);
}
inline uint32_t playback_mask(const PlaybackHeader* h, uint32_t c) {
    return h->out_mask[c].load(std::memory_order_relaxed);
}
inline void playback_set_mask(PlaybackHeader* h, uint32_t c, uint32_t mask) {
    h->out_mask[c].store(mask, std::memory_order_relaxed);
}

// Client: write the header of a fresh, zero-filled mapping of playback_bytes(capacity, channels) bytes and make a view
// of its ring; the hold is set, so ring_space counts the frames the render thread has not read. Every channel starts
// with gain 1 and no outputs: the client sets each channel's outputs before CMD_STREAM_OPEN.
inline bool playback_init(void* base, uint64_t bytes, uint64_t capacity, uint32_t channels, uint32_t sample_rate,
                          Ring* ring) {
    if (base == nullptr || channels == 0 || channels > kPlaybackMaxChannels || !is_pow2(capacity) ||
        bytes < playback_bytes(capacity, channels))
        return false;
    PlaybackHeader* h = static_cast<PlaybackHeader*>(base);
    std::memcpy(h->magic, kPlaybackMagic, sizeof(kPlaybackMagic));
    h->version = kPlaybackVersion;
    h->channels = channels;
    h->capacity = capacity;
    h->sample_rate = sample_rate;
    h->data_offset = playback_data_offset();
    h->command.store(PLAY_RUN, std::memory_order_relaxed);
    h->eof.store(0, std::memory_order_relaxed);
    for (uint32_t c = 0; c < kPlaybackMaxChannels; ++c) {
        playback_set_gain(h, c, 1.0f);
        playback_set_mask(h, c, 0u);
    }
    h->flush_request.store(0, std::memory_order_relaxed);
    h->state.store(PLAY_WAITING, std::memory_order_relaxed);
    h->flush_done.store(0, std::memory_order_relaxed);
    h->underruns.store(0, std::memory_order_relaxed);
    h->starved_frames.store(0, std::memory_order_relaxed);
    h->start_index.store(UINT64_MAX, std::memory_order_relaxed);
    float* data = reinterpret_cast<float*>(static_cast<char*>(base) + h->data_offset);
    if (!ring_view(ring, &h->counts, data, capacity, channels)) return false;
    ring_reset(ring, 0);
    return ring_hold_from(ring, 0);
}

// Engine: check the header of a mapping a client made and make a view of its ring. Null `why` on success.
inline const char* playback_attach(void* base, uint64_t bytes, Ring* ring) {
    if (base == nullptr || bytes < sizeof(PlaybackHeader)) return "playback mapping too small";
    PlaybackHeader* h = static_cast<PlaybackHeader*>(base);
    if (std::memcmp(h->magic, kPlaybackMagic, sizeof(kPlaybackMagic)) != 0 || h->version != kPlaybackVersion)
        return "not a playback mapping";
    if (h->channels == 0 || h->channels > kPlaybackMaxChannels) return "playback channels out of range";
    if (!is_pow2(h->capacity) || h->capacity < kPlaybackMinFrames || h->capacity > kPlaybackMaxFrames)
        return "playback capacity out of range";
    if (h->data_offset != playback_data_offset() || bytes < playback_bytes(h->capacity, h->channels))
        return "playback mapping too small";
    if (h->counts.hold.load(std::memory_order_acquire) != 1) return "playback ring has no hold";
    float* data = reinterpret_cast<float*>(static_cast<char*>(base) + h->data_offset);
    if (!ring_view(ring, &h->counts, data, h->capacity, h->channels)) return "playback ring view failed";
    return nullptr;
}

// The engine's view of one playback mapping.
struct PlaybackView {
    SharedMapping map;
    PlaybackHeader* hdr;
    Ring ring;
    std::atomic<uint32_t> users;  // sources built on this view and not yet handed back
    int64_t open_id;              // the client's number for it (CMD_STREAM_OPEN iargs[0])
    uint32_t slot;                // the source slot it was opened for
};
