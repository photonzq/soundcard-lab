// Plain checks of file playback from disk (arb_stream.h, stream_play.h; framework plan, Section 48.2): the probe and the
// chunked reader of every WAV/RF64 sample format and of a recording against the whole-file decoder of the short tables,
// the picking of channels, the streaming resampler (chunk boundaries, accuracy, length, alias rejection, agreement with
// arb_resample), and the player's feeder with this program standing in for the engine's render thread: two files on
// two channels, a two-channel file, files of different lengths, a loop and a seek. Each check prints its value,
// reference, error and tolerance; the program returns 1 if any check fails.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <string>
#include <thread>
#include <vector>

#include "arb_stream.h"
#include "arb_table.h"
#include "playback.h"
#include "record_files.h"
#include "shm.h"
#include "stream_play.h"

namespace {

namespace fs = std::filesystem;
constexpr double kPi = 3.14159265358979323846;
int g_checks = 0, g_failures = 0;

void check(const std::string& name, double value, double ref, double tol) {
    ++g_checks;
    const double err = std::fabs(value - ref);
    const bool ok = std::isfinite(value) && err <= tol;
    if (!ok) ++g_failures;
    std::printf("  %-4s %s: value %.10g, reference %.10g, error %.3g, tolerance %.3g\n", ok ? "ok" : "FAIL",
                name.c_str(), value, ref, err, tol);
}

void check_text(const std::string& name, const std::string& value, const std::string& ref) {
    ++g_checks;
    const bool ok = value == ref;
    if (!ok) ++g_failures;
    std::printf("  %-4s %s: value \"%s\", reference \"%s\"\n", ok ? "ok" : "FAIL", name.c_str(), value.c_str(),
                ref.c_str());
}

void push16(std::vector<uint8_t>* b, uint16_t v) {
    b->push_back(static_cast<uint8_t>(v & 0xFF));
    b->push_back(static_cast<uint8_t>(v >> 8));
}
void push32(std::vector<uint8_t>* b, uint32_t v) {
    for (int i = 0; i < 4; ++i) b->push_back(static_cast<uint8_t>(v >> (8 * i)));
}
void push64(std::vector<uint8_t>* b, uint64_t v) {
    for (int i = 0; i < 8; ++i) b->push_back(static_cast<uint8_t>(v >> (8 * i)));
}
void push4(std::vector<uint8_t>* b, const char* s) { b->insert(b->end(), s, s + 4); }

// A WAV or RF64 file around `pcm`; data_size 0 writes the size a writer that never came back leaves (0).
std::vector<uint8_t> make_wav(uint16_t tag, uint16_t channels, uint32_t rate, uint16_t bits,
                              const std::vector<uint8_t>& pcm, bool rf64, bool extensible, bool unfinished) {
    std::vector<uint8_t> out;
    const uint16_t ba = static_cast<uint16_t>(channels * (bits / 8));
    push4(&out, rf64 ? "RF64" : "RIFF");
    push32(&out, rf64 ? 0xFFFFFFFFu : 0u);
    push4(&out, "WAVE");
    if (rf64) {
        push4(&out, "ds64");
        push32(&out, 28);
        push64(&out, 0);
        push64(&out, pcm.size());
        push64(&out, 0);
        push32(&out, 0);
    }
    push4(&out, "fmt ");
    push32(&out, extensible ? 40u : 16u);
    push16(&out, extensible ? 0xFFFEu : tag);
    push16(&out, channels);
    push32(&out, rate);
    push32(&out, rate * ba);
    push16(&out, ba);
    push16(&out, bits);
    if (extensible) {
        push16(&out, 22);
        push16(&out, bits);
        push32(&out, 0);
        push16(&out, tag);
        static const uint8_t kTail[14] = {0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x80,
                                          0x00, 0x00, 0xAA, 0x00, 0x38, 0x9B, 0x71};
        out.insert(out.end(), kTail, kTail + 14);
    }
    push4(&out, "LIST");  // a chunk the reader passes over
    push32(&out, 4);
    push4(&out, "INFO");
    push4(&out, "data");
    push32(&out, rf64 ? 0xFFFFFFFFu : (unfinished ? 0u : static_cast<uint32_t>(pcm.size())));
    out.insert(out.end(), pcm.begin(), pcm.end());
    if (!rf64 && !unfinished) {
        const uint32_t riff = static_cast<uint32_t>(out.size() - 8);
        for (int i = 0; i < 4; ++i) out[4 + i] = static_cast<uint8_t>(riff >> (8 * i));
    }
    return out;
}

// Interleaved samples of `channels` channels, each a different tone, quantised for the format.
std::vector<uint8_t> make_pcm(uint16_t tag, uint16_t bits, uint16_t channels, uint64_t frames) {
    std::vector<uint8_t> b;
    for (uint64_t k = 0; k < frames; ++k)
        for (uint16_t c = 0; c < channels; ++c) {
            const double v = 0.7 * std::sin(2.0 * kPi * (0.01 + 0.007 * c) * static_cast<double>(k));
            if (tag == 3 && bits == 32) {
                const float f = static_cast<float>(v);
                uint32_t u;
                std::memcpy(&u, &f, 4);
                push32(&b, u);
            } else if (tag == 3) {
                uint64_t u;
                std::memcpy(&u, &v, 8);
                push64(&b, u);
            } else if (bits == 8) {
                b.push_back(static_cast<uint8_t>(std::lround(128 + 127 * v)));
            } else if (bits == 16) {
                push16(&b, static_cast<uint16_t>(static_cast<int16_t>(std::lround(32767 * v))));
            } else if (bits == 24) {
                const int32_t x = static_cast<int32_t>(std::lround(8388607 * v));
                for (int i = 0; i < 3; ++i) b.push_back(static_cast<uint8_t>(x >> (8 * i)));
            } else {
                push32(&b, static_cast<uint32_t>(static_cast<int32_t>(std::lround(2147483647.0 * v))));
            }
        }
    return b;
}

void write_bytes(const fs::path& p, const std::vector<uint8_t>& b) {
    std::ofstream os(p, std::ios::binary);
    os.write(reinterpret_cast<const char*>(b.data()), static_cast<std::streamsize>(b.size()));
}

void write_float_wav(const fs::path& p, uint32_t rate, uint16_t channels, const std::vector<float>& x) {
    std::vector<uint8_t> pcm(x.size() * 4);
    std::memcpy(pcm.data(), x.data(), pcm.size());
    write_bytes(p, make_wav(3, channels, rate, 32, pcm, false, false, false));
}

std::string text(const fs::path& p) { return fs_text(p); }

void check_formats(const fs::path& dir) {
    std::printf("the probe and the chunked reader against the whole-file decoder, every format\n");
    struct Case {
        const char* name;
        uint16_t tag, bits;
        bool rf64, ext, unfinished;
        const char* format;
    } cases[] = {
        {"PCM 8", 1, 8, false, false, false, "WAV PCM8"},
        {"PCM 16", 1, 16, false, false, false, "WAV PCM16"},
        {"PCM 24", 1, 24, false, false, false, "WAV PCM24"},
        {"PCM 32", 1, 32, false, false, false, "WAV PCM32"},
        {"float 32", 3, 32, false, false, false, "WAV float32"},
        {"float 64", 3, 64, false, false, false, "WAV float64"},
        {"extensible PCM 24", 1, 24, false, true, false, "WAV PCM24"},
        {"RF64 float 32", 3, 32, true, false, false, "RF64 float32"},
        {"a data size never filled in (0)", 1, 16, false, false, true, "WAV PCM16"},
    };
    const uint64_t frames = 20000;
    for (const Case& c : cases) {
        const std::vector<uint8_t> pcm = make_pcm(c.tag, c.bits, 2, frames);
        const std::vector<uint8_t> bytes = make_wav(c.tag, 2, 44100, c.bits, pcm, c.rf64, c.ext, c.unfinished);
        // the reference: the whole-file decoder of the same samples in a finished file (it reads no unfinished size)
        const std::vector<uint8_t> finished = make_wav(c.tag, 2, 44100, c.bits, pcm, c.rf64, c.ext, false);
        const fs::path p = dir / (std::string("f") + std::to_string(c.tag) + "_" + std::to_string(c.bits) +
                                  (c.rf64 ? "r" : "") + (c.ext ? "x" : "") + (c.unfinished ? "u" : "") + ".wav");
        write_bytes(p, bytes);
        StreamFileInfo info;
        const bool ok = stream_probe(text(p), &info);
        check(std::string(c.name) + ": probed (1 = yes)", ok ? 1 : 0, 1, 0);
        if (!ok) {
            std::printf("    (%s)\n", info.error.c_str());
            continue;
        }
        check_text(std::string(c.name) + ": format", info.format, c.format);
        check(std::string(c.name) + ": frames", static_cast<double>(info.frames), static_cast<double>(frames), 0);
        check(std::string(c.name) + ": channels and rate", info.channels * 100000.0 + info.sample_rate, 244100.0, 0);
        ArbDecoded d0, d1;
        if (!arb_decode_wav(finished.data(), finished.size(), 0, &d0) ||
            !arb_decode_wav(finished.data(), finished.size(), 1, &d1) || d0.samples.size() != frames) {
            check(std::string(c.name) + ": the reference decodes (1 = yes)", 0, 1, 0);
            continue;
        }
        StreamFileReader r;
        std::string err;
        r.open(info, &err);
        std::vector<float> got;
        double worst = 0.0;
        uint64_t pos = 0, total = 0;
        for (uint64_t n : {1u, 4095u, 7000u, 3u, 9000u}) {  // chunks of odd sizes through the whole file
            const uint64_t m = r.read(pos, n, &got);
            for (uint64_t k = 0; k < m; ++k) {
                worst = std::max(worst, std::fabs(double{got[2 * k]} - d0.samples[pos + k]));
                worst = std::max(worst, std::fabs(double{got[2 * k + 1]} - d1.samples[pos + k]));
            }
            pos += m;
            total += m;
        }
        check(std::string(c.name) + ": every sample as the whole-file decoder gives it (largest difference)", worst,
              0.0, 0.0);
        check(std::string(c.name) + ": the reads of odd sizes cover every frame (frames)", static_cast<double>(total),
              static_cast<double>(frames), 0);
        check(std::string(c.name) + ": a read past the end gives the rest", static_cast<double>(r.read(19990, 100, &got)),
              10, 0);
    }
    {  // a recording: its sidecar and raw float32 samples
        const uint64_t rec_frames = 5000;
        std::vector<float> x(rec_frames * 3);
        for (size_t i = 0; i < x.size(); ++i) x[i] = static_cast<float>(std::sin(0.001 * static_cast<double>(i)));
        {
            std::ofstream os(dir / "rec-s1.f32", std::ios::binary);
            os.write(reinterpret_cast<const char*>(x.data()), static_cast<std::streamsize>(x.size() * 4));
        }
        {
            std::ofstream os(dir / "rec-s1.json");
            os << "{\"rate\": 96000, \"channels\": 3, \"files\": {\"samples\": \"rec-s1.f32\"}}";
        }
        StreamFileInfo info;
        check("a recording: probed (1 = yes)", stream_probe(text(dir / "rec-s1.json"), &info) ? 1 : 0, 1, 0);
        check("a recording: frames, channels and rate",
              static_cast<double>(info.frames) * 1e6 + info.channels * 1e5 + info.sample_rate, 5000.0 * 1e6 + 396000.0,
              0);
        StreamFileReader r;
        std::string err;
        r.open(info, &err);
        std::vector<float> got;
        r.read(1000, 50, &got);
        double worst = 0.0;
        for (size_t i = 0; i < got.size(); ++i) worst = std::max(worst, std::fabs(double{got[i]} - x[3000 + i]));
        check("a recording: frames 1000 to 1049 as written (largest difference)", worst, 0.0, 0.0);
    }
    {  // what is not a WAV file
        write_bytes(dir / "bad.wav", std::vector<uint8_t>(100, 7));
        StreamFileInfo info;
        check("a file that is no WAV file is refused (1 = yes)", stream_probe(text(dir / "bad.wav"), &info) ? 0 : 1, 1,
              0);
        check_text("  with the reason", info.error, "not a WAV or RF64 file");
    }
    {  // the rates a played file may state, 1 Hz to 10 MHz (framework_plan.md, Section 147.5, fix C)
        const std::vector<uint8_t> pcm = make_pcm(1, 16, 1, 100);
        for (uint32_t rate : {4294967295u, 10000001u, 10000000u}) {
            write_bytes(dir / "rate.wav", make_wav(1, 1, rate, 16, pcm, false, false, false));
            StreamFileInfo info;
            const bool ok = stream_probe(text(dir / "rate.wav"), &info);
            const bool want = rate <= 10000000u;
            check("a WAV file at " + std::to_string(rate) + " Hz " + (want ? "probed" : "refused") + " (1 = yes)",
                  ok == want ? 1 : 0, 1, 0);
            if (!want) check_text("  with the reason", info.error, "the WAV file's sample rate is outside 1 Hz to 10 MHz");
        }
        for (const char* rate : {"1e300", "0.5"}) {
            {
                std::ofstream os(dir / "rec-rate.json");
                os << "{\"rate\": " << rate << ", \"channels\": 3, \"files\": {\"samples\": \"rec-s1.f32\"}}";
            }
            StreamFileInfo info;
            check(std::string("a recording at ") + rate + " Hz refused (1 = yes)",
                  stream_probe(text(dir / "rec-rate.json"), &info) ? 0 : 1, 1, 0);
            check_text("  with the reason", info.error, "the recording's rate is outside 1 Hz to 10 MHz");
        }
    }
}

void check_pick() {
    std::printf("picking a file's channels\n");
    const std::vector<float> in = {1, 2, 3, 4, 5, 6};  // two frames of three channels
    std::vector<float> out;
    stream_pick(in.data(), 2, 3, {2, 0, -1, 7}, &out);
    const std::vector<float> want = {3, 1, 2, 0, 6, 4, 5, 0};
    double worst = 0.0;
    for (size_t i = 0; i < want.size(); ++i) worst = std::max(worst, std::fabs(double{out[i]} - want[i]));
    check("channels 3, 1, the mix and a missing one (largest difference)", worst, 0.0, 0.0);
    int ch = 0;
    check("\"2\" names the second channel", stream_channel_parse("2", &ch) ? ch : -9, 1, 0);
    check("\"mix\" names the mix", stream_channel_parse("mix", &ch) ? ch : -9, -1, 0);
    check("\"0\" is refused (1 = yes)", stream_channel_parse("0", &ch) ? 0 : 1, 1, 0);
}

std::vector<float> run_resampler(StreamResampler* rs, const std::vector<float>& in, uint32_t C,
                                 const std::vector<uint64_t>& chunks) {
    std::vector<float> out, buf;
    uint64_t pos = 0;
    size_t ci = 0;
    const uint64_t frames = in.size() / C;
    while (pos < frames) {
        const uint64_t n = std::min(chunks[ci++ % chunks.size()], frames - pos);
        rs->push(in.data() + pos * C, n);
        pos += n;
        buf.resize(static_cast<size_t>(5000 * C));
        for (uint64_t got; (got = rs->pull(buf.data(), 5000 / (1 + ci % 3))) > 0;)
            out.insert(out.end(), buf.begin(), buf.begin() + static_cast<std::ptrdiff_t>(got * C));
    }
    rs->finish();
    buf.resize(static_cast<size_t>(5000 * C));
    for (uint64_t got; (got = rs->pull(buf.data(), 5000)) > 0;)
        out.insert(out.end(), buf.begin(), buf.begin() + static_cast<std::ptrdiff_t>(got * C));
    return out;
}

void check_resampler() {
    std::printf("the streaming resampler\n");
    const uint64_t n_in = 44100;
    std::vector<float> x(n_in * 2);
    for (uint64_t k = 0; k < n_in; ++k) {
        x[2 * k] = static_cast<float>(0.5 * std::sin(2.0 * kPi * 1000.0 * k / 44100.0));
        x[2 * k + 1] = static_cast<float>(0.25 * std::cos(2.0 * kPi * 3000.0 * k / 44100.0));
    }
    StreamResampler a, b;
    a.reset(44100.0, 48000.0, 2);
    b.reset(44100.0, 48000.0, 2);
    const std::vector<float> whole = run_resampler(&a, x, 2, {n_in});
    const std::vector<float> pieces = run_resampler(&b, x, 2, {1, 37, 4096, 999, 8191, 2});
    check("44.1 to 48 kHz: chunks of 1 to 8191 frames give the same frames as one chunk (count)",
          static_cast<double>(pieces.size()), static_cast<double>(whole.size()), 0);
    double worst = 0.0;
    for (size_t i = 0; i < std::min(whole.size(), pieces.size()); ++i)
        worst = std::max(worst, std::fabs(double{whole[i]} - pieces[i]));
    check("  ... and the same values (largest difference)", worst, 0.0, 0.0);
    check("frames out: ceil(44100 x 48000 / 44100)", static_cast<double>(whole.size() / 2), 48000, 0);
    double err1 = 0.0, err2 = 0.0;
    for (uint64_t m = 200; m + 200 < 48000; ++m) {  // the interior, away from the zeros before and after
        err1 = std::max(err1, std::fabs(whole[2 * m] - 0.5 * std::sin(2.0 * kPi * 1000.0 * m / 48000.0)));
        err2 = std::max(err2, std::fabs(whole[2 * m + 1] - 0.25 * std::cos(2.0 * kPi * 3000.0 * m / 48000.0)));
    }
    check("a 1 kHz sine of 0.5 resampled: largest error in the interior", err1, 0.0, 1e-4);
    check("a 3 kHz cosine of 0.25 on the second channel: largest error", err2, 0.0, 1e-4);
    std::vector<float> mono(n_in), ref;
    for (uint64_t k = 0; k < n_in; ++k) mono[k] = x[2 * k];
    std::string err;
    arb_resample(mono, 44100.0, 48000.0, 1u << 20, &ref, &err);
    double agree = 0.0;
    for (uint64_t m = 200; m + 200 < 48000; ++m) agree = std::max(agree, std::fabs(double{ref[m]} - whole[2 * m]));
    check("the short tables' resampler gives the same interior (largest difference)", agree, 0.0, 2e-6);
    {  // 96 to 48 kHz: a 35 kHz tone lies above the new Nyquist frequency and is removed
        std::vector<float> hi(96000);
        for (size_t k = 0; k < hi.size(); ++k) hi[k] = static_cast<float>(0.5 * std::sin(2.0 * kPi * 35000.0 * k / 96000.0));
        StreamResampler d;
        d.reset(96000.0, 48000.0, 1);
        const std::vector<float> y = run_resampler(&d, hi, 1, {3000});
        double s = 0.0;
        for (size_t m = 500; m + 500 < y.size(); ++m) s += double{y[m]} * y[m];
        const double rms = std::sqrt(s / static_cast<double>(y.size() - 1000));
        check("96 to 48 kHz: a 35 kHz tone of rms 0.354 left at below -80 dB of it (dB)",
              20.0 * std::log10(std::max(rms, 1e-12) / (0.5 / std::sqrt(2.0))), -100.0, 20.0);
    }
    {  // equal rates pass through unchanged
        StreamResampler e;
        e.reset(48000.0, 48000.0, 2);
        const std::vector<float> y = run_resampler(&e, x, 2, {333, 4096});
        double w = 0.0;
        for (size_t i = 0; i < x.size(); ++i) w = std::max(w, std::fabs(double{y[i]} - x[i]));
        check("equal rates: every frame unchanged (largest difference)", w + std::fabs(double(y.size()) - double(x.size())),
              0.0, 0.0);
    }
}

// The engine's render thread stood in for: reads frames from the player's ring, empties it for a flush.
struct FakeRender {
    SharedMapping m{};
    PlaybackHeader* h = nullptr;
    Ring ring{};
    bool open(const std::string& name) {
        char err[128];
        if (!shm_open_existing(&m, name.c_str(), err, sizeof(err))) return false;
        h = static_cast<PlaybackHeader*>(m.base);
        return playback_attach(m.base, m.bytes, &ring) == nullptr;
    }
    ~FakeRender() {
        if (m.base) shm_close(&m);
    }
    // Up to n frames (fewer if the ring holds fewer), appended to out.
    uint64_t take(uint64_t n, std::vector<float>* out) {
        const uint64_t rd = ring.counts->read_count.load(), wr = ring.counts->write_count.load();
        n = std::min(n, wr - rd);
        for (uint64_t k = 0; k < n; ++k) {
            const float* f = ring_frame(&ring, rd + k);
            out->insert(out->end(), f, f + ring.channels);
        }
        ring.counts->read_count.store(rd + n);
        return n;
    }
    bool flush_if_asked() {
        const uint64_t req = h->flush_request.load();
        if (req == h->flush_done.load()) return false;
        ring.counts->read_count.store(ring.counts->write_count.load());
        h->flush_done.store(req);
        return true;
    }
    // Everything until the end of file has been written and taken (or `most` frames), waiting for the feeder.
    void drain(std::vector<float>* out, uint64_t most = UINT64_MAX) {
        uint64_t got = 0;
        for (int idle = 0; idle < 400 && got < most;) {
            const uint64_t n = take(std::min<uint64_t>(4800, most - got), out);
            got += n;
            if (n == 0) {
                if (playback_eof_holds(h->eof.load(), h->flush_done.load()) &&
                    ring.counts->read_count.load() == ring.counts->write_count.load())
                    break;
                ++idle;
                std::this_thread::sleep_for(std::chrono::milliseconds(5));
            } else {
                idle = 0;
            }
        }
    }
};

void check_player(const fs::path& dir) {
    std::printf("the player's feeder, this program standing in for the render thread\n");
    // file A: 3 s of a ramp at 48 kHz, one channel; file B: 2 s of another ramp, one channel; file S: two channels
    const uint32_t fs = 48000;
    std::vector<float> a(3 * fs), b(2 * fs), st(2 * 2 * fs);
    for (size_t k = 0; k < a.size(); ++k) a[k] = static_cast<float>((k % 1000) * 1e-3);
    for (size_t k = 0; k < b.size(); ++k) b[k] = static_cast<float>(-1e-3 * (k % 777));
    for (size_t k = 0; k < st.size(); ++k) st[k] = static_cast<float>(k % 2 ? 0.25 : -0.5) * static_cast<float>((k / 2) % 50) * 0.02f;
    write_float_wav(dir / "a.wav", fs, 1, a);
    write_float_wav(dir / "b.wav", fs, 1, b);
    write_float_wav(dir / "s.wav", fs, 2, st);
    {
        StreamRequest req;
        req.out_rate = fs;
        req.channels = {{text(dir / "a.wav"), "a.wav", 0, 1.0, 1u}, {text(dir / "b.wav"), "b.wav", 0, 0.5, 2u}};
        std::string name, err;
        int64_t id = 0;
        StreamPlayerPtr p = sp_prepare(req, &name, &id, &err);
        check("two one-channel files on two channels: prepared (1 = yes)", p ? 1 : 0, 1, 0);
        if (!p) {
            std::printf("    (%s)\n", err.c_str());
            return;
        }
        FakeRender fr;
        check("  the mapping opens as the engine opens it (1 = yes)", fr.open(name) ? 1 : 0, 1, 0);
        check("  each channel's outputs and gain in the header", playback_mask(fr.h, 0) * 10 + playback_mask(fr.h, 1) +
              playback_gain(fr.h, 1), 12.5, 0);
        check("  about a second written ahead before the engine is told",
              static_cast<double>(fr.ring.counts->write_count.load()), fs, 0);
        sp_run(p.get());
        std::vector<float> y;
        fr.drain(&y);
        check("  frames played: the longer file's", static_cast<double>(y.size() / 2), static_cast<double>(a.size()), 0);
        double wa = 0.0, wb = 0.0;
        for (size_t k = 0; k < y.size() / 2; ++k) {
            wa = std::max(wa, std::fabs(double{y[2 * k]} - a[k]));
            wb = std::max(wb, std::fabs(double{y[2 * k + 1]} - (k < b.size() ? b[k] : 0.0f)));
        }
        check("  channel 1 is file A, frame for frame (largest difference)", wa, 0.0, 0.0);
        check("  channel 2 is file B, then silence after its end (largest difference)", wb, 0.0, 0.0);
        check("  the end of file is set once both have ended (1 = yes)", fr.h->eof.load() ? 1 : 0, 1, 0);
        const StreamStatusView v = sp_status(p.get());
        check("  the status: the longer file's length (s)", v.duration_s, 3.0, 1e-12);
        check("  the status: the position at the end (s)", v.position_s, 3.0, 1e-9);
        check("  the status: two files, the channels' files 0 and 1", v.files.size() * 100.0 + v.file_of[0] * 10 + v.file_of[1],
              201, 0);
        sp_set_channel(p.get(), 1, 0.25, 4u);
        check("  a channel's gain and outputs changed live (header)", playback_mask(fr.h, 1) + playback_gain(fr.h, 1), 4.25,
              0);
    }
    {  // both channels of a two-channel file, swapped, and a loop with a seek
        StreamRequest req;
        req.out_rate = fs;
        req.loop = true;
        req.channels = {{text(dir / "s.wav"), "s.wav", 1, 1.0, 1u}, {text(dir / "s.wav"), "s.wav", 0, 1.0, 2u}};
        std::string name, err;
        int64_t id = 0;
        StreamPlayerPtr p = sp_prepare(req, &name, &id, &err);
        check("a two-channel file's channels 2 and 1, looping: prepared (1 = yes)", p ? 1 : 0, 1, 0);
        if (!p) return;
        FakeRender fr;
        fr.open(name);
        sp_run(p.get());
        std::vector<float> y;
        fr.drain(&y, 5 * fs);  // 2.5 times the file's 2 s
        double w = 0.0;
        for (size_t k = 0; k < y.size() / 2; ++k) {
            const size_t j = k % (2 * fs);
            w = std::max({w, std::fabs(double{y[2 * k]} - st[2 * j + 1]), std::fabs(double{y[2 * k + 1]} - st[2 * j])});
        }
        check("  5 s played: the file looped twice and a half, frame for frame (largest difference)", w, 0.0, 0.0);
        check("  read once by the feeder: one file", static_cast<double>(sp_status(p.get()).files.size()), 1, 0);
        check("  the position wraps at the file's length (s)", sp_status(p.get()).position_s, 1.0, 1e-9);
        std::string serr;
        check("  a seek to 0.5 s is taken (1 = yes)", sp_seek(p.get(), 0.5, &serr) ? 1 : 0, 1, 0);
        for (int i = 0; i < 500 && !fr.flush_if_asked(); ++i) std::this_thread::sleep_for(std::chrono::milliseconds(2));
        for (int i = 0; i < 500 && sp_status(p.get()).state == "seeking"; ++i)
            std::this_thread::sleep_for(std::chrono::milliseconds(2));
        std::vector<float> z;
        fr.drain(&z, fs / 10);
        double ws = 0.0;
        for (size_t k = 0; k < z.size() / 2; ++k) ws = std::max(ws, std::fabs(double{z[2 * k]} - st[2 * (fs / 2 + k) + 1]));
        check("  after the seek the ring holds the file from 0.5 s (largest difference over 0.1 s)", ws, 0.0, 0.0);
        check("  the position after the seek (s)", sp_status(p.get()).position_s, 0.6, 1e-9);
    }
    {  // a seek while the file's end is in the ring (race_audit.md, RACE-1): the end of file is written again with the
       // seek's flush number, and the frames after the seek play to the file's end
        StreamRequest req;
        req.out_rate = fs;
        req.channels = {{text(dir / "b.wav"), "b.wav", 0, 1.0, 1u}};
        std::string name, err;
        int64_t id = 0;
        StreamPlayerPtr p = sp_prepare(req, &name, &id, &err);
        check("a 2 s file, all of it in the ring: prepared (1 = yes)", p ? 1 : 0, 1, 0);
        if (!p) return;
        FakeRender fr;
        fr.open(name);
        sp_run(p.get());
        for (int i = 0; i < 500 && fr.h->eof.load() == 0; ++i) std::this_thread::sleep_for(std::chrono::milliseconds(2));
        check("  the end of file before any seek (playback_eof_mark(0))", fr.h->eof.load(), 1, 0);
        std::string serr;
        check("  a seek to 1 s is taken (1 = yes)", sp_seek(p.get(), 1.0, &serr) ? 1 : 0, 1, 0);
        for (int i = 0; i < 500 && !fr.flush_if_asked(); ++i) std::this_thread::sleep_for(std::chrono::milliseconds(2));
        for (int i = 0; i < 500 && fr.h->eof.load() != playback_eof_mark(1); ++i)
            std::this_thread::sleep_for(std::chrono::milliseconds(2));
        check("  after the seek the end of file carries the seek's flush (playback_eof_mark(1))", fr.h->eof.load(), 2, 0);
        std::vector<float> z;
        fr.drain(&z);
        check("  the frames after the seek: the file from 1 s to its end", static_cast<double>(z.size()), fs, 0);
        double wz = 0.0;
        for (size_t k = 0; k < z.size() && fs + k < b.size(); ++k) wz = std::max(wz, std::fabs(double{z[k]} - b[fs + k]));
        check("  ... frame for frame (largest difference)", wz, 0.0, 0.0);
    }
    {  // refusals
        StreamRequest req;
        req.out_rate = 44100;
        req.rate_mode = ARB_RATE_REFUSE;
        req.channels = {{text(dir / "a.wav"), "a.wav", 0, 1.0, 1u}};
        std::string name, err;
        int64_t id = 0;
        check("a file at another rate is refused when asked to (1 = yes)", sp_prepare(req, &name, &id, &err) ? 0 : 1, 1, 0);
        check_text("  with the reason", err, "a.wav: its rate (48000 Hz) differs from the output's (44100 Hz)");
        req.rate_mode = ARB_RATE_RESAMPLE;
        req.channels = {{text(dir / "a.wav"), "a.wav", 1, 1.0, 1u}};
        check("a channel the file does not have is refused (1 = yes)", sp_prepare(req, &name, &id, &err) ? 0 : 1, 1, 0);
        check_text("  with the reason", err, "a.wav: channel 2 out of range (the file has 1)");
    }
}

}  // namespace

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);  // every line out before a crash
    const fs::path dir = fs::temp_directory_path() / "scm_arb_stream_check";
    std::error_code ec;
    fs::remove_all(dir, ec);
    fs::create_directories(dir, ec);
    check_formats(dir);
    check_pick();
    check_resampler();
    check_player(dir);
    fs::remove_all(dir, ec);
    std::printf("%d of %d checks failed\n", g_failures, g_checks);
    return g_failures ? 1 : 0;
}
