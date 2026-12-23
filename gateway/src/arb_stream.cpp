#include "arb_stream.h"

#include <algorithm>
#include <cmath>
#include <cstring>

#include "record_files.h"

namespace {

constexpr double kPi = 3.14159265358979323846;
constexpr int kTablePerSample = 512;
// The rates a played file may state, the user's choice (notes/framework/framework_plan.md, Section 147.5, fix C):
// StreamResampler sizes its history and its table from the ratio of the rates, about 2.6 million entries for 10 MHz
// played at 48 kHz, where a rate of 1e300 or 4294967295 Hz asked for no size or for gigabytes under the gateway's lock.
constexpr double kMinFileRate = 1.0;   // Hz
constexpr double kMaxFileRate = 1e7;   // Hz

uint16_t rd16(const uint8_t* p) { return static_cast<uint16_t>(p[0] | (p[1] << 8)); }
uint32_t rd32(const uint8_t* p) {
    return static_cast<uint32_t>(p[0]) | (static_cast<uint32_t>(p[1]) << 8) | (static_cast<uint32_t>(p[2]) << 16) |
           (static_cast<uint32_t>(p[3]) << 24);
}
uint64_t rd64(const uint8_t* p) { return static_cast<uint64_t>(rd32(p)) | (static_cast<uint64_t>(rd32(p + 4)) << 32); }

// A file opened by its UTF-8 name (Windows: through its wide name, so that any character works).
std::FILE* open_read(const std::string& path) {
#ifdef _WIN32
    return _wfopen(fs_path(path).c_str(), L"rb");
#else
    return std::fopen(path.c_str(), "rb");
#endif
}

bool seek64(std::FILE* f, uint64_t pos) {
#ifdef _WIN32
    return _fseeki64(f, static_cast<long long>(pos), SEEK_SET) == 0;
#else
    return fseeko(f, static_cast<off_t>(pos), SEEK_SET) == 0;
#endif
}

bool size64(std::FILE* f, uint64_t* size) {
#ifdef _WIN32
    if (_fseeki64(f, 0, SEEK_END) != 0) return false;
    const long long s = _ftelli64(f);
#else
    if (fseeko(f, 0, SEEK_END) != 0) return false;
    const long long s = static_cast<long long>(ftello(f));
#endif
    if (s < 0) return false;
    *size = static_cast<uint64_t>(s);
    return true;
}

bool read_at(std::FILE* f, uint64_t pos, void* buf, size_t n) {
    return seek64(f, pos) && std::fread(buf, 1, n, f) == n;
}

double bessel_i0(double x) {
    double sum = 1.0, term = 1.0;
    const double h = 0.5 * x;
    for (int k = 1; k < 60; ++k) {
        term *= (h / k) * (h / k);
        sum += term;
        if (term < 1e-17 * sum) break;
    }
    return sum;
}

bool probe_recording(const std::string& sidecar, StreamFileInfo* info) {
    const auto doc = rec_read_json(sidecar);
    yyjson_val* root = doc ? yyjson_doc_get_root(doc.get()) : nullptr;
    if (root == nullptr || !yyjson_is_obj(root)) {
        info->error = "could not read the recording's description";
        return false;
    }
    const double rate = yyjson_get_num(yyjson_obj_get(root, "rate"));
    const uint64_t ch = yyjson_get_uint(yyjson_obj_get(root, "channels"));
    yyjson_val* files = yyjson_obj_get(root, "files");
    const char* sname = files ? yyjson_get_str(yyjson_obj_get(files, "samples")) : nullptr;
    if (!(rate > 0.0) || ch == 0 || ch > 64 || sname == nullptr || sname[0] == 0) {
        info->error = "the recording's description is incomplete";
        return false;
    }
    if (!(rate >= kMinFileRate && rate <= kMaxFileRate)) {
        info->error = "the recording's rate is outside 1 Hz to 10 MHz";
        return false;
    }
    const std::string spath = rec_local_file(path_parent(sidecar), sname);
    std::FILE* f = spath.empty() ? nullptr : open_read(spath);
    uint64_t size = 0;
    if (f == nullptr || !size64(f, &size)) {
        if (f) std::fclose(f);
        info->error = "could not open the recording's samples";
        return false;
    }
    std::fclose(f);
    info->path = spath;
    info->format = "recording float32";
    info->channels = static_cast<uint32_t>(ch);
    info->sample_rate = rate;
    info->tag = 3;
    info->bits = 32;
    info->stride = static_cast<uint32_t>(4 * ch);
    info->data_offset = 0;
    info->frames = size / info->stride;
    if (info->frames < 2) {
        info->error = "the recording holds fewer than 2 frames";
        return false;
    }
    return true;
}

bool probe_wav(const std::string& path, StreamFileInfo* info) {
    std::FILE* f = open_read(path);
    if (f == nullptr) {
        info->error = "could not open the file";
        return false;
    }
    struct Closer {
        std::FILE* f;
        ~Closer() { std::fclose(f); }
    } closer{f};
    uint64_t size = 0;
    uint8_t h[40];
    if (!size64(f, &size) || size < 12 || !read_at(f, 0, h, 12)) {
        info->error = "the file is too short for a WAV file";
        return false;
    }
    const bool riff = std::memcmp(h, "RIFF", 4) == 0, rf64 = std::memcmp(h, "RF64", 4) == 0;
    if ((!riff && !rf64) || std::memcmp(h + 8, "WAVE", 4) != 0) {
        info->error = "not a WAV or RF64 file";
        return false;
    }
    uint64_t pos = 12, ds64_data = 0, data_bytes = 0;
    bool have_fmt = false, have_data = false;
    uint16_t tag = 0, channels = 0, bits = 0, align = 0;
    uint32_t rate = 0;
    while (pos + 8 <= size) {
        if (!read_at(f, pos, h, 8)) break;
        const uint32_t sz32 = rd32(h + 4);
        const uint64_t body = pos + 8;
        uint64_t sz = sz32;
        if (std::memcmp(h, "ds64", 4) == 0 && sz >= 24) {
            uint8_t d[24];
            if (read_at(f, body, d, 24)) ds64_data = rd64(d + 8);
        } else if (std::memcmp(h, "fmt ", 4) == 0) {
            if (sz < 16 || !read_at(f, body, h, static_cast<size_t>(std::min<uint64_t>(sz, 40)))) {
                info->error = "the WAV file's fmt chunk is too short";
                return false;
            }
            tag = rd16(h);
            channels = rd16(h + 2);
            rate = rd32(h + 4);
            align = rd16(h + 12);
            bits = rd16(h + 14);
            if (tag == 0xFFFEu) {  // WAVE_FORMAT_EXTENSIBLE: the subformat's first two bytes
                static const uint8_t kTail[14] = {0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x80,
                                                  0x00, 0x00, 0xAA, 0x00, 0x38, 0x9B, 0x71};
                if (sz < 40 || std::memcmp(h + 26, kTail, 14) != 0) {
                    info->error = "an unsupported WAV extensible subformat";
                    return false;
                }
                tag = rd16(h + 24);
            }
            have_fmt = true;
        } else if (std::memcmp(h, "data", 4) == 0) {
            if (rf64 && sz32 == 0xFFFFFFFFu) sz = ds64_data;
            // a writer that never came back to the size (0 or the largest value) leaves the data to the file's end
            if (sz == 0 || sz32 == 0xFFFFFFFFu || body + sz > size) sz = size - body;
            info->data_offset = body;
            data_bytes = sz;
            have_data = true;
            if (have_fmt) break;
        }
        pos = body + sz + (sz & 1u);
    }
    if (!have_fmt || !have_data) {
        info->error = "the WAV file has no fmt or no data chunk";
        return false;
    }
    if (channels == 0 || rate == 0) {
        info->error = "the WAV file states no channels or no sample rate";
        return false;
    }
    if (!(rate >= kMinFileRate && rate <= kMaxFileRate)) {
        info->error = "the WAV file's sample rate is outside 1 Hz to 10 MHz";
        return false;
    }
    if (!((tag == 1 && (bits == 8 || bits == 16 || bits == 24 || bits == 32)) || (tag == 3 && (bits == 32 || bits == 64)))) {
        info->error = "an unsupported WAV sample format (PCM 8/16/24/32 or float 32/64 are read)";
        return false;
    }
    const uint32_t bps = bits / 8u;
    info->path = path;
    info->format = std::string(rf64 ? "RF64 " : "WAV ") + (tag == 3 ? "float" : "PCM") + std::to_string(bits);
    info->channels = channels;
    info->sample_rate = rate;
    info->tag = tag;
    info->bits = bits;
    info->stride = align >= channels * bps ? align : channels * bps;
    info->frames = data_bytes / info->stride;
    if (info->frames < 2) {
        info->error = "the WAV file holds fewer than 2 frames";
        return false;
    }
    return true;
}

std::string lower_ext(const std::string& name) {
    const size_t dot = name.rfind('.');
    std::string e = dot == std::string::npos ? "" : name.substr(dot);
    for (char& c : e)
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    return e;
}

}  // namespace

