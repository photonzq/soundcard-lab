// Short arbitrary waveform decoding, resampling and preparation (arb_table.h).
#include "arb_table.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>

#include "gen_commands.h"
#include "record_files.h"

namespace {

constexpr double kPi = 3.14159265358979323846;
// Raw frame cap before resampling, so a multi-gigabyte file is refused before allocating gigabytes.
constexpr uint64_t kMaxRawFrames = 4194304;  // ~87 s at 48 kHz
// The longest table the resampler makes, the user's choice (notes/framework/framework_plan.md, Section 147.7):
// 2^26 samples, 256 MiB of floats (23 min at 48 kHz). A file that states a low rate made it long without bound: 4194304
// frames stated at 47 Hz resample at 48 kHz to 4.28e9 samples, 17 GB. A table played at its own rate keeps the 32-bit
// limit of plan Section 57.
constexpr uint32_t kMaxResampledTable = 1u << 26;

uint16_t rd16(const uint8_t* p) { return static_cast<uint16_t>(p[0]) | (static_cast<uint16_t>(p[1]) << 8); }
uint32_t rd32(const uint8_t* p) {
    return static_cast<uint32_t>(p[0]) | (static_cast<uint32_t>(p[1]) << 8) | (static_cast<uint32_t>(p[2]) << 16) |
           (static_cast<uint32_t>(p[3]) << 24);
}
uint64_t rd64(const uint8_t* p) { return static_cast<uint64_t>(rd32(p)) | (static_cast<uint64_t>(rd32(p + 4)) << 32); }

// Modified Bessel function of the first kind I0(x), series convergent to double precision.
double bessel_i0(double x) {
    double sum = 1.0, term = 1.0;
    const double h = 0.5 * x;
    for (int k = 1; k < 40; ++k) {
        term *= (h / k) * (h / k);
        sum += term;
        if (term < 1e-16 * sum) break;
    }
    return sum;
}

std::string fmt_rate(double r) {
    char buf[48];
    if (std::fabs(r - std::round(r)) < 1e-6)
        std::snprintf(buf, sizeof(buf), "%.0f Hz", std::round(r));
    else
        std::snprintf(buf, sizeof(buf), "%.2f Hz", r);
    return buf;
}

std::string fmt_duration(uint64_t n, double fs) {
    char buf[64];
    if (fs > 0.0) {
        std::snprintf(buf, sizeof(buf), "%.2f s (%llu samples)", static_cast<double>(n) / fs,
                      static_cast<unsigned long long>(n));
    } else {
        std::snprintf(buf, sizeof(buf), "%llu samples", static_cast<unsigned long long>(n));
    }
    return buf;
}

double decode_sample(const uint8_t* p, uint16_t tag, uint16_t bits) {
    if (tag == 1) {  // PCM integer
        if (bits == 8) return (static_cast<int>(p[0]) - 128) / 128.0;
        if (bits == 16) {
            const int16_t v = static_cast<int16_t>(rd16(p));
            return static_cast<double>(v) / 32768.0;
        }
        if (bits == 24) {
            int32_t v = static_cast<int32_t>(p[0]) | (static_cast<int32_t>(p[1]) << 8) |
                        (static_cast<int32_t>(p[2]) << 16);
            if (v & 0x800000) v |= ~0xFFFFFF;
            return static_cast<double>(v) / 8388608.0;
        }
        if (bits == 32) {
            const int32_t v = static_cast<int32_t>(rd32(p));
            return static_cast<double>(v) / 2147483648.0;
        }
    } else if (tag == 3) {  // IEEE float
        if (bits == 32) {
            float f = 0.0f;
            std::memcpy(&f, p, 4);
            return static_cast<double>(f);
        }
        if (bits == 64) {
            double d = 0.0;
            std::memcpy(&d, p, 8);
            return d;
        }
    }
    return 0.0;
}

}  // namespace

