"""The recording folder's file-size limit in the Record panel's estimate (interfaces.md, Section 15.5): the gateway
finds the limit of the folder's file system (FAT and FAT32, which Windows also reports for Google Drive's virtual drive:
2^32 - 1 bytes; on Linux pathconf's _PC_FILESIZEBITS), gives each stream's time to it and to the WAV export's limit in
the state, refuses a recording with a length or a size limit whose file would pass it, and the panel says so on a third
estimate line of fixed room, with the RF64 note for a WAV export. Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, s.count(o), o[:80]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("gateway/src/record.cpp", [
("""#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <unistd.h>
""", """#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <sys/vfs.h>
#include <unistd.h>
"""),
("""struct Estimate {
    std::array<StreamFormat, kStreams.size()> streams{};
    std::optional<double> bytes_per_s, seconds, limit_seconds;
};
""", """struct Estimate {
    std::array<StreamFormat, kStreams.size()> streams{};
    std::optional<double> bytes_per_s, seconds, limit_seconds;
};

// The largest file the recording folder's file system holds (interfaces.md, Section 15.5), 0 when none is known, and
// the file system's name where it is known.
struct FileLimit {
    uint64_t max_bytes = 0;
    std::string fs;
};
"""),
("""std::optional<uint64_t> g_free_bytes;
""", """std::optional<uint64_t> g_free_bytes;
FileLimit g_file_limit;  // of the listed folder, with g_free_bytes
"""),
("""std::optional<uint64_t> free_space(const std::string& folder) {
    std::error_code ec;
    auto p = fs::absolute(fs_path(folder), ec);
    while (!ec && !p.empty()) {
        if (fs::exists(p, ec)) {
            const auto space = fs::space(p, ec);
            if (!ec) return space.available;
        }
        if (p == p.parent_path()) break;
        p = p.parent_path();
    }
    return std::nullopt;
}
""", """std::optional<uint64_t> free_space(const std::string& folder) {
    std::error_code ec;
    auto p = fs::absolute(fs_path(folder), ec);
    while (!ec && !p.empty()) {
        if (fs::exists(p, ec)) {
            const auto space = fs::space(p, ec);
            if (!ec) return space.available;
        }
        if (p == p.parent_path()) break;
        p = p.parent_path();
    }
    return std::nullopt;
}

// The file-size limit of the folder's file system, from the folder or its nearest parent that exists: FAT, FAT12, FAT16
// and FAT32 hold a file of at most 2^32 - 1 bytes. On Windows the volume's file system name decides; Windows also
// reports Google Drive's virtual drive as FAT32, which counts as FAT32 (the user's choice). On Linux pathconf's
// _PC_FILESIZEBITS gives the bits of a file's size (32 on vfat, 64 on ext4, btrfs, ZFS, exFAT and NTFS).
FileLimit file_limit(const std::string& folder) {
    FileLimit out;
    std::error_code ec;
    auto p = fs::absolute(fs_path(folder), ec);
    while (!ec && !p.empty() && !fs::exists(p, ec)) {
        if (p == p.parent_path()) return out;
        p = p.parent_path();
    }
    if (ec || p.empty()) return out;
#ifdef _WIN32
    wchar_t root[MAX_PATH + 1] = {}, name[MAX_PATH + 1] = {};
    if (!GetVolumePathNameW(p.c_str(), root, MAX_PATH + 1)) return out;
    if (!GetVolumeInformationW(root, nullptr, 0, nullptr, nullptr, nullptr, name, MAX_PATH + 1)) return out;
    const std::wstring fsname(name);
    out.fs = fs_text(fs::path(fsname));
    if (fsname == L"FAT" || fsname == L"FAT12" || fsname == L"FAT16" || fsname == L"FAT32") out.max_bytes = 0xFFFFFFFFull;
#else
    const long bits = pathconf(p.c_str(), _PC_FILESIZEBITS);
    if (bits > 0 && bits < 64) out.max_bytes = (uint64_t{1} << bits) - 1;
    struct statfs st;
    if (statfs(p.c_str(), &st) == 0) {
        if (st.f_type == 0x4d44) out.fs = "FAT";  // MSDOS_SUPER_MAGIC: vfat, msdos
        else if (st.f_type == 0x2011BAB0) out.fs = "exFAT";
    }
#endif
    return out;
}

