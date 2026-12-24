// The lock-in stream's history on disk (lockin_disk.h; framework_plan.md, Section 54).
#include "lockin_disk.h"

#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstring>
#include <filesystem>
#include <system_error>

#include "files_data.h"  // repr_float
#include "instance.h"  // gw_instance_folder
#include "record_files.h"  // fs_path, fs_text: UTF-8 paths

namespace fs = std::filesystem;

namespace {

constexpr uint32_t kMagic = 0x32484B4Cu;  // "LKH2" read as little-endian bytes (lockin_disk.h)
constexpr uint32_t kDemodBits = 0xFFu;    // bits 0 to 7: the demodulators; bits 8 and 9: the PLLs
constexpr uint32_t kPllValues = 4;
constexpr int kPllBase = 2 * kLockinDiskDemods;  // the first PLL's channel in a frame of the stream
constexpr size_t kBlockBytes = 4u << 20;  // a block is written once its values reach this size, whatever its span
constexpr uint64_t kBlockFrames = 1u << 24;

struct BlockHeader {
    uint32_t magic;
    uint32_t frames;
    int64_t first;
    int64_t step;
    double rate;
    double index_rate;
    uint32_t mask;
    uint32_t per_frame;  // values per frame: 2 per demodulator and 4 per PLL in the mask
};
static_assert(sizeof(BlockHeader) == 48);

uint32_t bits(uint32_t m) {
    uint32_t n = 0;
    for (; m; m &= m - 1) ++n;
    return n;
}

double per_s(const LockinDisk* h) { return h->index_rate > 0.0 ? h->index_rate : h->rate; }

// Values per frame of a mask, and the place of PLL p's first value in a frame of it (-1 when the mask has none).
uint32_t values_of(uint32_t mask) { return 2 * bits(mask & kDemodBits) + kPllValues * bits(mask >> 8); }
int pll_at(uint32_t mask, int p) {
    if (!(mask & (1u << (8 + p)))) return -1;
    return static_cast<int>(2 * bits(mask & kDemodBits) + kPllValues * bits((mask >> 8) & ((1u << p) - 1)));
}

// The span of a segment and of a block in seconds of the time base: an hour, or a tenth of the length kept when that
// is shorter, at least a second; a block at most 10 s of it.
double segment_seconds(const LockinDisk* h) { return std::min(3600.0, std::max(h->seconds / 10.0, 1.0)); }
double block_seconds(const LockinDisk* h) { return std::min(10.0, segment_seconds(h)); }

// The first index within the length kept: the frames within `seconds` of the newest (end - 1), both ends included, as
// the memory history's download takes them (trace_lockin_stream).
int64_t cutoff_of(const LockinDisk* h) {
    return h->end - 1 - static_cast<int64_t>(std::llround(h->seconds * per_s(h)));
}

// The frames of a block at or after the cutoff.
uint64_t frames_from(const LockinDiskBlock& b, int64_t cut) {
    if (b.frames == 0 || b.first >= cut) return b.frames;
    const uint64_t skip = static_cast<uint64_t>((cut - b.first + b.step - 1) / b.step);
    return skip >= b.frames ? 0 : b.frames - skip;
}

// Delete a file now, or once no view is out.
void drop_file(LockinDisk* h, const std::string& path) {
    if (h->readers > 0) {
        h->doomed.push_back(path);
        return;
    }
    std::error_code ec;
    fs::remove(fs_path(path), ec);
}

void close_current(LockinDisk* h) {
    if (h->cur != nullptr) {
        std::fclose(h->cur);
        h->cur = nullptr;
    }
}

void drop_pending(LockinDisk* h) {
    h->pend = LockinDiskBlock{};
    h->pend_mask = 0;
    h->pend_values.clear();
}

// Delete every segment and forget them, the block being gathered and the end too.
void drop_all(LockinDisk* h) {
    close_current(h);
    for (const auto& s : h->segs) drop_file(h, s.path);
    h->segs.clear();
    drop_pending(h);
    h->rate = 0.0;
    h->index_rate = 0.0;
    h->has_end = false;
    h->end = 0;
}

// Files of this kind left in the folder by an earlier run: their indices belong to a lock-in stream that is gone.
void remove_leftovers(LockinDisk* h) {
    std::error_code ec;
    // every step with an error code, so that a folder that fails while it is read (a network share, a disk
    // taken out) ends the walk instead of throwing (framework_plan.md, Section 147.8)
    for (fs::directory_iterator it(fs_path(h->dir), ec), end; !ec && it != end; it.increment(ec)) {
        const fs::directory_entry& e = *it;
        const std::string name = fs_text(e.path().filename());
        if (name.rfind("seg-", 0) == 0 && name.size() > 8 && name.substr(name.size() - 4) == ".lkh") {
            std::error_code ec2;
            fs::remove(e.path(), ec2);
        }
    }
}

// Whole segments older than the length kept go.
void trim(LockinDisk* h) {
    if (!h->has_end) return;
    const int64_t cut = cutoff_of(h);
    while (!h->segs.empty() && h->segs.front().last < cut) {
        if (h->segs.size() == 1) close_current(h);  // the open segment itself
        drop_file(h, h->segs.front().path);
        h->segs.erase(h->segs.begin());
    }
}

bool open_segment(LockinDisk* h, int64_t first) {
    std::error_code ec;
    fs::create_directories(fs_path(h->dir), ec);
    LockinDiskSegment s;
    s.path = fs_text(fs_path(h->dir) / ("seg-" + std::to_string(h->next_file++) + ".lkh"));
    s.first = s.last = first;
    errno = 0;
#ifdef _WIN32
    h->cur = _wfopen(fs_path(s.path).wstring().c_str(), L"wb");
#else
    h->cur = std::fopen(s.path.c_str(), "wb");
#endif
    if (h->cur == nullptr) {
        const std::string why = ec ? ec.message() : errno ? std::generic_category().message(errno) : "";
        h->error = "the history could not be written to " + h->dir + (why.empty() ? "" : ": " + why);
        return false;
    }
    h->segs.push_back(s);
    return true;
}

// Write the block being gathered to the newest segment, or to a new one when the newest spans its time already.
void flush_pending(LockinDisk* h) {
    if (h->pend.frames == 0) return;
    if (!h->error.empty()) {
        drop_pending(h);
        return;
    }
    if (h->cur == nullptr ||
        static_cast<double>(h->pend.first - h->segs.back().first) >= segment_seconds(h) * per_s(h)) {
        close_current(h);
        if (!open_segment(h, h->pend.first)) {
            drop_pending(h);
            return;
        }
    }
    const BlockHeader hd = {kMagic,      static_cast<uint32_t>(h->pend.frames), h->pend.first, h->pend.step,
                            h->pend_rate, h->index_rate, h->pend_mask, values_of(h->pend_mask)};
    const std::vector<float>& v = h->pend_values;
    if (std::fwrite(&hd, sizeof(hd), 1, h->cur) != 1 ||
        (!v.empty() && std::fwrite(v.data(), sizeof(float), v.size(), h->cur) != v.size())) {
        h->error = "the history could not be written to " + h->dir + " (the disk may be full)";
        close_current(h);
        drop_pending(h);
        return;
    }
    LockinDiskSegment& s = h->segs.back();
    s.blocks.push_back(h->pend);
    s.frames += h->pend.frames;
    s.bytes += sizeof(hd) + v.size() * sizeof(float);
    s.last = h->pend.first + static_cast<int64_t>(h->pend.frames - 1) * h->pend.step;
    drop_pending(h);
}

// Read every block of a view in turn: fn(header, values) for each; false if a file could not be read or fn said so.
bool each_block(const LockinDiskView& v, const std::function<bool(const BlockHeader&, const float*)>& fn) {
    std::vector<float> vals;
    for (size_t k = 0; k < v.paths.size(); ++k) {
#ifdef _WIN32
        std::FILE* f = _wfopen(fs_path(v.paths[k]).wstring().c_str(), L"rb");
#else
        std::FILE* f = std::fopen(v.paths[k].c_str(), "rb");
#endif
        if (f == nullptr) return false;
        uint64_t left = v.bytes[k];
        bool ok = true;
        while (ok && left >= sizeof(BlockHeader)) {
            BlockHeader hd;
            if (std::fread(&hd, sizeof(hd), 1, f) != 1 || hd.magic != kMagic || hd.step < 1) {
                ok = false;
                break;
            }
            const size_t n = static_cast<size_t>(hd.frames) * hd.per_frame;
            vals.resize(n);
            if (n && std::fread(vals.data(), sizeof(float), n, f) != n) {
                ok = false;
                break;
            }
            left -= std::min<uint64_t>(left, sizeof(hd) + n * sizeof(float));
            ok = fn(hd, vals.data());
        }
        std::fclose(f);
        if (!ok) return false;
    }
    return true;
}

}  // namespace