ArbRateMode arb_rate_mode_parse(const std::string& s, bool* ok) {
    if (ok) *ok = true;
    if (s == "resample" || s.empty()) return ARB_RATE_RESAMPLE;
    if (s == "native") return ARB_RATE_NATIVE;
    if (s == "refuse") return ARB_RATE_REFUSE;
    if (ok) *ok = false;
    return ARB_RATE_RESAMPLE;
}

const char* arb_rate_mode_name(ArbRateMode m) {
    switch (m) {
    case ARB_RATE_RESAMPLE: return "resample";
    case ARB_RATE_NATIVE: return "native";
    case ARB_RATE_REFUSE: return "refuse";
    default: return "resample";
    }
}

bool arb_decode_wav(const uint8_t* data, size_t len, int channel, ArbDecoded* out) {
    *out = ArbDecoded{};
    if (data == nullptr || len < 12) {
        out->error = "WAV file is too short";
        return false;
    }
    const bool is_riff = std::memcmp(data, "RIFF", 4) == 0;
    const bool is_rf64 = std::memcmp(data, "RF64", 4) == 0;
    if ((!is_riff && !is_rf64) || std::memcmp(data + 8, "WAVE", 4) != 0) {
        out->error = "not a WAV or RF64 file";
        return false;
    }
    uint64_t ds64_data_size = 0;
    bool have_fmt = false, have_data = false;
    uint16_t format_tag = 0, channels = 0, bits = 0, block_align = 0;
    uint32_t sample_rate = 0;
    const uint8_t* pcm = nullptr;
    uint64_t pcm_bytes = 0;

    size_t pos = 12;
    while (pos + 8 <= len) {
        const uint8_t* id = data + pos;
        uint64_t sz = rd32(data + pos + 4);
        pos += 8;
        if (is_rf64 && sz == 0xFFFFFFFFu && std::memcmp(id, "data", 4) == 0 && ds64_data_size > 0)
            sz = ds64_data_size;
        // the size against the bytes left (pos <= len here): pos + sz could wrap past 2^64 for a ds64 data size near it
        // and lead the walk back to this chunk for ever (framework_plan.md, Section 147.5, fix C)
        if (sz > len - pos) {
            if (std::memcmp(id, "data", 4) == 0 && pos < len) {
                sz = len - pos;  // tolerate truncated trailing data size if bytes exist
            } else {
                out->error = "WAV chunk extends past end of file";
                return false;
            }
        }
        if (std::memcmp(id, "ds64", 4) == 0 && sz >= 24) {
            ds64_data_size = rd64(data + pos + 8);
        } else if (std::memcmp(id, "fmt ", 4) == 0) {
            if (sz < 16) {
                out->error = "WAV fmt chunk is too short";
                return false;
            }
            format_tag = rd16(data + pos + 0);
            channels = rd16(data + pos + 2);
            sample_rate = rd32(data + pos + 4);
            block_align = rd16(data + pos + 12);
            bits = rd16(data + pos + 14);
            if (format_tag == 0xFFFEu) {  // WAVE_FORMAT_EXTENSIBLE
                if (sz < 40) {
                    out->error = "WAV extensible fmt chunk is too short";
                    return false;
                }
                const uint16_t sub = rd16(data + pos + 24);
                static const uint8_t kGuidTail[14] = {0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x80,
                                                      0x00, 0x00, 0xAA, 0x00, 0x38, 0x9B, 0x71};
                if ((sub != 1 && sub != 3) || std::memcmp(data + pos + 26, kGuidTail, 14) != 0) {
                    out->error = "unsupported WAV extensible subformat";
                    return false;
                }
                format_tag = sub;
            }
            have_fmt = true;
        } else if (std::memcmp(id, "data", 4) == 0) {
            pcm = data + pos;
            pcm_bytes = sz;
            have_data = true;
        }
        pos += static_cast<size_t>(sz);
        if (sz & 1u) ++pos;  // RIFF word-alignment padding
    }

    if (!have_fmt || !have_data) {
        out->error = "WAV file is missing fmt or data chunk";
        return false;
    }
    if (channels == 0 || sample_rate == 0) {
        out->error = "WAV has zero channels or sample rate";
        return false;
    }
    const bool ok_pcm = format_tag == 1 && (bits == 8 || bits == 16 || bits == 24 || bits == 32);
    const bool ok_flt = format_tag == 3 && (bits == 32 || bits == 64);
    if (!ok_pcm && !ok_flt) {
        out->error = "unsupported WAV sample format (need PCM 8/16/24/32 or float 32/64)";
        return false;
    }
    const uint32_t bps = bits / 8;
    const uint32_t stride = block_align >= channels * bps ? block_align : channels * bps;
    const uint64_t frames = pcm_bytes / stride;
    if (frames < 2) {
        out->error = "WAV has fewer than 2 samples";
        return false;
    }
    if (frames > kMaxRawFrames) {
        out->error = "WAV is too long for short arb (" + fmt_duration(frames, sample_rate) + ")";
        return false;
    }
    if (channel >= static_cast<int>(channels) || channel < -1) {
        out->error = "channel " + std::to_string(channel + 1) + " out of range (file has " +
                     std::to_string(channels) + ")";
        return false;
    }

    out->samples.resize(static_cast<size_t>(frames));
    for (uint64_t i = 0; i < frames; ++i) {
        const uint8_t* fptr = pcm + i * stride;
        double v = 0.0;
        if (channel < 0) {
            for (uint32_t c = 0; c < channels; ++c) v += decode_sample(fptr + c * bps, format_tag, bits);
            v /= static_cast<double>(channels);
        } else {
            v = decode_sample(fptr + static_cast<uint32_t>(channel) * bps, format_tag, bits);
        }
        if (!std::isfinite(v)) {
            out->samples.clear();
            out->error = "WAV contains a non-finite sample";
            return false;
        }
        out->samples[static_cast<size_t>(i)] = static_cast<float>(v);
    }
    out->sample_rate = static_cast<double>(sample_rate);
    out->channels = channels;
    out->format = std::string(is_rf64 ? "RF64 " : "WAV ") + (format_tag == 3 ? "float" : "PCM") + std::to_string(bits);
    return true;
}

