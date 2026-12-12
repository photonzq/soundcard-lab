// Long files played from disk through a streaming source (SRC_STREAM; framework plan, Section 48.2): the file's layout
// and a reader of its frames at any position, the picking of the channels the stream plays from a file's frames, and a
// resampler that keeps its state from one chunk to the next. Pure: no gateway lock and no engine, so that
// gateway/checks/arb_stream_check.cpp checks them directly; stream_play.cpp runs them on the feeder thread.
#pragma once

#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <string>
#include <utility>
#include <vector>

// A WAV or RF64 file (PCM 8, 16, 24 or 32 bit, IEEE float 32 or 64 bit, WAVE_FORMAT_EXTENSIBLE) or a recording (its
// sidecar .json and raw interleaved float32 .f32), as laid out on disk.
struct StreamFileInfo {
    std::string path;         // the file the frames are read from (the .f32 of a recording)
    std::string format;       // "WAV PCM16", "RF64 float32", "recording float32", ...
    uint32_t channels = 0;
    double sample_rate = 0.0;
    uint64_t frames = 0;
    uint64_t data_offset = 0;  // bytes from the file's start to frame 0
    uint32_t stride = 0;       // bytes per frame
    uint16_t tag = 0;          // 1 integer PCM, 3 IEEE float
    uint16_t bits = 0;
    std::string error;         // set when the probe fails
};

// Read the layout of a WAV/RF64 file or of a recording's sidecar (.json). Reads the headers only.
bool stream_probe(const std::string& path, StreamFileInfo* info);

// Frames of a probed file at any position. Not thread-safe; one per feeder.
class StreamFileReader {
public:
    StreamFileReader() = default;
    ~StreamFileReader();
    StreamFileReader(const StreamFileReader&) = delete;
    StreamFileReader& operator=(const StreamFileReader&) = delete;
    StreamFileReader(StreamFileReader&& o) noexcept : f_(o.f_), info_(std::move(o.info_)), raw_(std::move(o.raw_)) {
        o.f_ = nullptr;
    }
    StreamFileReader& operator=(StreamFileReader&& o) noexcept {
        if (this != &o) {
            close();
            f_ = o.f_;
            info_ = std::move(o.info_);
            raw_ = std::move(o.raw_);
            o.f_ = nullptr;
        }
        return *this;
    }
    bool open(const StreamFileInfo& info, std::string* err);
    void close();
    // Up to n frames from frame `pos`, every channel, interleaved, as float; returns the frames read (fewer at the end).
    uint64_t read(uint64_t pos, uint64_t n, std::vector<float>* out);
    const StreamFileInfo& info() const { return info_; }

private:
    std::FILE* f_ = nullptr;
    StreamFileInfo info_;
    std::vector<uint8_t> raw_;
};

// A file's channel as the page names it: "1", "2", ... (1-based) or "mix" (the mean of every channel). The value is
// 0-based, -1 for the mix; false for anything else.
bool stream_channel_parse(const std::string& s, int* channel);
std::string stream_channel_name(int channel);
// The columns `cols` (0-based file channels, -1 the mean of all) of `frames` interleaved frames of `in_channels`,
// interleaved in that order (out is resized); a channel the file does not have is silence.
void stream_pick(const float* in, uint64_t frames, uint32_t in_channels, const std::vector<int>& cols,
                 std::vector<float>* out);

// A Kaiser-windowed sinc resampler that keeps its state between calls (beta 9, a half-width of 24 samples of the lower
// rate, cutoff 0.96 of the lower Nyquist frequency, each output divided by the sum of its weights as arb_resample
// does). The kernel is tabulated at 512 points per input sample and interpolated linearly (an error near 1e-6 of a
// tap, about -120 dB). Output frame m lies at input position m fs_in / fs_out from the last reset; inputs before the
// reset are zeros. Equal rates pass the frames through unchanged.
class StreamResampler {
public:
    void reset(double fs_in, double fs_out, uint32_t channels);
    // Append input frames (interleaved).
    void push(const float* in, uint64_t frames);
    // No input follows: the frames past the last one are zeros, and outputs go up to the input's end.
    void finish();
    // Up to max_frames output frames (interleaved) that the inputs so far determine; returns how many were written.
    uint64_t pull(float* out, uint64_t max_frames);
    bool passthrough() const { return pass_; }
    double ratio() const { return ratio_; }  // fs_out / fs_in
    uint64_t outputs() const { return m_; }  // output frames produced since the reset

private:
    double tap(double x) const;  // the normalised kernel at x input samples from the centre
    bool pass_ = true;
    double ratio_ = 1.0, step_ = 1.0, half_ = 24.0, cutoff_ = 1.0;
    uint32_t channels_ = 1;
    std::vector<double> table_;  // the kernel at x = k / 512, k = 0 .. half * 512 + 1
    std::vector<float> hist_;    // input frames from absolute index base_ on (interleaved)
    uint64_t base_ = 0;          // the absolute input index of hist_[0] (the reset's zeros counted)
    uint64_t pushed_ = 0;        // absolute input frames held so far (base_ + frames in hist_)
    uint64_t lead_ = 0;          // zeros put before the first input frame (absolute index of input frame 0)
    uint64_t end_ = UINT64_MAX;  // the absolute index past the last input frame, once finish() was called
    uint64_t m_ = 0;             // the next output frame's number
};