bool stream_probe(const std::string& path, StreamFileInfo* info) {
    *info = StreamFileInfo{};
    return lower_ext(path) == ".json" ? probe_recording(path, info) : probe_wav(path, info);
}

// ---- reader ---------------------------------------------------------------------------------------------------------

StreamFileReader::~StreamFileReader() { close(); }

bool StreamFileReader::open(const StreamFileInfo& info, std::string* err) {
    close();
    f_ = open_read(info.path);
    if (f_ == nullptr) {
        if (err) *err = "could not open the file";
        return false;
    }
    info_ = info;
    return true;
}

void StreamFileReader::close() {
    if (f_ != nullptr) std::fclose(f_);
    f_ = nullptr;
}

uint64_t StreamFileReader::read(uint64_t pos, uint64_t n, std::vector<float>* out) {
    out->clear();
    if (f_ == nullptr || pos >= info_.frames) return 0;
    n = std::min(n, info_.frames - pos);
    const uint32_t C = info_.channels, stride = info_.stride, bps = info_.bits / 8u;
    raw_.resize(static_cast<size_t>(n * stride));
    if (!seek64(f_, info_.data_offset + pos * stride)) return 0;
    const size_t got = std::fread(raw_.data(), 1, raw_.size(), f_);
    n = got / stride;
    out->resize(static_cast<size_t>(n * C));
    float* o = out->data();
    const uint8_t* p = raw_.data();
    if (info_.tag == 3 && info_.bits == 32 && stride == 4 * C) {
        std::memcpy(o, p, static_cast<size_t>(n * C) * 4);
    } else {
        for (uint64_t k = 0; k < n; ++k) {
            const uint8_t* fr = p + k * stride;
            for (uint32_t c = 0; c < C; ++c) {
                const uint8_t* s = fr + c * bps;
                double v = 0.0;
                if (info_.tag == 1) {
                    switch (info_.bits) {
                    case 8: v = (static_cast<int>(s[0]) - 128) / 128.0; break;
                    case 16: v = static_cast<int16_t>(rd16(s)) / 32768.0; break;
                    case 24: {
                        int32_t x = static_cast<int32_t>(s[0]) | (static_cast<int32_t>(s[1]) << 8) |
                                    (static_cast<int32_t>(s[2]) << 16);
                        if (x & 0x800000) x |= ~0xFFFFFF;
                        v = x / 8388608.0;
                        break;
                    }
                    default: v = static_cast<int32_t>(rd32(s)) / 2147483648.0; break;
                    }
                } else if (info_.bits == 32) {
                    float x;
                    std::memcpy(&x, s, 4);
                    v = x;
                } else {
                    std::memcpy(&v, s, 8);
                }
                o[k * C + c] = std::isfinite(v) ? static_cast<float>(v) : 0.0f;  // a non-finite sample plays as 0
            }
        }
    }
    if (info_.tag == 3 && info_.bits == 32)  // a non-finite float plays as 0
        for (size_t i = 0; i < out->size(); ++i)
            if (!std::isfinite(o[i])) o[i] = 0.0f;
    return n;
}