namespace {

// A file opened by its UTF-8 name (Windows: through its wide name), sought and read at 64-bit positions.
std::FILE* open_utf8(const std::string& path) {
#ifdef _WIN32
    return _wfopen(fs_path(path).c_str(), L"rb");
#else
    return std::fopen(path.c_str(), "rb");
#endif
}
bool read_at64(std::FILE* f, uint64_t pos, void* buf, size_t n) {
#ifdef _WIN32
    if (_fseeki64(f, static_cast<long long>(pos), SEEK_SET) != 0) return false;
#else
    if (fseeko(f, static_cast<off_t>(pos), SEEK_SET) != 0) return false;
#endif
    return std::fread(buf, 1, n, f) == n;
}

}  // namespace

bool arb_read_table_file(const std::string& path, std::string* bytes, std::string* error) {
    std::error_code ec;
    const uint64_t size = std::filesystem::file_size(fs_path(path), ec);
    std::FILE* f = ec ? nullptr : open_utf8(path);
    if (f == nullptr) {
        *error = "could not read file";
        return false;
    }
    uint8_t h[16];
    uint64_t extent = size;  // what is read: the whole file, unless it is a WAV or RF64 file
    if (size >= 12 && read_at64(f, 0, h, 12) &&
        (std::memcmp(h, "RIFF", 4) == 0 || std::memcmp(h, "RF64", 4) == 0) && std::memcmp(h + 8, "WAVE", 4) == 0) {
        const bool rf64 = std::memcmp(h, "RF64", 4) == 0;
        uint64_t pos = 12, ds64_data = 0, data_bytes = 0, end = 12;
        uint32_t rate = 0, stride = 0;
        bool have_fmt = false, have_data = false;
        while (pos + 8 <= size && !(have_fmt && have_data)) {
            if (!read_at64(f, pos, h, 8)) break;
            const uint64_t body = pos + 8;
            uint64_t sz = rd32(h + 4);
            if (std::memcmp(h, "ds64", 4) == 0 && sz >= 24) {
                if (read_at64(f, body, h, 16)) ds64_data = rd64(h + 8);
            } else if (std::memcmp(h, "fmt ", 4) == 0 && sz >= 16) {
                if (read_at64(f, body, h, 16)) {
                    const uint32_t channels = rd16(h + 2), bits = rd16(h + 14), align = rd16(h + 12);
                    rate = rd32(h + 4);
                    stride = std::max<uint32_t>(align, channels * (bits / 8));
                    have_fmt = true;
                }
            } else if (std::memcmp(h, "data", 4) == 0) {
                if (rf64 && sz == 0xFFFFFFFFu && ds64_data > 0) sz = ds64_data;
                data_bytes = std::min<uint64_t>(sz, size - body);  // a trailing data size may say more than there is
                have_data = true;
            }
            if (sz > size - body) sz = size - body;  // against the bytes left, so that no size can wrap the walk
            end = std::max(end, body + sz);
            pos = body + sz + (sz & 1u);
        }
        if (!have_fmt || !have_data) {
            std::fclose(f);
            *error = "WAV file is missing fmt or data chunk";
            return false;
        }
        if (stride > 0 && data_bytes / stride > kMaxRawFrames) {
            std::fclose(f);
            *error = "WAV is too long for short arb (" + fmt_duration(data_bytes / stride, rate) + ")";
            return false;
        }
        extent = std::min(size, end);
    }
    bytes->assign(static_cast<size_t>(extent), '\0');
    const bool ok = extent == 0 || read_at64(f, 0, bytes->data(), static_cast<size_t>(extent));
    std::fclose(f);
    if (!ok) {
        *error = "could not read file";
        return false;
    }
    return true;
}

