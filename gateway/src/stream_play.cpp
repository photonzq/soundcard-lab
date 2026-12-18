#include "stream_play.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <thread>
#include <vector>

#include "arb_table.h"
#include "playback.h"
#include "record_files.h"
#include "shm.h"

namespace {
constexpr double kRingSeconds = 4.0;      // the ring holds at least this much at the output's rate
constexpr double kPrefillSeconds = 1.0;   // written before the engine is told, and after a seek
constexpr uint64_t kReadFrames = 8192;    // file frames per read
constexpr uint64_t kWriteFrames = 16384;  // ring frames per write at most
constexpr double kFlushTimeout = 3.0;     // seconds the feeder waits for the engine to empty the ring for a seek
std::atomic<int64_t> g_open_seq{1};

// One file and the ring channels it fills: read, its channels picked, resampled into a queue of output frames.
struct Feed {
    StreamFileInfo info;
    StreamFileReader reader;
    StreamResampler rs;
    std::string src, label, note;  // the file as asked for (a recording's sidecar), its name, a note on its rate
    std::vector<int> cols;       // the file's channels it plays (0-based, -1 the mix), one per ring channel below
    std::vector<uint32_t> ring;  // the ring channels they fill
    bool resampled = false;
    double per_out = 1.0;        // file frames per output frame
    uint64_t pos = 0;            // the next file frame to read
    bool finished = false;       // read to its end and the resampler finished (no loop)
    bool exhausted = false;      // ... and every frame taken: it plays silence from here on
    std::vector<float> queue;    // output frames made and not yet written (interleaved, cols.size() per frame)
    size_t taken = 0;            // frames at the queue's front already written
    std::vector<float> raw, picked, out;
    uint64_t queued() const { return cols.empty() ? 0 : (queue.size() / cols.size()) - taken; }
    double play_s(double out_rate) const {  // how long the file plays at the output
        return resampled ? static_cast<double>(info.frames) / info.sample_rate : static_cast<double>(info.frames) / out_rate;
    }
};
}  // namespace

struct StreamPlayer {
    std::mutex mu;
    std::condition_variable cv;
    std::thread th;
    bool quit = false;
    // the files (the feeder thread's, or sp_prepare's before the thread runs)
    std::vector<Feed> feeds;
    std::vector<int> file_of;  // each ring channel's feed
    double out_rate = 0.0, duration_s = 0.0;
    bool eof_set = false;
    std::vector<float> frames;
    // the mapping
    SharedMapping m{};
    PlaybackHeader* h = nullptr;
    Ring ring{};
    int64_t open_id = 0;
    // the position: ring index base_ring plays base_s seconds into the files (both moved at a seek)
    std::atomic<uint64_t> base_ring{0};
    std::atomic<double> base_s{0.0};
    std::atomic<uint64_t> loops{0};
    // the page's controls (under mu)
    bool loop = false, paused = false, seek_pending = false, seeking = false;
    double seek_to = 0.0;
    std::string stopped_state, error;
};

static bool looping(StreamPlayer* p) {
    std::lock_guard<std::mutex> lk(p->mu);
    return p->loop && p->error.empty();
}