// ---- channel mapping ------------------------------------------------------------------------------------------------

bool stream_channel_parse(const std::string& s, int* channel) {
    if (s == "mix") {
        *channel = -1;
        return true;
    }
    char* end = nullptr;
    const long k = std::strtol(s.c_str(), &end, 10);
    if (s.empty() || end == s.c_str() || *end != 0 || k < 1 || k > 64) return false;
    *channel = static_cast<int>(k - 1);
    return true;
}

std::string stream_channel_name(int channel) { return channel < 0 ? "mix" : std::to_string(channel + 1); }

void stream_pick(const float* in, uint64_t frames, uint32_t in_channels, const std::vector<int>& cols,
                 std::vector<float>* out) {
    const size_t C = cols.size();
    out->resize(static_cast<size_t>(frames) * C);
    float* o = out->data();
    for (uint64_t k = 0; k < frames; ++k) {
        const float* f = in + k * in_channels;
        for (size_t j = 0; j < C; ++j) {
            const int c = cols[j];
            if (c < 0) {
                double s = 0.0;
                for (uint32_t i = 0; i < in_channels; ++i) s += f[i];
                o[k * C + j] = static_cast<float>(s / in_channels);
            } else {
                o[k * C + j] = static_cast<uint32_t>(c) < in_channels ? f[c] : 0.0f;
            }
        }
    }
}

// ---- resampler ------------------------------------------------------------------------------------------------------