bool arb_decode_csv(const std::string& text, ArbDecoded* out) {
    *out = ArbDecoded{};
    std::vector<std::vector<double>> rows;
    size_t pos = 0;
    while (pos < text.size()) {
        size_t eol = text.find('\n', pos);
        if (eol == std::string::npos) eol = text.size();
        std::string line = text.substr(pos, eol - pos);
        pos = eol < text.size() ? eol + 1 : text.size();
        // Strip comments starting with # or % or //
        const size_t cpos = line.find_first_of("#%");
        if (cpos != std::string::npos) line.resize(cpos);
        const size_t spos = line.find("//");
        if (spos != std::string::npos) line.resize(spos);
        // Replace commas and semicolons with spaces and parse doubles.
        for (char& c : line)
            if (c == ',' || c == ';' || c == '\t' || c == '\r') c = ' ';
        const char* p = line.c_str();
        while (*p && std::isspace(static_cast<unsigned char>(*p))) ++p;
        if (*p == 0) continue;
        std::vector<double> vals;
        bool bad = false;
        while (*p) {
            while (*p && std::isspace(static_cast<unsigned char>(*p))) ++p;
            if (*p == 0) break;
            char* end = nullptr;
            const double v = std::strtod(p, &end);
            if (end == p || !std::isfinite(v)) {
                bad = true;
                break;
            }
            vals.push_back(v);
            p = end;
        }
        if (bad) {
            // Skip non-numeric header lines before data starts; fail if bad text appears mid-data.
            if (rows.empty()) continue;
            out->error = "text contains non-numeric or non-finite values";
            return false;
        }
        if (!vals.empty()) rows.push_back(std::move(vals));
        if (rows.size() > kMaxArbTable) {
            out->error = "too many rows (short arb holds up to " + std::to_string(kMaxArbTable) + " samples)";
            return false;
        }
    }
    if (rows.empty()) {
        out->error = "no numeric samples found";
        return false;
    }
    // Detect two-column (time/index, value) table: at least 2 rows, every row has 2 columns, column 0 strictly rising.
    bool two_col = rows.size() >= 2;
    for (size_t i = 0; two_col && i < rows.size(); ++i) {
        if (rows[i].size() != 2) two_col = false;
        if (i > 0 && !(rows[i][0] > rows[i - 1][0])) two_col = false;
    }
    if (two_col) {
        out->samples.resize(rows.size());
        for (size_t i = 0; i < rows.size(); ++i) out->samples[i] = static_cast<float>(rows[i][1]);
        out->format = "CSV (2-column)";
    } else {
        for (const auto& r : rows) {
            for (double v : r) {
                if (out->samples.size() >= kMaxArbTable) {
                    out->samples.clear();
                    out->error = "too many samples (short arb holds up to " + std::to_string(kMaxArbTable) + ")";
                    return false;
                }
                out->samples.push_back(static_cast<float>(v));
            }
        }
        out->format = "CSV/text";
    }
    if (out->samples.size() < 2) {
        out->samples.clear();
        out->error = "need at least 2 samples";
        return false;
    }
    out->sample_rate = 0.0;
    out->channels = 1;
    return true;
}