void lkd_set_seconds(LockinDisk* h, double seconds) {
    h->seconds = seconds;
    trim(h);
}

void lkd_add(LockinDisk* h, const std::string& folder, int64_t first, int64_t step, double rate, double index_rate,
             const float* data, uint64_t frames, uint32_t channels) {
    if (!h->enabled || !h->recording || frames == 0 || folder.empty() || step < 1 || !(rate > 0.0) ||
        !(index_rate >= 0.0))
        return;
    // instance k from 2 on keeps its own subfolder, lockin_history/k (instance.h; framework_plan.md, Section 148)
    const std::string dir = gw_instance_folder(fs_text(fs_path(folder) / "lockin_history"));
    if (dir != h->dir) {  // a new data folder (or the first frames): start there, without an earlier run's files
        drop_all(h);
        h->dir = dir;
        h->error.clear();
        remove_leftovers(h);
    }
    // as stream_history_add_spaced: another index rate, an index below the end, or by the lock-in frame's index
    // another rate is another time base
    if (h->has_end && (h->index_rate != index_rate || first < h->end || (index_rate == 0.0 && h->rate != rate))) {
        drop_all(h);
        h->error.clear();
    }
    h->index_rate = index_rate;
    h->rate = rate;
    h->has_end = true;
    h->end = first + static_cast<int64_t>(frames - 1) * step + 1;
    if (!h->error.empty()) return;  // writing failed: nothing more until Clear, a new stream or another folder
    // the demodulators with a value in this batch
    const int demods = static_cast<int>(std::min<uint32_t>(kLockinDiskDemods, channels / 2));
    uint32_t mask = 0;
    for (int j = 0; j < demods; ++j)
        for (uint64_t i = 0; i < frames && !(mask & (1u << j)); ++i)
            if (std::isfinite(data[i * channels + 2 * j]) || std::isfinite(data[i * channels + 2 * j + 1]))
                mask |= 1u << j;
    // the PLLs with a value: any of their four, a lock of 0 before it tracks included
    const int plls = channels >= static_cast<uint32_t>(kPllBase) ?
        static_cast<int>(std::min<uint32_t>(kLockinDiskPlls, (channels - kPllBase) / kPllValues)) : 0;
    for (int p = 0; p < plls; ++p)
        for (uint64_t i = 0; i < frames && !(mask & (1u << (8 + p))); ++i)
            for (uint32_t c = 0; c < kPllValues; ++c)
                if (std::isfinite(data[i * channels + kPllBase + kPllValues * p + c])) mask |= 1u << (8 + p);
    LockinDiskBlock& p = h->pend;
    if (p.frames != 0 && (step != p.step || rate != h->pend_rate ||
                          first != p.first + static_cast<int64_t>(p.frames) * p.step || (mask & ~h->pend_mask) != 0 ||
                          p.frames + frames > kBlockFrames))
        flush_pending(h);
    if (!h->error.empty()) return;
    if (p.frames == 0) {
        p.first = first;
        p.step = step;
        h->pend_rate = rate;
        h->pend_mask = mask;
    }
    for (uint64_t i = 0; i < frames; ++i) {
        for (int j = 0; j < demods; ++j)
            if (h->pend_mask & (1u << j)) {
                h->pend_values.push_back(data[i * channels + 2 * j]);
                h->pend_values.push_back(data[i * channels + 2 * j + 1]);
            }
        for (int q = 0; q < plls; ++q)
            if (h->pend_mask & (1u << (8 + q)))
                for (uint32_t c = 0; c < kPllValues; ++c)
                    h->pend_values.push_back(data[i * channels + kPllBase + kPllValues * q + c]);
    }
    p.frames += frames;
    if (static_cast<double>(static_cast<int64_t>(p.frames - 1) * p.step) >= block_seconds(h) * per_s(h) ||
        h->pend_values.size() * sizeof(float) >= kBlockBytes)
        flush_pending(h);
    trim(h);
}