void StreamResampler::reset(double fs_in, double fs_out, uint32_t channels) {
    channels_ = channels > 0 ? channels : 1;
    pass_ = !(fs_in > 0.0 && fs_out > 0.0) || std::fabs(fs_in - fs_out) < 0.5;
    ratio_ = pass_ ? 1.0 : fs_out / fs_in;
    step_ = 1.0 / ratio_;
    const double r = std::min(1.0, ratio_);
    cutoff_ = 0.96 * r;
    half_ = 24.0 / r;
    hist_.clear();
    base_ = 0;
    m_ = 0;
    end_ = UINT64_MAX;
    lead_ = pass_ ? 0 : static_cast<uint64_t>(std::ceil(half_)) + 1;
    pushed_ = lead_;
    hist_.assign(static_cast<size_t>(lead_ * channels_), 0.0f);
    table_.clear();
    if (pass_) return;
    constexpr double kBeta = 9.0;
    const double inv_i0 = 1.0 / bessel_i0(kBeta);
    const size_t n = static_cast<size_t>(std::ceil(half_ * kTablePerSample)) + 2;
    table_.resize(n);
    for (size_t k = 0; k < n; ++k) {
        const double x = static_cast<double>(k) / kTablePerSample;
        const double u = x / half_;
        const double arg = 1.0 - u * u;
        if (arg <= 0.0) {
            table_[k] = 0.0;
            continue;
        }
        const double s = kPi * cutoff_ * x;
        table_[k] = bessel_i0(kBeta * std::sqrt(arg)) * inv_i0 * (x == 0.0 ? 1.0 : std::sin(s) / s) * cutoff_;
    }
}

double StreamResampler::tap(double x) const {
    x = std::fabs(x);
    if (x >= half_) return 0.0;
    const double p = x * kTablePerSample;
    const size_t k = static_cast<size_t>(p);
    const double fr = p - static_cast<double>(k);
    return table_[k] + (table_[k + 1] - table_[k]) * fr;
}

void StreamResampler::push(const float* in, uint64_t frames) {
    if (frames == 0 || end_ != UINT64_MAX) return;
    hist_.insert(hist_.end(), in, in + frames * channels_);
    pushed_ += frames;
}

void StreamResampler::finish() {
    if (end_ == UINT64_MAX) end_ = pushed_;
}

uint64_t StreamResampler::pull(float* out, uint64_t max_frames) {
    const uint32_t C = channels_;
    uint64_t made = 0;
    if (pass_) {
        made = std::min<uint64_t>(max_frames, pushed_ - base_);
        std::memcpy(out, hist_.data(), static_cast<size_t>(made * C) * sizeof(float));
        hist_.erase(hist_.begin(), hist_.begin() + static_cast<std::ptrdiff_t>(made * C));
        base_ += made;
        m_ += made;
        return made;
    }
    std::vector<double> acc(C);
    while (made < max_frames) {
        const double c = static_cast<double>(lead_) + static_cast<double>(m_) * step_;
        if (end_ != UINT64_MAX && c >= static_cast<double>(end_)) break;
        const uint64_t i1 = static_cast<uint64_t>(std::floor(c + half_));
        if (end_ == UINT64_MAX && i1 >= pushed_) break;  // more input needed
        const double lo = std::ceil(c - half_);
        const uint64_t i0 = std::max<uint64_t>(base_, lo > 0.0 ? static_cast<uint64_t>(lo) : 0);
        std::fill(acc.begin(), acc.end(), 0.0);
        double wsum = 0.0;
        for (uint64_t i = i0; i <= i1; ++i) {
            const double w = tap(c - static_cast<double>(i));
            wsum += w;
            if (i >= pushed_ || w == 0.0) continue;  // past the end: zeros
            const float* f = hist_.data() + (i - base_) * C;
            for (uint32_t ch = 0; ch < C; ++ch) acc[ch] += w * f[ch];
        }
        for (uint32_t ch = 0; ch < C; ++ch)
            out[made * C + ch] = static_cast<float>(wsum > 1e-12 ? acc[ch] / wsum : 0.0);
        ++made;
        ++m_;
    }
    // the history the next output still needs starts at ceil(c - half)
    const double next = static_cast<double>(lead_) + static_cast<double>(m_) * step_ - half_ - 1.0;
    const uint64_t keep = next > 0.0 ? std::min<uint64_t>(static_cast<uint64_t>(next), pushed_) : 0;
    if (keep > base_) {
        hist_.erase(hist_.begin(), hist_.begin() + static_cast<std::ptrdiff_t>((keep - base_) * C));
        base_ = keep;
    }
    return made;
}
