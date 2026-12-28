// Short arbitrary waveform decoding, resampling and preparation for SRC_TABLE (CMD_TABLE_LOAD = 46, SRK_TABLE = 13).
// Pure functions with no gateway lock or engine handle so gateway/checks/arb_table_check.cpp tests every format and
// rate-handling mode directly.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

enum ArbRateMode : int {
    ARB_RATE_RESAMPLE = 0,  // resample WAV/recording to the output stream's sample rate
    ARB_RATE_NATIVE = 1,    // play sample-for-sample at the output stream's rate (no resampling)
    ARB_RATE_REFUSE = 2,    // refuse when the file's rate differs from the output stream's rate
};

ArbRateMode arb_rate_mode_parse(const std::string& s, bool* ok = nullptr);
const char* arb_rate_mode_name(ArbRateMode m);

struct ArbDecoded {
    std::vector<float> samples;
    double sample_rate = 0.0;  // Hz, or 0 for rate-less text/CSV/preset tables
    uint32_t channels = 1;     // channel count of the source file
    std::string format;        // e.g. "WAV PCM16", "WAV float32", "CSV", "recording float32"
    std::string error;         // non-empty on failure
};

struct ArbPrepared {
    std::vector<float> samples;
    double source_rate = 0.0;
    double play_rate = 0.0;
    double peak = 0.0;      // peak magnitude of the prepared samples (1.0 when normalised and non-zero)
    double raw_peak = 0.0;  // peak magnitude before normalisation
    double rms = 0.0;       // rms of the prepared samples
    double crest = 0.0;     // peak / rms (0 when silent)
    bool normalized = false;
    bool resampled = false;
    std::string note;   // informational note (e.g. resampling or native rate mismatch)
    std::string error;  // non-empty on failure
};

// Decode a WAV or RF64 byte buffer (PCM 8/16/24/32, IEEE float 32/64, WAVE_FORMAT_EXTENSIBLE).
// channel: 0-based channel index, or -1 to mix all channels to mono.
// (The formats and their scaling to full scale = 1, with their sources, are in arb_table.cpp: Microsoft's
// WAVEFORMATEX and WAVEFORMATEXTENSIBLE, EBU Tech 3306 for RF64, and SciPy's scipy.io.wavfile as the open-source
// counterpart.)
bool arb_decode_wav(const uint8_t* data, size_t len, int channel, ArbDecoded* out);

// Decode a CSV or plain-text sample list (single-column, space/comma-separated line, or two-column time,value).
bool arb_decode_csv(const std::string& text, ArbDecoded* out);

// A table file's bytes as the decoders take them (framework_plan.md, Section 147.5, fix D): a WAV or RF64 file is read
// only up to the end of its fmt and data chunks, found from the chunks' headers, and refused unread, with the decoder's
// own reason, when its data holds more frames than a table takes or a chunk is missing; any other file is read whole.
// false with *error on a refusal or a file that cannot be read.
bool arb_read_table_file(const std::string& path, std::string* bytes, std::string* error);

// Decode a recorded stream from its sidecar JSON path in the recordings folder (channel: 0-based or -1 for mono mix).
bool arb_decode_recording(const std::string& sidecar_path, int channel, ArbDecoded* out);

// Kaiser-windowed sinc resampler (beta = 9, 24-tap half-width). Fails if the output would exceed max_out samples.
// It is band-limited interpolation as J. O. Smith III describes it ("Digital Audio Resampling Home Page", CCRMA,
// https://ccrma.stanford.edu/~jos/resample/): a Kaiser-windowed sinc evaluated at each output instant, its cutoff and
// time scale stretched by fs_out / fs_in when the rate goes down. The derivation of its constants is in
// arb_table.cpp.
bool arb_resample(const std::vector<float>& in, double fs_in, double fs_out, uint32_t max_out, std::vector<float>* out,
                  std::string* err);

// Apply rate_mode, length check (2 .. max_len), optional peak normalisation, and compute peak/rms/crest statistics.
bool arb_prepare(const ArbDecoded& dec, double device_fs, ArbRateMode rate_mode, bool normalize, uint32_t max_len,
                 ArbPrepared* out);

// Built-in test presets ("half_sine", "sinc", "harm13", "damped_sine", "chirp_burst", "dim30", "dim100", "jtest16",
// "jtest24"). The J-tests are 192-sample tables at fs (native), exact at their word length (plan Section 48.3).
// When `fs` is a positive multiple of 150 Hz, "dim30" and "dim100" generate an exact native-rate one-cycle table
// (sample_rate = fs) for O(1) playback; otherwise they fall back to a 2560-sample 150 Hz cycle table (sample_rate = 0).
// (150 Hz = gcd(3150 Hz, 15000 Hz), the common period of the DIM signal's square wave and sine; the fallback's 2560
// samples are a design choice.)
bool arb_preset(const std::string& name, ArbDecoded* out, double fs = 0.0);