// At least `want` frames in the feed's queue, unless the file has ended: the resampler's frames, the file read as it
// needs; at the file's end the file starts again (loop) or the resampler is finished.
static void top_up(StreamPlayer* p, Feed& f, uint64_t want, bool first) {
    const size_t C = f.cols.size();
    while (!f.exhausted && f.queued() < want) {
        if (f.taken > 0 && f.taken * 2 >= f.queue.size() / C) {  // drop the written front now and then
            f.queue.erase(f.queue.begin(), f.queue.begin() + static_cast<std::ptrdiff_t>(f.taken * C));
            f.taken = 0;
        }
        const uint64_t room = want - f.queued();
        f.out.resize(static_cast<size_t>(room * C));
        const uint64_t got = f.rs.pull(f.out.data(), room);
        if (got > 0) {
            f.queue.insert(f.queue.end(), f.out.begin(), f.out.begin() + static_cast<std::ptrdiff_t>(got * C));
            continue;
        }
        if (f.finished) {
            f.exhausted = true;
            break;
        }
        const uint64_t n = f.reader.read(f.pos, kReadFrames, &f.raw);
        if (n == 0) {
            if (f.pos < f.info.frames) {  // a read that failed before the file's end
                std::lock_guard<std::mutex> lk(p->mu);
                p->error = f.label + " could not be read past frame " + std::to_string(f.pos);
            }
            if (looping(p) && f.pos > 0) {
                f.pos = 0;
                if (first) p->loops.fetch_add(1, std::memory_order_relaxed);
                continue;
            }
            f.rs.finish();
            f.finished = true;
            continue;
        }
        f.pos += n;
        stream_pick(f.raw.data(), n, f.info.channels, f.cols, &f.picked);
        f.rs.push(f.picked.data(), n);
    }
}

// Write up to `budget` frames ahead into the ring, as many as it has room for. A file that has ended plays silence
// while another still plays; once every file has ended and everything is written, the end of file is set. The feeder's
// own thread, or sp_prepare before it runs. Returns the frames written.
static uint64_t fill(StreamPlayer* p, uint64_t budget) {
    const uint32_t C = p->ring.channels;
    uint64_t written = 0;
    while (written < budget && !p->eof_set) {
        const uint64_t want = std::min({ring_space(&p->ring), budget - written, kWriteFrames});
        if (want == 0) break;
        for (size_t i = 0; i < p->feeds.size(); ++i) top_up(p, p->feeds[i], want, i == 0);
        uint64_t n = want, most = 0;
        bool all_ended = true;
        for (const Feed& f : p->feeds) {
            most = std::max(most, f.queued());
            if (!f.exhausted) {
                all_ended = false;
                n = std::min(n, f.queued());
            }
        }
        if (all_ended) n = std::min(want, most);
        if (n == 0) {
            if (all_ended) {
                // tagged with the flush these frames follow (playback.h; race_audit.md, RACE-1); this thread alone
                // raises flush_request
                p->h->eof.store(playback_eof_mark(p->h->flush_request.load(std::memory_order_relaxed)),
                                std::memory_order_release);
                p->eof_set = true;
            }
            break;
        }
        p->frames.assign(static_cast<size_t>(n * C), 0.0f);
        for (Feed& f : p->feeds) {
            const size_t fc = f.cols.size();
            const uint64_t have = std::min(n, f.queued());
            const float* q = f.queue.data() + f.taken * fc;
            for (uint64_t k = 0; k < have; ++k)
                for (size_t j = 0; j < fc; ++j) p->frames[static_cast<size_t>(k * C + f.ring[j])] = q[k * fc + j];
            f.taken += static_cast<size_t>(have);
        }
        ring_write(&p->ring, p->frames.data(), n);
        written += n;
    }
    return written;
}

// Every file at `seconds` of playing time (looped round its own length when looping; past its end it plays silence).
static void position_feeds(StreamPlayer* p, double seconds) {
    const bool loop = looping(p);
    for (Feed& f : p->feeds) {
        const double rate = f.resampled ? f.info.sample_rate : p->out_rate;
        uint64_t frame = static_cast<uint64_t>(std::floor(std::max(0.0, seconds) * rate));
        if (frame >= f.info.frames) frame = loop ? frame % f.info.frames : f.info.frames;
        f.pos = frame;
        f.rs.reset(f.resampled ? f.info.sample_rate : p->out_rate, p->out_rate,
                   static_cast<uint32_t>(f.cols.size()));
        f.finished = f.exhausted = false;
        f.queue.clear();
        f.taken = 0;
    }
}

