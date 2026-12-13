// The lock-in stream's history on disk (lockin_disk.h; framework_plan.md, Section 53).
#include "lockin_disk.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <filesystem>
#include <system_error>

#include "files_data.h"  // repr_float
#include "record_files.h"  // fs_path, fs_text: UTF-8 paths

namespace fs = std::filesystem;

namespace {

constexpr uint32_t kMagic = 0x31484B4Cu;  // "LKH1" read as little-endian bytes

struct BlockHeader {
    uint32_t magic;
    uint32_t frames;
    int64_t first;
    double rate;
    uint32_t mask;
    uint32_t per_frame;  // values per frame: 2 per demodulator in the mask
};
static_assert(sizeof(BlockHeader) == 32);

uint32_t bits(uint32_t m) {
    uint32_t n = 0;
    for (; m; m &= m - 1) ++n;
    return n;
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

// Delete every segment and forget them (the rate and the end too).
void drop_all(LockinDisk* h) {
    close_current(h);
    for (const auto& s : h->segs) drop_file(h, s.path);
    h->segs.clear();
    h->rate = 0.0;
    h->has_end = false;
    h->end = 0;
}

// Files of this kind left in the folder by an earlier run: their indices belong to a lock-in stream that is gone.
void remove_leftovers(LockinDisk* h) {
    std::error_code ec;
    for (const auto& e : fs::directory_iterator(fs_path(h->dir), ec)) {
        const std::string name = fs_text(e.path().filename());
        if (name.rfind("seg-", 0) == 0 && name.size() > 8 && name.substr(name.size() - 4) == ".lkh") {
            std::error_code ec2;
            fs::remove(e.path(), ec2);
        }
    }
}

// Frames a segment holds at most: an hour, or a tenth of the length kept when that is shorter, at least one frame.
uint64_t segment_frames(const LockinDisk* h) {
    const double s = std::min(3600.0, std::max(h->seconds / 10.0, 1.0));
    return static_cast<uint64_t>(std::max(1.0, std::floor(s * h->rate)));
}

int64_t cutoff_of(const LockinDisk* h) {
    return h->end - static_cast<int64_t>(std::llround(h->seconds * h->rate));
}

// Whole segments older than the length kept go (the open one stays).
void trim(LockinDisk* h) {
    if (!h->has_end || h->rate <= 0.0) return;
    const int64_t cut = cutoff_of(h);
    while (h->segs.size() > 1 && h->segs.front().end <= cut) {
        drop_file(h, h->segs.front().path);
        h->segs.erase(h->segs.begin());
    }
}

bool open_segment(LockinDisk* h, int64_t first) {
    std::error_code ec;
    fs::create_directories(fs_path(h->dir), ec);
    LockinDiskSegment s;
    s.path = fs_text(fs_path(h->dir) / ("seg-" + std::to_string(h->next_file++) + ".lkh"));
    s.first = s.end = first;
#ifdef _WIN32
    h->cur = _wfopen(fs_path(s.path).wstring().c_str(), L"wb");
#else
    h->cur = std::fopen(s.path.c_str(), "wb");
#endif
    if (h->cur == nullptr) {
        h->error = "the history could not be written to " + h->dir + (ec ? ": " + ec.message() : "");
        return false;
    }
    h->segs.push_back(s);
    return true;
}

}  // namespace

void lkd_set_seconds(LockinDisk* h, double seconds) {
    h->seconds = seconds;
    trim(h);
}

void lkd_add(LockinDisk* h, const std::string& folder, int64_t first, double rate, const float* data, uint64_t frames,
             uint32_t channels, uint32_t mask) {
    if (!h->enabled || frames == 0 || folder.empty()) return;
    const std::string dir = fs_text(fs_path(folder) / "lockin_history");
    if (dir != h->dir) {  // a new data folder (or the first frames): start there, without an earlier run's files
        drop_all(h);
        h->dir = dir;
        h->error.clear();
        remove_leftovers(h);
    }
    if (h->rate != rate || (h->has_end && first < h->end)) {  // a new output rate or a new lock-in stream
        drop_all(h);
        h->rate = rate;
        h->error.clear();
    }
    if (!h->error.empty()) return;  // writing failed: nothing more until Clear or another folder
    mask &= (1u << std::min<uint32_t>(kLockinDiskDemods, channels / 2)) - 1u;
    const uint32_t per = 2 * bits(mask);
    if (h->cur == nullptr || h->segs.back().frames >= segment_frames(h)) {
        close_current(h);
        if (!open_segment(h, first)) return;
    }
    BlockHeader hd = {kMagic, static_cast<uint32_t>(frames), first, rate, mask, per};
    std::vector<float> v(static_cast<size_t>(frames) * per);
    for (uint64_t i = 0; i < frames; ++i) {
        uint32_t k = 0;
        for (int j = 0; j < kLockinDiskDemods; ++j)
            if (mask & (1u << j)) {
                v[i * per + k++] = data[i * channels + 2 * j];
                v[i * per + k++] = data[i * channels + 2 * j + 1];
            }
    }
    const size_t bytes = sizeof(hd) + v.size() * sizeof(float);
    if (std::fwrite(&hd, sizeof(hd), 1, h->cur) != 1 ||
        (!v.empty() && std::fwrite(v.data(), sizeof(float), v.size(), h->cur) != v.size())) {
        h->error = "the history could not be written to " + h->dir + " (the disk may be full)";
        close_current(h);
        return;
    }
    LockinDiskSegment& s = h->segs.back();
    s.frames += frames;
    s.bytes += bytes;
    s.end = first + static_cast<int64_t>(frames);
    s.mask |= mask;
    h->has_end = true;
    h->end = s.end;
    trim(h);
}

void lkd_clear(LockinDisk* h) {
    drop_all(h);
    h->error.clear();
}

uint64_t lkd_frames(const LockinDisk* h) {
    if (h->segs.empty()) return 0;
    uint64_t n = 0;
    for (const auto& s : h->segs) n += s.frames;
    const int64_t before = cutoff_of(h) - h->segs.front().first;  // the oldest segment's frames older than the length
    if (before > 0) n -= std::min<uint64_t>(n, static_cast<uint64_t>(before));
    return n;
}

uint64_t lkd_bytes(const LockinDisk* h) {
    uint64_t n = 0;
    for (const auto& s : h->segs) n += s.bytes;
    return n;
}

bool lkd_view(LockinDisk* h, LockinDiskView* v) {
    if (h->segs.empty() || h->rate <= 0.0) return false;
    if (h->cur != nullptr) std::fflush(h->cur);
    v->segs = h->segs;
    v->rate = h->rate;
    v->cutoff = cutoff_of(h);
    v->mask = 0;
    for (const auto& s : h->segs) v->mask |= s.mask;
    v->first = std::max(v->cutoff, h->segs.front().first);
    v->last = h->end - 1;
    v->frames = lkd_frames(h);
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

bool lkd_write_rows(const LockinDiskView& v, const std::vector<int>& columns,
                    const std::function<bool(const std::string&)>& sink) {
    std::string out;
    out.reserve(1u << 20);
    std::vector<float> vals;
    for (const auto& s : v.segs) {
#ifdef _WIN32
        std::FILE* f = _wfopen(fs_path(s.path).wstring().c_str(), L"rb");
#else
        std::FILE* f = std::fopen(s.path.c_str(), "rb");
#endif
        if (f == nullptr) return false;
        uint64_t left = s.bytes;  // what the view saw; later blocks are the next CSV's
        while (left >= sizeof(BlockHeader)) {
            BlockHeader hd;
            if (std::fread(&hd, sizeof(hd), 1, f) != 1 || hd.magic != kMagic) {
                std::fclose(f);
                return false;
            }
            const size_t n = static_cast<size_t>(hd.frames) * hd.per_frame;
            vals.resize(n);
            if (n && std::fread(vals.data(), sizeof(float), n, f) != n) {
                std::fclose(f);
                return false;
            }
            left -= sizeof(hd) + n * sizeof(float);
            // the place of each column's X in a frame of this block, or -1 when that demodulator was off
            std::vector<int> at(columns.size(), -1);
            for (size_t c = 0; c < columns.size(); ++c) {
                const uint32_t bit = 1u << columns[c];
                if (hd.mask & bit) at[c] = static_cast<int>(2 * bits(hd.mask & (bit - 1)));
            }
            for (uint32_t i = 0; i < hd.frames; ++i) {
                const int64_t idx = hd.first + i;
                if (idx < v.cutoff) continue;
                out += repr_float(static_cast<double>(idx) / hd.rate);
                const float* fr = vals.data() + static_cast<size_t>(i) * hd.per_frame;
                for (int a : at) {
                    out += ',';
                    if (a >= 0 && std::isfinite(fr[a])) out += repr_float(static_cast<double>(fr[a]));
                    out += ',';
                    if (a >= 0 && std::isfinite(fr[a + 1])) out += repr_float(static_cast<double>(fr[a + 1]));
                }
                out += '\n';
                if (out.size() >= (1u << 20)) {
                    if (!sink(out)) {
                        std::fclose(f);
                        return false;
                    }
                    out.clear();
                }
            }
        }
        std::fclose(f);
    }
    return out.empty() || sink(out);
}