bool arb_decode_recording(const std::string& sidecar_path, int channel, ArbDecoded* out) {
    *out = ArbDecoded{};
    const auto doc = rec_read_json(sidecar_path);
    yyjson_val* root = doc ? yyjson_doc_get_root(doc.get()) : nullptr;
    if (root == nullptr || !yyjson_is_obj(root)) {
        out->error = "could not read recording metadata";
        return false;
    }
    const double rate = yyjson_get_num(yyjson_obj_get(root, "rate"));
    const uint64_t ch = yyjson_get_uint(yyjson_obj_get(root, "channels"));
    yyjson_val* files = yyjson_obj_get(root, "files");
    const char* sname = files ? yyjson_get_str(yyjson_obj_get(files, "samples")) : nullptr;
    if (!(rate > 0.0) || ch == 0 || ch > 64 || sname == nullptr || sname[0] == 0) {
        out->error = "recording metadata is incomplete";
        return false;
    }
    if (channel >= static_cast<int>(ch) || channel < -1) {
        out->error = "channel " + std::to_string(channel + 1) + " out of range (recording has " +
                     std::to_string(ch) + ")";
        return false;
    }
    const std::string folder = path_parent(sidecar_path);
    const std::string spath = rec_local_file(folder, sname);
    if (spath.empty()) {
        out->error = "recording sample file path is invalid";
        return false;
    }
    FILE* f = std::fopen(spath.c_str(), "rb");
    if (f == nullptr) {
        out->error = "could not open recording sample file";
        return false;
    }
    std::fseek(f, 0, SEEK_END);
    const long long fsize = std::ftell(f);
    std::fseek(f, 0, SEEK_SET);
    if (fsize < 0) {
        std::fclose(f);
        out->error = "could not size recording sample file";
        return false;
    }
    const uint64_t frame_bytes = ch * sizeof(float);
    const uint64_t frames = static_cast<uint64_t>(fsize) / frame_bytes;
    if (frames < 2) {
        std::fclose(f);
        out->error = "recording has fewer than 2 samples";
        return false;
    }
    if (frames > kMaxRawFrames) {
        std::fclose(f);
        out->error = "recording is too long for short arb (" + fmt_duration(frames, rate) + ")";
        return false;
    }
    std::vector<float> buf(static_cast<size_t>(frames * ch));
    const size_t got = std::fread(buf.data(), sizeof(float), buf.size(), f);
    std::fclose(f);
    const size_t actual_frames = got / static_cast<size_t>(ch);
    if (actual_frames < 2) {
        out->error = "recording could not be read";
        return false;
    }
    out->samples.resize(actual_frames);
    for (size_t i = 0; i < actual_frames; ++i) {
        double v = 0.0;
        if (channel < 0) {
            for (uint64_t c = 0; c < ch; ++c) v += buf[i * static_cast<size_t>(ch) + static_cast<size_t>(c)];
            v /= static_cast<double>(ch);
        } else {
            v = buf[i * static_cast<size_t>(ch) + static_cast<size_t>(channel)];
        }
        if (!std::isfinite(v)) {
            out->samples.clear();
            out->error = "recording contains a non-finite sample";
            return false;
        }
        out->samples[i] = static_cast<float>(v);
    }
    out->sample_rate = rate;
    out->channels = static_cast<uint32_t>(ch);
    out->format = "recording float32";
    return true;
}