// A duration as the Record panel writes one: hours with a decimal, else minutes, else seconds.
std::string duration_text(double s) {
    char text[32];
    if (s >= 3600) std::snprintf(text, sizeof(text), "%.1f h", s / 3600);
    else if (s >= 60) std::snprintf(text, sizeof(text), "%.0f min", s / 60);
    else std::snprintf(text, sizeof(text), "%.0f s", s);
    return text;
}

// The largest sample file the WAV export still writes as WAV: its RIFF size must stay below 2^32 (record_files.cpp).
uint64_t wav_max_data_bytes() { return 0xFFFFFFFFull - rec_wav_riff_bytes(0); }
"""),
("""uint32_t start_process(const Job& job, const Settings& cfg, const Estimate& est, void** process, std::string* error) {
    if (!make_dirs(job.folder, error)) {""",
 """uint32_t start_process(const Job& job, const Settings& cfg, const Estimate& est, void** process, std::string* error) {
    // A recording with a length or a size limit whose file would pass the folder's file-size limit is not started
    // (the user's choice); one without stops there with a write error, which the Record panel says beforehand.
    if (est.seconds) {
        const FileLimit lim = file_limit(job.folder);
        for (size_t i = 0; lim.max_bytes && i < kStreams.size(); ++i) {
            const auto& s = est.streams[i];
            if (s.rate == 0) continue;
            const double frame_bytes = 4.0 * s.channels;
            const double bytes = std::ceil((*est.seconds + cfg.pre) * s.rate) * frame_bytes;
            if (bytes <= static_cast<double>(lim.max_bytes)) continue;
            const double reach = std::floor(static_cast<double>(lim.max_bytes) / frame_bytes) / s.rate;
            char text[320];
            std::snprintf(text, sizeof(text),
                          " would write %.2f GB to its %s file, and the folder's file system%s%s stops a file at %.2f GB,"
                          " after %s of that stream.",
                          bytes / kGB, kStreams[i], lim.fs.empty() ? "" : ", ", lim.fs.c_str(),
                          static_cast<double>(lim.max_bytes) / kGB, duration_text(reach).c_str());
            *error = job.name + text + " Set a shorter length or limit, or a folder on another drive.";
            return 0;
        }
    }
    if (!make_dirs(job.folder, error)) {"""),
("""        const auto space = free_space(folder);
""", """        const auto space = free_space(folder);
        const auto limit = file_limit(folder);
"""),
("""            g_free_bytes = space;
""", """            g_free_bytes = space;
            g_file_limit = limit;
"""),
("""        jset_int(d, stream, "rate", s.rate);
        jset_int(d, stream, "channels", s.channels);
        jset_val(d, stream, "bytes_per_s", yyjson_mut_uint(d, s.bytes_per_s()));
    }
    const auto free = g_listed_folder == g_settings.dir ? g_free_bytes : std::nullopt;""",
 """        jset_int(d, stream, "rate", s.rate);
        jset_int(d, stream, "channels", s.channels);
        jset_val(d, stream, "bytes_per_s", yyjson_mut_uint(d, s.bytes_per_s()));
        // how long until the stream's sample file reaches the folder's file-size limit, and WAV's
        const double frame_bytes = 4.0 * s.channels;
        const uint64_t lim = g_listed_folder == g_settings.dir ? g_file_limit.max_bytes : 0;
        number(d, stream, "file_seconds",
               lim ? std::optional(std::floor(static_cast<double>(lim) / frame_bytes) / s.rate) : std::nullopt);
        number(d, stream, "wav_seconds",
               std::optional(std::floor(static_cast<double>(wav_max_data_bytes()) / frame_bytes) / s.rate));
    }
    const auto free = g_listed_folder == g_settings.dir ? g_free_bytes : std::nullopt;"""),
("""    jset_val(d, est, "free_bytes", free ? yyjson_mut_uint(d, *free) : yyjson_mut_null(d));
}""", """    jset_val(d, est, "free_bytes", free ? yyjson_mut_uint(d, *free) : yyjson_mut_null(d));
    const bool listed = g_listed_folder == g_settings.dir;
    jset_val(d, est, "file_limit_bytes",
             listed && g_file_limit.max_bytes ? yyjson_mut_uint(d, g_file_limit.max_bytes) : yyjson_mut_null(d));
    if (listed && !g_file_limit.fs.empty()) jset_str(d, est, "file_system", g_file_limit.fs);
    else jset_null(d, est, "file_system");
}"""),
])

patch("frontend/web/record.js", [
("""<div id="rec-est"><p id="rec-est-size" class="small msg-line">Size: -</p><p id="rec-est-free" class="small msg-line">Free: -</p></div>""",
 """<div id="rec-est"><p id="rec-est-size" class="small msg-line">Size: -</p><p id="rec-est-free" class="small msg-line">Free: -</p><p id="rec-est-file" class="small msg-line"></p></div>"""),
("""A recording with a length or a size limit that would not fit, with its export, is not started.""",
 """A recording with a length or a size limit that would not fit, with its export, is not started. The third line warns when the folder's file system limits a file's size (FAT32: 4.29 GB, which Windows also reports for Google Drive's drive): a recording with a length or a size limit whose file would pass it is not started, and one without stops there with a write error. With the WAV export, a file past WAV's 4.29 GB is saved as RF64, which the third line notes."""),
("""        estimateLine($r("rec-est-size"), esc(size), "small msg-line");
        estimateLine($r("rec-est-free"), fits ? free : esc(free), "small msg-line" + (fits ? "" : " status-warning"));
    }""",
 """        estimateLine($r("rec-est-size"), esc(size), "small msg-line");
        estimateLine($r("rec-est-free"), fits ? free : esc(free), "small msg-line" + (fits ? "" : " status-warning"));
        // The third line, its room always kept: the stream whose file reaches the folder's file-size limit first, in
        // the caution colour, or that the WAV export becomes RF64; empty when neither applies.
        let file = "", warn = false;
        const streams = e && e.streams ? Object.entries(e.streams) : [];
        const first = key => streams.filter(([, s]) => s[key]).sort((a, b) => a[1][key] - b[1][key])[0];
        const span = e && e.seconds ? e.seconds + (Number(rec.settings.pre) || 0) : null;
        const name = k => k === "filtered" ? "filtered input" : k;
        const lim = e && e.file_limit_bytes ? first("file_seconds") : null;
        if (lim) {
            const fsName = e.file_system || "The folder's file system";
            if (span === null) {
                file = `${fsName} stops a file at ${bytes(e.file_limit_bytes)}: the ${name(lim[0])} stops after ` +
                       dur(lim[1].file_seconds);
                warn = true;
            } else if (span > lim[1].file_seconds) {
                file = `Too long: ${fsName} stops the ${name(lim[0])} file at ${bytes(e.file_limit_bytes)} ` +
                       `(${dur(lim[1].file_seconds)}); not started`;
                warn = true;
            }
        }
        const wav = !warn && rec.settings.export === "wav" ? first("wav_seconds") : null;
        if (wav && (span === null || span > wav[1].wav_seconds))
            file = span === null ? `The WAV export becomes RF64 past ${dur(wav[1].wav_seconds)}` :
                `Exported as RF64: the ${name(wav[0])} passes WAV's 4.29 GB at ${dur(wav[1].wav_seconds)}`;
        estimateLine($r("rec-est-file"), esc(file), "small msg-line" + (warn ? " status-warning" : ""));
    }"""),
])