void lkd_set_recording(LockinDisk* h, bool on) {
    if (h->recording && !on) {
        flush_pending(h);
        if (h->cur != nullptr) std::fflush(h->cur);
    }
    h->recording = on;
}

void lkd_clear(LockinDisk* h) {
    drop_all(h);
    h->error.clear();
}

uint64_t lkd_frames(const LockinDisk* h) {
    if (!h->has_end) return 0;
    const int64_t cut = cutoff_of(h);
    uint64_t n = 0;
    for (const auto& s : h->segs) {
        if (s.first >= cut) {
            n += s.frames;
            continue;
        }
        for (const auto& b : s.blocks) n += frames_from(b, cut);
    }
    return n + frames_from(h->pend, cut);
}

uint64_t lkd_bytes(const LockinDisk* h) {
    uint64_t n = 0;
    for (const auto& s : h->segs) n += s.bytes;
    return n;
}

bool lkd_view(LockinDisk* h, LockinDiskView* v) {
    if (!h->has_end || !h->error.empty()) return false;
    flush_pending(h);
    if (h->segs.empty() || !h->error.empty()) return false;
    if (h->cur != nullptr) std::fflush(h->cur);
    v->paths.clear();
    v->bytes.clear();
    for (const auto& s : h->segs) {
        v->paths.push_back(s.path);
        v->bytes.push_back(s.bytes);
    }
    v->cutoff = cutoff_of(h);
    v->rate = h->rate;
    v->index_rate = h->index_rate;
    v->per_s = per_s(h);
    ++h->readers;
    return true;
}