bool arb_resample(const std::vector<float>& in, double fs_in, double fs_out, uint32_t max_out, std::vector<float>* out,
                  std::string* err) {
    out->clear();
    if (in.size() < 2 || !(fs_in > 0.0) || !(fs_out > 0.0)) {
        if (err) *err = "invalid resampling inputs";
        return false;
    }
    if (std::fabs(fs_in - fs_out) < 0.5) {
        if (in.size() > max_out) {
            if (err) *err = "waveform is too long (" + fmt_duration(in.size(), fs_out) + "; max " +
                            fmt_duration(max_out, fs_out) + ")";
            return false;
        }
        *out = in;
        return true;
    }
    const double ratio = fs_out / fs_in;
    const double exact_out = static_cast<double>(in.size()) * ratio;
    const uint64_t n_out = std::max<uint64_t>(2, static_cast<uint64_t>(std::llround(exact_out)));
    if (n_out > max_out) {
        if (err) *err = "resampled waveform is too long (" + fmt_duration(n_out, fs_out) + "; max " +
                        fmt_duration(max_out, fs_out) + ")";
        return false;
    }
    // Kaiser-windowed sinc interpolation, beta = 9 (~90 dB stopband), half-width M = 24 input taps (scaled when downsampling).
    constexpr double kBeta = 9.0;
    const double inv_i0 = 1.0 / bessel_i0(kBeta);
    const double cutoff = std::min(1.0, ratio) * 0.96;  // normalised to fs_in / 2
    const double half_w = 24.0 / std::min(1.0, ratio);
    const int64_t n_in = static_cast<int64_t>(in.size());
    out->resize(static_cast<size_t>(n_out));
    for (uint64_t o = 0; o < n_out; ++o) {
        const double center = static_cast<double>(o) / ratio;
        const int64_t i0 = std::max<int64_t>(0, static_cast<int64_t>(std::ceil(center - half_w)));
        const int64_t i1 = std::min<int64_t>(n_in - 1, static_cast<int64_t>(std::floor(center + half_w)));
        double sum = 0.0, wsum = 0.0;
        for (int64_t i = i0; i <= i1; ++i) {
            const double dx = center - static_cast<double>(i);
            const double u = dx / half_w;
            const double arg = 1.0 - u * u;
            if (arg <= 0.0) continue;
            const double win = bessel_i0(kBeta * std::sqrt(arg)) * inv_i0;
            const double sarg = kPi * cutoff * dx;
            const double sinc = std::fabs(sarg) < 1e-12 ? 1.0 : std::sin(sarg) / sarg;
            const double w = win * sinc * cutoff;
            sum += w * static_cast<double>(in[static_cast<size_t>(i)]);
            wsum += w;
        }
        (*out)[static_cast<size_t>(o)] = static_cast<float>(wsum > 1e-12 ? sum / wsum : 0.0);
    }
    return true;
}