// A seek, on the feeder thread: the engine ramps out and empties the ring (the flush), then the files are read from the
// new position into the emptied ring; the engine ramps in again once it holds enough.
static void do_seek(StreamPlayer* p, double seconds) {
    const uint64_t req = p->h->flush_request.load(std::memory_order_relaxed) + 1;
    p->h->flush_request.store(req, std::memory_order_release);
    const auto t0 = std::chrono::steady_clock::now();
    while (p->h->flush_done.load(std::memory_order_acquire) != req) {
        {
            std::lock_guard<std::mutex> lk(p->mu);
            if (p->quit || !p->stopped_state.empty()) return;
        }
        if (std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() > kFlushTimeout) {
            std::lock_guard<std::mutex> lk(p->mu);
            p->error = "the engine did not empty the ring for the seek; is the output running?";
            p->seeking = false;
            // nothing more is written after the end of file: should the engine empty the ring later, the playback
            // ends then, as the end of file of the flush asked for
            if (p->eof_set) p->h->eof.store(playback_eof_mark(req), std::memory_order_release);
            return;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
    position_feeds(p, seconds);
    // the old end of file carries the old flush and no longer counts; cleared all the same until the new one is set
    if (p->eof_set) p->h->eof.store(0, std::memory_order_release);
    p->eof_set = false;
    p->base_s.store(seconds, std::memory_order_relaxed);
    p->base_ring.store(ring_write_count(&p->ring), std::memory_order_relaxed);
    fill(p, static_cast<uint64_t>(kPrefillSeconds * p->out_rate));
    std::lock_guard<std::mutex> lk(p->mu);
    p->seeking = false;
    p->error.clear();
}

static void feeder(StreamPlayer* p) {
    const uint64_t batch = std::max<uint64_t>(1, p->ring.capacity / 8);  // write in eighths of the ring
    for (;;) {
        bool seek = false;
        double to = 0.0;
        {
            std::unique_lock<std::mutex> lk(p->mu);
            if (p->quit || !p->stopped_state.empty()) break;
            if (p->seek_pending) {
                seek = true;
                to = p->seek_to;
                p->seek_pending = false;
            }
        }
        if (seek) do_seek(p, to);
        if (ring_space(&p->ring) >= batch) fill(p, UINT64_MAX);
        std::unique_lock<std::mutex> lk(p->mu);
        p->cv.wait_for(lk, std::chrono::milliseconds(20), [p] { return p->quit || p->seek_pending; });
    }
}

void StreamPlayerFree::operator()(StreamPlayer* p) const {
    if (p == nullptr) return;
    {
        std::lock_guard<std::mutex> lk(p->mu);
        p->quit = true;
    }
    p->cv.notify_all();
    if (p->th.joinable()) p->th.join();
    for (Feed& f : p->feeds) f.reader.close();
    if (p->m.base != nullptr) shm_close(&p->m);  // the engine's own view stays valid until it closes it
    delete p;
}

StreamPlayerPtr sp_prepare(const StreamRequest& req, std::string* mapping, int64_t* open_id, std::string* err) {
    StreamPlayerPtr none;
    const double out = req.out_rate;
    if (!(out > 0.0)) {
        *err = "no output stream";
        return none;
    }
    const size_t C = req.channels.size();
    if (C == 0 || C > kPlaybackMaxChannels) {
        *err = "a playback holds 1 to " + std::to_string(kPlaybackMaxChannels) + " channels";
        return none;
    }
    StreamPlayerPtr p(new StreamPlayer());
    p->out_rate = out;
    p->loop = req.loop;
    char buf[200];
    for (size_t c = 0; c < C; ++c) {
        const StreamChannelRequest& rc = req.channels[c];
        int fi = -1;
        for (size_t i = 0; i < p->feeds.size(); ++i)
            if (p->feeds[i].src == rc.path) fi = static_cast<int>(i);
        if (fi < 0) {  // a file not used yet: probe it and weigh its rate
            Feed f;
            if (!stream_probe(rc.path, &f.info)) {
                *err = rc.label + ": " + f.info.error;
                return none;
            }
            const double fs = f.info.sample_rate;
            const bool differ = std::fabs(fs - out) >= 0.5;
            if (differ && req.rate_mode == ARB_RATE_REFUSE) {
                std::snprintf(buf, sizeof(buf), "%s: its rate (%.0f Hz) differs from the output's (%.0f Hz)",
                              rc.label.c_str(), fs, out);
                *err = buf;
                return none;
            }
            f.src = rc.path;
            f.label = rc.label;
            f.resampled = differ && req.rate_mode == ARB_RATE_RESAMPLE;
            f.per_out = f.resampled ? fs / out : 1.0;
            if (f.resampled) {
                std::snprintf(buf, sizeof(buf), "resampled from %.0f Hz to %.0f Hz", fs, out);
                f.note = buf;
            } else if (differ) {
                std::snprintf(buf, sizeof(buf), "played at the output's %.0f Hz: %.4g times its speed and pitch", out,
                              out / fs);
                f.note = buf;
            }
            std::string rerr;
            if (!f.reader.open(f.info, &rerr)) {
                *err = rc.label + ": " + rerr;
                return none;
            }
            p->feeds.push_back(std::move(f));
            fi = static_cast<int>(p->feeds.size()) - 1;
        }
        Feed& f = p->feeds[static_cast<size_t>(fi)];
        if (rc.file_channel >= static_cast<int>(f.info.channels)) {
            *err = rc.label + ": channel " + std::to_string(rc.file_channel + 1) + " out of range (the file has " +
                   std::to_string(f.info.channels) + ")";
            return none;
        }
        f.cols.push_back(rc.file_channel);
        f.ring.push_back(static_cast<uint32_t>(c));
        p->file_of.push_back(fi);
    }
    for (const Feed& f : p->feeds) p->duration_s = std::max(p->duration_s, f.play_s(out));
    const uint64_t capacity = playback_capacity_for(kRingSeconds, out);
    p->open_id = g_open_seq.fetch_add(1);
    std::snprintf(buf, sizeof(buf), "scm-play-%u-%lld", own_process_id(), static_cast<long long>(p->open_id));
    char serr[128] = {};
    const uint32_t chans = static_cast<uint32_t>(C);
    if (!shm_create(&p->m, buf, playback_bytes(capacity, chans), serr, sizeof(serr))) {
        *err = std::string("could not make the playback mapping: ") + serr;
        return none;
    }
    if (!playback_init(p->m.base, p->m.bytes, capacity, chans, static_cast<uint32_t>(std::lround(out)), &p->ring)) {
        *err = "could not lay out the playback mapping";
        return none;
    }
    p->h = static_cast<PlaybackHeader*>(p->m.base);
    for (size_t c = 0; c < C; ++c) {
        playback_set_gain(p->h, static_cast<uint32_t>(c), static_cast<float>(req.channels[c].gain));
        playback_set_mask(p->h, static_cast<uint32_t>(c), req.channels[c].mask);
    }
    position_feeds(p.get(), req.start_s);
    p->base_s.store(std::max(0.0, req.start_s));
    p->base_ring.store(0);
    fill(p.get(), static_cast<uint64_t>(kPrefillSeconds * out));
    *mapping = p->m.name;
    *open_id = p->open_id;
    return p;
}

void sp_run(StreamPlayer* p) {
    if (p == nullptr || p->th.joinable()) return;
    p->th = std::thread(feeder, p);
}

void sp_pause(StreamPlayer* p, bool pause) {
    if (p == nullptr) return;
    std::lock_guard<std::mutex> lk(p->mu);
    p->paused = pause;
    p->h->command.store(pause ? PLAY_PAUSE : PLAY_RUN, std::memory_order_release);
}

bool sp_seek(StreamPlayer* p, double seconds, std::string* err) {
    if (p == nullptr) return false;
    std::lock_guard<std::mutex> lk(p->mu);
    if (!p->stopped_state.empty()) {
        *err = "the playback has " + p->stopped_state + "; start it again";
        return false;
    }
    if (!std::isfinite(seconds) || seconds < 0.0) {
        *err = "the position must be 0 s or more";
        return false;
    }
    p->seek_to = seconds;
    p->seek_pending = true;
    p->seeking = true;
    p->cv.notify_all();
    return true;
}

void sp_set_loop(StreamPlayer* p, bool loop) {
    if (p == nullptr) return;
    std::lock_guard<std::mutex> lk(p->mu);
    p->loop = loop;
}

void sp_set_channel(StreamPlayer* p, uint32_t channel, double gain, uint32_t mask) {
    if (p == nullptr || channel >= p->ring.channels) return;
    playback_set_gain(p->h, channel, static_cast<float>(std::isfinite(gain) && gain >= 0.0 ? gain : 0.0));
    playback_set_mask(p->h, channel, mask);
}

void sp_mark_stopped(StreamPlayer* p, const char* state) {
    if (p == nullptr) return;
    {
        std::lock_guard<std::mutex> lk(p->mu);
        if (p->stopped_state.empty()) p->stopped_state = state;
    }
    p->cv.notify_all();
}

StreamStatusView sp_status(StreamPlayer* p) {
    StreamStatusView v;
    if (p == nullptr) return v;
    v.active = true;
    const uint64_t rd = p->h->counts.read_count.load(std::memory_order_acquire);
    const uint64_t wr = p->h->counts.write_count.load(std::memory_order_acquire);
    const uint32_t st = p->h->state.load(std::memory_order_acquire);
    v.underruns = p->h->underruns.load(std::memory_order_relaxed);
    v.starved_frames = p->h->starved_frames.load(std::memory_order_relaxed);
    v.loops = p->loops.load(std::memory_order_relaxed);
    v.out_rate = p->out_rate;
    v.open_id = p->open_id;
    v.duration_s = p->duration_s;
    v.file_of = p->file_of;
    for (const Feed& f : p->feeds) {
        StreamFileView fv;
        fv.label = f.label;
        fv.format = f.info.format;
        fv.note = f.note;
        fv.rate = f.info.sample_rate;
        fv.duration_s = f.play_s(p->out_rate);
        fv.channels = f.info.channels;
        fv.resampled = f.resampled;
        v.files.push_back(std::move(fv));
    }
    v.fill_s = static_cast<double>(wr >= rd ? wr - rd : 0) / p->out_rate;
    const uint64_t base_ring = p->base_ring.load(std::memory_order_relaxed);
    double pos = p->base_s.load(std::memory_order_relaxed) +
                 static_cast<double>(rd >= base_ring ? rd - base_ring : 0) / p->out_rate;
    std::lock_guard<std::mutex> lk(p->mu);
    v.loop = p->loop;
    v.paused = p->paused;
    v.error = p->error;
    // looping: the first file's own length is the period shown; otherwise the longest file's end ends it
    const double period = p->feeds.empty() ? 0.0 : p->feeds[0].play_s(p->out_rate);
    if ((v.loops > 0 || p->loop) && period > 0.0) pos = std::fmod(pos, period);
    v.position_s = std::min(pos, p->duration_s);
    if (!p->stopped_state.empty())
        v.state = p->stopped_state;
    else if (p->seeking)
        v.state = "seeking";
    else if (st == PLAY_WAITING)
        v.state = "starting";
    else if (st == PLAY_PLAYING)
        v.state = "playing";
    else if (st == PLAY_PAUSED)
        v.state = "paused";
    else if (st == PLAY_STARVED)
        v.state = "buffering";
    else
        v.state = "ended";
    return v;
}