void lkd_release(LockinDisk* h) {
    if (h->readers > 0) --h->readers;
    if (h->readers > 0) return;
    for (const auto& p : h->doomed) {
        std::error_code ec;
        fs::remove(fs_path(p), ec);
    }
    h->doomed.clear();
}

bool lkd_scan(const LockinDiskView& v, LockinDiskScan* out) {
    *out = LockinDiskScan{};
    return each_block(v, [&](const BlockHeader& hd, const float* vals) {
        for (uint32_t i = 0; i < hd.frames; ++i) {
            const int64_t idx = hd.first + static_cast<int64_t>(i) * hd.step;
            if (idx < v.cutoff) continue;
            if (out->frames++ == 0) out->first = idx;
            out->last = idx;
            const float* fr = vals + static_cast<size_t>(i) * hd.per_frame;
            uint32_t at = 0;
            for (int j = 0; j < kLockinDiskDemods; ++j) {
                if (!(hd.mask & (1u << j))) continue;
                if (std::isfinite(fr[at])) {
                    if (!out->has[j]) out->first_at[j] = idx;
                    out->has[j] = true;
                    out->last_at[j] = idx;
                }
                at += 2;
            }
            for (int p = 0; p < kLockinDiskPlls; ++p) {
                const int a = pll_at(hd.mask, p);
                if (a < 0 || !std::isfinite(fr[a])) continue;
                if (!out->pll_has[p]) out->pll_first_at[p] = idx;
                out->pll_has[p] = true;
                out->pll_last_at[p] = idx;
            }
        }
        return true;
    });
}