bool arb_prepare(const ArbDecoded& dec, double device_fs, ArbRateMode rate_mode, bool normalize, uint32_t max_len,
                 ArbPrepared* out) {
    *out = ArbPrepared{};
    if (!dec.error.empty()) {
        out->error = dec.error;
        return false;
    }
    if (dec.samples.size() < 2) {
        out->error = "need at least 2 samples";
        return false;
    }
    out->source_rate = dec.sample_rate;
    out->play_rate = device_fs > 0.0 ? device_fs : dec.sample_rate;

    const bool has_rates = dec.sample_rate > 0.0 && device_fs > 0.0;
    const bool mismatch = has_rates && std::fabs(dec.sample_rate - device_fs) > 0.5;
    if (mismatch) {
        if (rate_mode == ARB_RATE_REFUSE) {
            out->error = "file rate " + fmt_rate(dec.sample_rate) + " does not match output " + fmt_rate(device_fs);
            return false;
        }
        if (rate_mode == ARB_RATE_RESAMPLE) {
            std::string rerr;
            if (!arb_resample(dec.samples, dec.sample_rate, device_fs, std::min(max_len, kMaxResampledTable),
                              &out->samples, &rerr)) {
                out->error = rerr;
                return false;
            }
            out->resampled = true;
            out->note = "resampled " + fmt_rate(dec.sample_rate) + " to " + fmt_rate(device_fs);
        } else {
            if (dec.samples.size() > max_len) {
                out->error = "waveform is too long (" + fmt_duration(dec.samples.size(), device_fs) + "; max " +
                             fmt_duration(max_len, device_fs) + ")";
                return false;
            }
            out->samples = dec.samples;
            out->note = "file is " + fmt_rate(dec.sample_rate) + ", played natively at " + fmt_rate(device_fs);
        }
    } else {
        if (dec.samples.size() > max_len) {
            out->error = "waveform is too long (" + fmt_duration(dec.samples.size(), out->play_rate) + "; max " +
                         fmt_duration(max_len, out->play_rate) + ")";
            return false;
        }
        out->samples = dec.samples;
    }

    double pk = 0.0, sq = 0.0;
    for (float v : out->samples) {
        const double a = std::fabs(static_cast<double>(v));
        if (a > pk) pk = a;
        sq += static_cast<double>(v) * static_cast<double>(v);
    }
    out->raw_peak = pk;
    if (normalize && pk > 0.0) {
        const double scale = 1.0 / pk;
        for (float& v : out->samples) v = static_cast<float>(static_cast<double>(v) * scale);
        out->normalized = true;
        out->peak = 1.0;
        out->rms = std::sqrt(sq / static_cast<double>(out->samples.size())) * scale;
    } else {
        out->normalized = false;
        out->peak = pk;
        out->rms = std::sqrt(sq / static_cast<double>(out->samples.size()));
    }
    out->crest = out->rms > 0.0 ? out->peak / out->rms : 0.0;
    return true;
}

bool arb_preset(const std::string& name, ArbDecoded* out, double fs) {
    *out = ArbDecoded{};
    out->sample_rate = 0.0;
    out->channels = 1;
    out->format = "preset";
    if (name == "half_sine") {
        const size_t N = 256;
        out->samples.resize(N);
        for (size_t i = 0; i < N; ++i) out->samples[i] = static_cast<float>(std::sin(kPi * i / N));
        return true;
    }
    if (name == "harm13") {
        const size_t N = 256;
        out->samples.resize(N);
        for (size_t i = 0; i < N; ++i) {
            const double th = 2.0 * kPi * i / N;
            out->samples[i] = static_cast<float>(std::sin(th) + (1.0 / 3.0) * std::sin(3.0 * th));
        }
        return true;
    }
    if (name == "sinc") {
        const size_t N = 512;
        out->samples.resize(N);
        const double mid = 0.5 * (N - 1);
        for (size_t i = 0; i < N; ++i) {
            const double u = (static_cast<double>(i) - mid) / (N / 16.0);
            const double s = std::fabs(u) < 1e-12 ? 1.0 : std::sin(kPi * u) / (kPi * u);
            const double w = 0.5 - 0.5 * std::cos(2.0 * kPi * i / (N - 1));
            out->samples[i] = static_cast<float>(s * w);
        }
        return true;
    }
    if (name == "damped_sine") {
        const size_t N = 512;
        out->samples.resize(N);
        for (size_t i = 0; i < N; ++i) {
            const double t = static_cast<double>(i) / N;
            out->samples[i] = static_cast<float>(std::exp(-5.0 * t) * std::sin(2.0 * kPi * 8.0 * t));
        }
        return true;
    }
    if (name == "chirp_burst") {
        const size_t N = 1024;
        out->samples.resize(N);
        for (size_t i = 0; i < N; ++i) {
            const double t = static_cast<double>(i) / (N - 1);
            const double w = 0.5 - 0.5 * std::cos(2.0 * kPi * t);
            const double ph = 2.0 * kPi * (2.0 * t + 14.0 * t * t);
            out->samples[i] = static_cast<float>(w * std::sin(ph));
        }
        return true;
    }
    if (name == "dim30" || name == "dim100") {
        // 3.15 kHz square wave through a single-pole low-pass at 30 kHz (DIM 30) or 100 kHz (DIM 100), plus a 15 kHz
        // sine at 1/4 amplitude. gcd(3150, 15000) = 150 Hz, so one 150 Hz cycle holds 21 square cycles and 100 sine
        // cycles. Every standard audio rate (44.1, 48, 88.2, 96, 176.4, 192, 384 kHz) is an exact multiple of 150 Hz,
        // giving an exact N = fs / 150 native loop table with O(1) lookup per frame and zero render-thread overhead.
        // For non-multiple rates (or fs <= 0), fall back to a 2560-sample rate-less cycle table played at 150 Hz.
        size_t N = 2560;
        double f_max = 192000.0;
        if (fs >= 32000.0) {
            const double cycles = fs / 150.0;
            const double rounded = std::round(cycles);
            if (std::fabs(cycles - rounded) < 1e-6 && rounded >= 64.0 && rounded <= static_cast<double>(kMaxArbTable)) {
                N = static_cast<size_t>(rounded);
                out->sample_rate = fs;
                f_max = 0.495 * fs;
            }
        }
        const double fc = (name == "dim30") ? 30000.0 : 100000.0;
        const int kq = 21, ks = 100;
        std::vector<double> acc(N, 0.0);
        for (int h = 1; static_cast<size_t>(h * kq) <= (N - 1) / 2 && 3150.0 * h < f_max; h += 2) {
            const double f = 3150.0 * h;
            const double r = f / fc;
            const double mag = 1.0 / std::sqrt(1.0 + r * r);
            const double ph = -std::atan(r);
            const double amp = (4.0 / (kPi * h)) * mag;
            for (size_t i = 0; i < N; ++i) acc[i] += amp * std::sin(2.0 * kPi * h * kq * i / N + ph);
        }
        const bool include_sine = static_cast<size_t>(ks) <= (N - 1) / 2 && 15000.0 < f_max;
        out->samples.resize(N);
        for (size_t i = 0; i < N; ++i) {
            const double s15 = include_sine ? 0.25 * std::sin(2.0 * kPi * ks * i / N) : 0.0;
            out->samples[i] = static_cast<float>(acc[i] + s15);
        }
        return true;
    }
    if (name == "jtest16" || name == "jtest24") {
        // The J-test (Dunn and Dennis, AES preprint 3868, 1994, Section 2.6, printed page 4; plan Section 48.3): a square
        // wave of period 4 samples, C00000 C00000 400000 400000 in 24-bit words, i.e. -A, -A, +A, +A with A half of full
        // scale (2^(bits-2) LSB), whose samples are those of a sine at fs/4 of peak A sqrt 2, -3.01 dBFS; plus a square
        // wave of one LSB of the word length at fs/192, 0 for 96 samples and -1 for the next 96, so that the second half
        // reads BFFFFF BFFFFF 3FFFFF 3FFFFF and the 22 low bits of every word change together at fs/192. One period is 192
        // samples at any rate, so it plays natively (sample_rate = fs). Each value is exact in float32 (0.5 - 2^-23 needs 24
        // significant bits), so a device of that word length receives it bit for bit.
        const int bits = name == "jtest16" ? 16 : 24;
        const double lsb = std::ldexp(1.0, -(bits - 1));
        const size_t N = 192;
        out->samples.resize(N);
        for (size_t i = 0; i < N; ++i) {
            const double high = (i % 4) < 2 ? -0.5 : 0.5;
            const double low = i < N / 2 ? 0.0 : -lsb;
            out->samples[i] = static_cast<float>(high + low);
        }
        out->sample_rate = fs > 0.0 ? fs : 48000.0;
        out->format = bits == 16 ? "preset (J-test, 16 bit)" : "preset (J-test, 24 bit)";
        return true;
    }
    out->error = "unknown preset: " + name;
    return false;
}