bool lkd_each_frame(const LockinDiskView& v, int demod, const std::function<bool(int64_t, float, float)>& fn) {
    if (demod < 0 || demod >= kLockinDiskDemods) return false;
    const uint32_t bit = 1u << demod;
    return each_block(v, [&](const BlockHeader& hd, const float* vals) {
        if (!(hd.mask & bit)) return true;  // a block without values for it
        const uint32_t at = 2 * bits(hd.mask & (bit - 1));
        for (uint32_t i = 0; i < hd.frames; ++i) {
            const int64_t idx = hd.first + static_cast<int64_t>(i) * hd.step;
            if (idx < v.cutoff) continue;
            const float* fr = vals + static_cast<size_t>(i) * hd.per_frame;
            if (!std::isfinite(fr[at]) || !std::isfinite(fr[at + 1])) continue;
            if (!fn(idx, fr[at], fr[at + 1])) return false;
        }
        return true;
    });
}

bool lkd_write_rows(const LockinDiskView& v, const std::vector<int>& columns, const std::vector<int>& plls,
                    const std::vector<LockinDiskCal>& cal, bool f32,
                    const std::function<bool(const std::string&)>& sink) {
    const auto num = [f32](float x) { return f32 ? repr_float32(x) : repr_float(static_cast<double>(x)); };
    std::string out;
    out.reserve(1u << 20);
    std::vector<int> at(columns.size()), pat(plls.size());
    const bool read = each_block(v, [&](const BlockHeader& hd, const float* vals) {
        // the place of each column's X in a frame of this block, or -1 when the block has no values for it
        for (size_t c = 0; c < columns.size(); ++c) {
            const uint32_t bit = 1u << columns[c];
            at[c] = (hd.mask & bit) ? static_cast<int>(2 * bits(hd.mask & (bit - 1))) : -1;
        }
        for (size_t q = 0; q < plls.size(); ++q) pat[q] = pll_at(hd.mask, plls[q]);
        for (uint32_t i = 0; i < hd.frames; ++i) {
            const int64_t idx = hd.first + static_cast<int64_t>(i) * hd.step;
            if (idx < v.cutoff) continue;
            out += repr_float(static_cast<double>(idx) / v.per_s);
            const float* fr = vals + static_cast<size_t>(i) * hd.per_frame;
            for (int a : at) {
                out += ',';
                if (a >= 0 && std::isfinite(fr[a])) out += num(fr[a]);
                out += ',';
                if (a >= 0 && std::isfinite(fr[a + 1])) out += num(fr[a + 1]);
            }
            // each PLL: the frequency as the sum of its two parts in full, the lock, the phase error
            for (int a : pat) {
                out += ',';
                if (a >= 0 && std::isfinite(fr[a]) && std::isfinite(fr[a + 1]))
                    out += repr_float(static_cast<double>(fr[a]) + static_cast<double>(fr[a + 1]));
                out += ',';
                if (a >= 0 && std::isfinite(fr[a + 2])) out += num(fr[a + 2]);
                out += ',';
                if (a >= 0 && std::isfinite(fr[a + 3])) out += num(fr[a + 3]);
            }
            // the calibrated columns: complex(x, y) * h in double, as calexport.cpp computes them
            for (size_t c = 0; c < at.size() && c < cal.size(); ++c) {
                if (!cal[c].has) continue;
                const double x = at[c] >= 0 ? static_cast<double>(fr[at[c]]) : NAN;
                const double y = at[c] >= 0 ? static_cast<double>(fr[at[c] + 1]) : NAN;
                const double zr = x * cal[c].re - y * cal[c].im, zi = x * cal[c].im + y * cal[c].re;
                out += ',';
                if (std::isfinite(zr)) out += repr_float(zr);
                out += ',';
                if (std::isfinite(zi)) out += repr_float(zi);
            }
            out += '\n';
            if (out.size() >= (1u << 20)) {
                if (!sink(out)) return false;
                out.clear();
            }
        }
        return true;
    });
    return read && (out.empty() || sink(out));
}
