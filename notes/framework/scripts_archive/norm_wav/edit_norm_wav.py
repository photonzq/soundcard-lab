"""One-off edit: a stream's normalized copy for listening, kept with its recording and made on the Files page with a
button (framework_plan.md, Section 164.4, the user's choices: peak -1 dBFS, one gain for all channels of a stream's
file, 24-bit integer PCM, a button that only makes the copy and a link that downloads it).

  record_files.h/.cpp  the suffix .norm.wav, which rec_file_parts takes as one of a recording's files (so that the
                       listing, Zip and Delete group it with its recording); rec_normalize, the copy (Eq. 564: one gain
                       from the sample peak, two reads in blocks, 24-bit PCM in WAV or RF64, the gain in a LIST INFO
                       comment); rec_norm_note, that comment read back.
  record_web.h/.cpp    the files message's action normalize (a task of its own, one at a time for a stream, refused
                       while its recording starts, runs or is deleted); the listing's norm, norm_note, norm_making and
                       norm_done; an export's temporary file of the copy counted as one.
  files.cpp            the action passed to record_web.cpp.
  files.js/.html       Normalize on each finished stream's line, its share done while it is made, then a link
                       "Normalized WAV" with the gain in its title; the Recordings heading's information icon.
  files_page_check.js  the button, the message a click sends, the progress and the link.

Arguments: the repository root and, optionally, keys (the edits applied in place, in the order given; with no keys
every key in the order of FILES), or --file PATH KEY to apply one key to the file at PATH, for the commit, built from
HEAD's text. Each old text must occur exactly once; ("APPEND", text) adds text at the file's end.
"""
import sys
from pathlib import Path

FILES_H = [
    ("""#include <filesystem>
#include <memory>
""", """#include <filesystem>
#include <functional>
#include <memory>
"""),
    ("""bool rec_export_hdf5(const std::string& sidecar, const std::string& out, RecExport* r);
""", """bool rec_export_hdf5(const std::string& sidecar, const std::string& out, RecExport* r);

// ---- a normalized copy for listening (framework_plan.md, Sections 164.3 and 164.4) ---------------------------------

// The suffix of a stream's normalized copy, NAME_STREAM.norm.wav, which rec_file_parts takes as one of the recording's
// files, and the copy's peak: -1 dBFS, the user's choice (framework_plan.md, Section 164.4).
inline constexpr const char* kRecNormSuffix = ".norm.wav";
inline constexpr double kRecNormTargetDb = -1.0;

struct RecNormalize {
    std::string out;        // the file written
    std::string fmt;        // "wav" or "rf64"
    uint64_t frames = 0;
    double peak = 0.0;      // p, the largest absolute sample (full scale 1)
    double gain_db = 0.0;   // G = T - 20 log10 p (framework_plan.md, Eq. 564)
    std::string note;       // the comment written into the copy (its LIST INFO chunk's ICMT)
    std::string error;      // why no copy was made
};
// A stream's normalized copy, from its sidecar: its raw frames times one gain g = 10^(T/20) / p for all its channels,
// p the largest absolute sample over the whole file and T = target_db (framework_plan.md, Section 164.3, Eq. 564), as
// 24-bit integer PCM in a WAV file, or RF64 past the WAV limit or when fmt is "rf64", the gain, the peak and the target
// in a comment of its own. The samples are read twice in blocks of `block` bytes (16 MiB for 0): first for p and for a
// sample that is not finite, then to write. No copy for silence (p = 0) or a sample that is not finite. out "" for the
// samples' file with the suffix .norm.wav; progress, when given, receives the share done, 0 to 1. Blocking: the gateway
// calls it without its lock.
bool rec_normalize(const std::string& sidecar, const std::string& out, double target_db, RecNormalize* r,
                   const std::string& fmt = "auto", size_t block = 0,
                   const std::function<void(double)>& progress = {});
// The comment of a normalized copy (the ICMT of its LIST INFO chunk before the samples), "" when it has none.
std::string rec_norm_note(const std::string& path);
"""),
]

NORMALIZE_CPP = r'''
// ---- a normalized copy for listening (framework_plan.md, Sections 164.3 and 164.4) ---------------------------------

static const uint16_t kWaveFormatPcm = 1, kWaveFormatExtensible = 0xFFFE;

// The fmt chunk of 24-bit integer PCM: the tag WAVE_FORMAT_PCM for one or two channels; for more, which that tag does
// not describe unambiguously, WAVE_FORMAT_EXTENSIBLE with the PCM subtype KSDATAFORMAT_SUBTYPE_PCM and the channel mask
// 0, KSAUDIO_SPEAKER_DIRECTOUT, no speaker positions (Microsoft, "WAVEFORMATEXTENSIBLE structure (mmreg.h)", members
// and Remarks, https://learn.microsoft.com/en-us/windows/win32/api/mmreg/ns-mmreg-waveformatextensible).
static std::string pcm24_fmt_chunk(uint32_t rate, uint16_t channels) {
    const uint16_t block = static_cast<uint16_t>(channels * 3);
    const bool extensible = channels > 2;
    std::string s = "fmt ";
    put_u32(&s, extensible ? 40 : 16);
    put_u16(&s, extensible ? kWaveFormatExtensible : kWaveFormatPcm);
    put_u16(&s, channels);
    put_u32(&s, rate);
    put_u32(&s, rate * block);
    put_u16(&s, block);
    put_u16(&s, 24);
    if (extensible) {
        put_u16(&s, 22);  // cbSize: the extension's bytes
        put_u16(&s, 24);  // wValidBitsPerSample
        put_u32(&s, 0);   // dwChannelMask
        // SubFormat, the GUID 00000001-0000-0010-8000-00AA00389B71 as stored (its first three fields little-endian)
        static const unsigned char kPcm[16] = {0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00,
                                               0x80, 0x00, 0x00, 0xAA, 0x00, 0x38, 0x9B, 0x71};
        s.append(reinterpret_cast<const char*>(kPcm), sizeof kPcm);
    }
    return s;
}

// A LIST chunk of type INFO with the program's name (ISFT) and a comment (ICMT), each a text ending in a zero byte and
// padded to an even length (IBM and Microsoft, "Multimedia Programming Interface and Data Specifications 1.0", 1991,
// the INFO list chunk).
static std::string info_chunk(const std::string& comment) {
    std::string body = "INFO";
    for (const auto& [id, text] : {std::pair<std::string, std::string>{"ISFT", "soundcardlab"}, {"ICMT", comment}}) {
        const std::string z = text + '\0';
        body += id;
        put_u32(&body, static_cast<uint32_t>(z.size()));
        body += z;
        if (z.size() % 2) body += '\0';
    }
    std::string s = "LIST";
    put_u32(&s, static_cast<uint32_t>(body.size()));
    return s + body;
}

bool rec_normalize(const std::string& sidecar, const std::string& out_given, double target_db, RecNormalize* r,
                   const std::string& fmt_given, size_t block, const std::function<void(double)>& progress) {
    *r = RecNormalize{};
    std::string text;
    if (!read_file(sidecar, &text)) {
        r->error = "the sidecar " + path_name(sidecar) + " cannot be read";
        return false;
    }
    yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    yyjson_val* side = doc ? yyjson_doc_get_root(doc) : nullptr;
    yyjson_val* files = side && yyjson_is_obj(side) ? yyjson_obj_get(side, "files") : nullptr;
    yyjson_val* samples = files && yyjson_is_obj(files) ? yyjson_obj_get(files, "samples") : nullptr;
    int64_t rate = 0, channels = 0;
    const bool known = yyjson_is_str(samples) && py_int_of(yyjson_obj_get(side, "sample_rate"), &rate) &&
                       py_int_of(yyjson_obj_get(side, "channels"), &channels);
    const std::string raw = known ? rec_local_file(path_parent(sidecar), yyjson_get_str(samples)) : "";
    if (doc) yyjson_doc_free(doc);
    if (!known || channels <= 0 || channels > UINT16_MAX / 3 || rate <= 0 ||
        static_cast<uint64_t>(rate) > UINT32_MAX / (static_cast<uint64_t>(channels) * 3)) {
        r->error = "the sidecar names no samples file, sample rate or channels";
        return false;
    }
    if (raw.empty()) {
        r->error = "the samples file is outside the recording folder";
        return false;
    }
    std::error_code ec;
    const uint64_t raw_bytes = std::filesystem::file_size(fs_path(raw), ec);
    if (ec) {
        r->error = py_oserror(ec.value(), raw);
        return false;
    }
    const uint64_t in_frame = 4 * static_cast<uint64_t>(channels), frames = raw_bytes / in_frame;
    const uint64_t in_bytes = frames * in_frame;  // whole frames: a part frame at the end is left out
    const uint64_t want = block ? block : kChunk;
    const size_t chunk = static_cast<size_t>(std::max<uint64_t>(in_frame, want - want % in_frame));
    std::FILE* src = open_file(raw, "rb");
    if (src == nullptr) {
        r->error = py_oserror(errno, raw);
        return false;
    }
    std::vector<float> in(chunk / 4);
    const auto report = [&](double share) {
        if (progress) progress(std::min(1.0, std::max(0.0, share)));
    };
    // The first read: p, the largest absolute sample, and no sample that is not finite.
    double p = 0.0;
    uint64_t done = 0;
    while (done < in_bytes) {
        const size_t n = static_cast<size_t>(std::min<uint64_t>(chunk, in_bytes - done));
        if (std::fread(in.data(), 1, n, src) != n) {
            r->error = py_oserror(errno ? errno : EIO, raw);
            std::fclose(src);
            return false;
        }
        for (size_t i = 0; i < n / 4; ++i) {
            const float v = in[i];
            if (!std::isfinite(v)) {
                r->error = "frame " + std::to_string((done / 4 + i) / static_cast<uint64_t>(channels)) +
                           " holds a sample that is not finite";
                std::fclose(src);
                return false;
            }
            p = std::max(p, static_cast<double>(std::fabs(v)));
        }
        done += n;
        report(0.5 * static_cast<double>(done) / static_cast<double>(in_bytes));
    }
    if (!(p > 0.0)) {
        r->error = frames ? "every sample is 0, silence: there is nothing to raise" : "the recording holds no frame";
        std::fclose(src);
        return false;
    }
    // framework_plan.md, Eq. 564: P = 20 log10 p, G = T - P, g = 10^(T/20) / p
    const double g = std::pow(10.0, target_db / 20.0) / p, level = 20.0 * std::log10(p);
    r->peak = p;
    r->gain_db = target_db - level;
    char note[256];
    std::snprintf(note, sizeof note, "Normalized copy of %s: gain %+.2f dB, sample peak %.2f dBFS to %.2f dBFS",
                  path_name(raw).c_str(), r->gain_db, level, target_db);
    r->note = note;
    // The second read: each sample times g, as 24-bit integer PCM.
    const uint64_t out_bytes = frames * 3 * static_cast<uint64_t>(channels), pad = out_bytes % 2;
    const std::string fmtc = pcm24_fmt_chunk(static_cast<uint32_t>(rate), static_cast<uint16_t>(channels));
    const std::string info = info_chunk(r->note);
    const uint64_t wav_riff = 4 + fmtc.size() + info.size() + 8 + out_bytes + pad;
    const std::string fmt = fmt_given == "auto" ? (wav_riff < (1ull << 32) ? "wav" : "rf64") : fmt_given;
    if ((fmt != "wav" && fmt != "rf64") || (fmt == "wav" && wav_riff >= (1ull << 32))) {
        r->error = fmt == "wav" ? "too long for a WAV file: use rf64" : "the format is wav, rf64 or auto";
        std::fclose(src);
        return false;
    }
    const std::string out = out_given.empty() ? path_with_suffix(raw, kRecNormSuffix) : py_path(out_given);
    std::string head;
    if (fmt == "wav") {
        head = "RIFF";
        put_u32(&head, static_cast<uint32_t>(wav_riff));
        head += "WAVE" + fmtc + info + "data";
        put_u32(&head, static_cast<uint32_t>(out_bytes));
    } else {  // RF64 (EBU Tech 3306), as rec_export writes it: the sizes in the ds64 chunk
        std::string ds64 = "ds64";
        put_u32(&ds64, 28);
        put_u64(&ds64, 4 + 36 + fmtc.size() + info.size() + 8 + out_bytes + pad);  // riffSize
        put_u64(&ds64, out_bytes);                                                 // dataSize
        put_u64(&ds64, frames);                                                    // sampleCount
        put_u32(&ds64, 0);                                                         // tableLength
        head = "RF64";
        put_u32(&head, 0xFFFFFFFFu);
        head += "WAVE" + ds64 + fmtc + info + "data";
        put_u32(&head, 0xFFFFFFFFu);
    }
    const std::string temp = rec_export_temp(out);
    std::FILE* dst = open_file(temp, "wbx");
    if (dst == nullptr) {
        r->error = py_oserror(errno, out);
        std::fclose(src);
        return false;
    }
    bool ok = std::fseek(src, 0, SEEK_SET) == 0 && std::fwrite(head.data(), 1, head.size(), dst) == head.size();
    std::vector<unsigned char> pcm(chunk / 4 * 3);
    done = 0;
    while (ok && done < in_bytes) {
        const size_t n = static_cast<size_t>(std::min<uint64_t>(chunk, in_bytes - done));
        ok = std::fread(in.data(), 1, n, src) == n;
        size_t k = 0;
        for (size_t i = 0; ok && i < n / 4; ++i) {
            // full scale 1 to 2^23, the 24-bit integers' own full scale, kept to their range (-2^23 to 2^23 - 1)
            const double y = std::nearbyint(static_cast<double>(in[i]) * g * 8388608.0);
            const int32_t q = static_cast<int32_t>(std::clamp(y, -8388608.0, 8388607.0));
            pcm[k++] = static_cast<unsigned char>(q & 0xFF);
            pcm[k++] = static_cast<unsigned char>((q >> 8) & 0xFF);
            pcm[k++] = static_cast<unsigned char>((q >> 16) & 0xFF);
        }
        ok = ok && std::fwrite(pcm.data(), 1, k, dst) == k;
        if (ok) done += n;
        report(0.5 + 0.5 * static_cast<double>(done) / static_cast<double>(in_bytes));
    }
    if (ok && pad) ok = std::fputc(0, dst) != EOF;  // chunks are padded to an even length
    const int write_errno = errno;
    std::fclose(src);
    if (std::fclose(dst) != 0) ok = false;
    if (!ok) {
        path_unlink(temp);
        r->error = py_oserror(write_errno ? write_errno : EIO, out);
        return false;
    }
    if (!replace_file(temp, out, &r->error)) {
        path_unlink(temp);
        return false;
    }
    r->out = out;
    r->fmt = fmt;
    r->frames = frames;
    return true;
}

std::string rec_norm_note(const std::string& path) {
    std::FILE* f = open_file(path, "rb");
    if (f == nullptr) return "";
    std::string head(4096, '\0');
    head.resize(std::fread(head.data(), 1, head.size(), f));
    std::fclose(f);
    const auto u32 = [&](size_t at) {
        uint32_t v = 0;
        for (int i = 3; i >= 0; --i) v = (v << 8) | static_cast<unsigned char>(head[at + static_cast<size_t>(i)]);
        return static_cast<uint64_t>(v);
    };
    if (head.size() < 12 || (head.compare(0, 4, "RIFF") != 0 && head.compare(0, 4, "RF64") != 0) ||
        head.compare(8, 4, "WAVE") != 0) return "";
    for (uint64_t at = 12; at + 8 <= head.size();) {
        const uint64_t size = u32(static_cast<size_t>(at) + 4);
        if (head.compare(static_cast<size_t>(at), 4, "data") == 0) break;  // the comment comes before the samples
        if (head.compare(static_cast<size_t>(at), 4, "LIST") == 0 && at + 12 <= head.size() &&
            head.compare(static_cast<size_t>(at) + 8, 4, "INFO") == 0) {
            const uint64_t end = std::min<uint64_t>(head.size(), at + 8 + size);
            for (uint64_t i = at + 12; i + 8 <= end;) {
                const uint64_t n = u32(static_cast<size_t>(i) + 4);
                if (head.compare(static_cast<size_t>(i), 4, "ICMT") == 0) {
                    std::string t = head.substr(static_cast<size_t>(i) + 8,
                                                static_cast<size_t>(std::min<uint64_t>(n, head.size() - i - 8)));
                    while (!t.empty() && t.back() == '\0') t.pop_back();
                    return t;
                }
                i += 8 + n + (n % 2);
            }
        }
        at += 8 + size + (size % 2);
    }
    return "";
}
'''

FILES_CPP = [
    ("""    for (const char* suffix : {".status.json", ".log", ".stop", ".f32", ".blocks", ".json", ".wav", ".h5"}) {
        const size_t n = std::strlen(suffix);
        if (!file.ends_with(suffix)) continue;
        *ext = suffix;
        *name = file.substr(0, file.size() - n);
        stream->clear();
        if (*ext == ".f32" || *ext == ".blocks" || *ext == ".json" || *ext == ".wav" || *ext == ".h5") {
""", """    // a stream's normalized copy, NAME_STREAM.norm.wav (framework_plan.md, Section 164.4), before its plain WAV
    for (const char* suffix :
         {".status.json", ".log", ".stop", ".f32", ".blocks", ".json", ".norm.wav", ".wav", ".h5"}) {
        const size_t n = std::strlen(suffix);
        if (!file.ends_with(suffix)) continue;
        *ext = suffix;
        *name = file.substr(0, file.size() - n);
        stream->clear();
        if (*ext != ".status.json" && *ext != ".log" && *ext != ".stop") {
"""),
    ("APPEND", NORMALIZE_CPP),
]

WEB_H = [
    ("""bool record_web_delete(const Msg* message);
""", """bool record_web_delete(const Msg* message);
// A stream's normalized copy, the files message's action normalize with the stream's sidecar (framework_plan.md,
// Section 164.4): made in a task of its own; the reply goes to the data folder's line.
bool record_web_normalize(const Msg* message);
"""),
]

WEB_CPP = [
    ("""#include <algorithm>
#include <chrono>
#include <cstring>
#include <map>
#include <set>
""", """#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <map>
#include <memory>
#include <set>
"""),
    ("""// The exports the WAV and HDF5 links run now (ui_audit.md, FIL-22): "SIDECAR|wav" or "SIDECAR|h5", SIDECAR the
// folder joined with the sidecar's name, as record.cpp keys its own; a second request for one that runs is refused.
std::set<std::string> g_route_exports;
""", """// The exports the WAV and HDF5 links run now (ui_audit.md, FIL-22): "SIDECAR|wav" or "SIDECAR|h5", SIDECAR the
// folder joined with the sidecar's name, as record.cpp keys its own; a second request for one that runs is refused.
// A stream's normalized copy being made is "SIDECAR|norm" here too (framework_plan.md, Section 164.4).
std::set<std::string> g_route_exports;
// The normalized copies being made, by their keys in g_route_exports, and each one's share done, which its task sets
// and the listing reads (norm_done).
std::map<std::string, std::shared_ptr<std::atomic<double>>> g_norm_progress;
"""),
    ("""// An export's temporary file (rec_export_temp: OUT.PID.SERIAL.tmp, OUT a recording's .wav or .h5): the name of the file
// it becomes, or "" for any other name.
""", """// An export's temporary file (rec_export_temp: OUT.PID.SERIAL.tmp, OUT a recording's .wav or .h5, or a stream's
// normalized copy .norm.wav): the name of the file it becomes, or "" for any other name.
"""),
    ("""    return rec_file_parts(base, &name, &stream, &ext) && (ext == ".wav" || ext == ".h5") ? base : "";
""", """    if (!rec_file_parts(base, &name, &stream, &ext)) return "";
    return ext == ".wav" || ext == ".h5" || ext == kRecNormSuffix ? base : "";
"""),
    ("""// The exports running now, of the Record panel (record.cpp) and of the links: "SIDECAR|wav" and "SIDECAR|h5".
""", """// The exports running now, of the Record panel (record.cpp) and of the links: "SIDECAR|wav" and "SIDECAR|h5"; and the
// normalized copies being made, "SIDECAR|norm".
"""),
    ("""                 const std::string& folder, const Running& running) {
""", """                 const std::string& folder, const Running& running,
                 const std::map<std::string, double>& norm_shares) {
"""),
    ("""    const File* h5 = nullptr;
    for (const auto& f : files) {
        if (f.file == raw) samples = &f;
        if (f.file == stem + ".wav" && f.modified >= sidecar.modified) wav = &f;
        if (f.file == stem + ".h5" && f.modified >= sidecar.modified) h5 = &f;
    }
""", """    const File* h5 = nullptr;
    const File* norm = nullptr;
    for (const auto& f : files) {
        if (f.file == raw) samples = &f;
        if (f.file == stem + ".wav" && f.modified >= sidecar.modified) wav = &f;
        if (f.file == stem + ".h5" && f.modified >= sidecar.modified) h5 = &f;
        if (f.file == stem + kRecNormSuffix && f.modified >= sidecar.modified) norm = &f;
    }
"""),
    ("""    share("wav_done", wav, ".wav");
    share("h5_done", h5, ".h5");
}
""", """    share("wav_done", wav, ".wav");
    share("h5_done", h5, ".h5");
    // The stream's normalized copy (framework_plan.md, Section 164.4): whether one is there, newer than the sidecar
    // (an older one counts as none, so that it is made again), its comment with the gain, whether one is being made
    // now, and the share of it done.
    jset_bool(d, stream, "norm", norm != nullptr);
    if (norm != nullptr) jset_str(d, stream, "norm_note", rec_norm_note(fs_text(norm->path)));
    else jset_null(d, stream, "norm_note");
    const auto making = norm_shares.find(key + "|norm");
    jset_bool(d, stream, "norm_making", making != norm_shares.end());
    if (making != norm_shares.end()) jset_num(d, stream, "norm_done", making->second);
    else jset_null(d, stream, "norm_done");
}
"""),
    ("""    for (const auto& [sidecar, kind] : record_exports_now()) exports.insert(sidecar + "|" + kind);
    gw_unlock();
""", """    for (const auto& [sidecar, kind] : record_exports_now()) exports.insert(sidecar + "|" + kind);
    std::map<std::string, double> norm_shares;  // the normalized copies being made and their shares done
    for (const auto& [key, share] : g_norm_progress) norm_shares[key] = share->load();
    gw_unlock();
"""),
    ("""                export_info(d, item, f, side, files, temps, folder, exports);
""", """                export_info(d, item, f, side, files, temps, folder, exports, norm_shares);
"""),
    ("""void record_web_set_snapshots_hook(RecordWebSnapshots fill) { g_snapshots = fill; }
""", """// A stream's normalized copy (framework_plan.md, Section 164.4), at the Files page's asking: the files message's action
// normalize with the stream's sidecar. Made in a task of its own, as the links' exports are, one at a time for a
// stream, while its recording neither starts, runs nor is deleted; its reply goes to the data folder's line.
bool record_web_normalize(const Msg* m) {
    if (!mstr_is(m, "action", "normalize")) return false;
    const auto folder = record_folder(), file = mstr(m, "sidecar", "");
    std::string name, stream, ext;
    const bool named = rec_file_parts(file, &name, &stream, &ext) && ext == ".json";
    const auto source = named ? rec_local_file(folder, file) : "";
    const auto key = path_join(folder, file) + "|norm";
    if (source.empty() || !path_is_file(source) || record_busy(folder, name) ||
        g_pending_deletes.contains(path_join(folder, name)) || g_route_exports.contains(key)) {
        record_web_folder_say("Not normalized: choose a finished recording's stream whose copy is not being made.",
                              true);
        return true;
    }
    g_route_exports.insert(key);
    auto share = std::make_shared<std::atomic<double>>(0.0);
    g_norm_progress[key] = share;
    gw_spawn([folder, source, key, share, name, stream] {
        gw_unlock();
        std::string error;
        RecNormalize r;
        if (running_names(folder).contains(name)) {
            error = name + " is still recording; stop it first.";
        } else {
            const auto doc = rec_read_json(source);
            auto* side = yyjson_doc_get_root(doc.get());
            const auto raw = text(yyjson_obj_get(side, "files"), "samples");
            const auto out = rec_local_file(folder, path_with_suffix(raw, kRecNormSuffix));
            if (text(side, "phase") != "ended") error = "the recording has not ended.";
            else if (raw != name + "_" + stream + ".f32" || out.empty())
                error = "the recording sidecar does not name the expected samples.";
            else if (!rec_normalize(source, out, kRecNormTargetDb, &r, "auto", 0,
                                    [&share](double x) { share->store(x); }))
                error = r.error + ".";
        }
        gw_lock();
        g_route_exports.erase(key);
        g_norm_progress.erase(key);
        char done[320] = {};
        if (error.empty())
            std::snprintf(done, sizeof done, "Made %s: gain %+.2f dB, sample peak %.2f dBFS to %.2f dBFS.",
                          path_name(r.out).c_str(), r.gain_db, 20.0 * std::log10(r.peak), kRecNormTargetDb);
        // the task keeps the origin of the request that spawned it (gw_spawn), so the reply answers that page
        record_web_folder_say(error.empty() ? std::string(done) : "Not normalized: " + error, !error.empty());
    });
    return true;
}

void record_web_set_snapshots_hook(RecordWebSnapshots fill) { g_snapshots = fill; }
"""),
]

FILES_DISPATCH = [
    ("""        record_web_delete(m);  // the recordings' part (record_web.cpp) says what it did, on the folder's line
""", """        record_web_delete(m);  // the recordings' part (record_web.cpp) says what it did, on the folder's line
    } else if (action == "normalize") {
        record_web_normalize(m);  // a stream's normalized copy (record_web.cpp; framework_plan.md, Section 164.4)
"""),
]

PAGE_JS = [
    ("""// The exports this page started, against the new listing: one whose file the listing shows is done; one the gateway
""", """// A stream's normalized copy for listening in other programs (framework_plan.md, Section 164.4, the user's choices):
// Normalize asks the gateway to add NAME_STREAM.norm.wav to the recording, 24-bit, one gain for all its channels that
// brings its largest sample to −1 dBFS; the recording's own files stay as they are. While the copy is made, its share
// done stands in the button's place, as an export's does; once it is there, a link downloads it, the gain in its
// title. A click marks the stream until the listing shows the copy being made or made, or for 5 s (a refusal is said
// on the folder's line).
const normalizing = new Map();  // sidecar -> when this page asked for its copy

function normCell(s) {
    const file = s.sidecar.replace(/\\.json$/, ".norm.wav");
    if (s.norm) return link(`/api/download/${file}`, "Normalized WAV", s.norm_note || file);
    if (s.norm_making || normalizing.has(s.sidecar)) {
        const pct = s.norm_making && typeof s.norm_done === "number" ? String(Math.floor(100 * s.norm_done)) : "-";
        return `<span style="white-space: nowrap" title="${esc(`Writing ${file} into the data folder`)}">Normalize ` +
               `<span class="fw" style="width:3ch">${pct}</span> %</span>`;
    }
    return `<button type="button" data-act="normalize" data-side="${esc(s.sidecar)}" ` +
           `title="${esc(`Adds ${file} to the recording, its largest sample at −1 dBFS`)}">Normalize</button>`;
}

function followNormalizing() {
    if (!listing || !normalizing.size) return;
    const streams = new Map();
    for (const r of listing.recordings) for (const s of r.streams) streams.set(s.sidecar, s);
    for (const [side, at] of [...normalizing.entries()]) {
        const s = streams.get(side);
        if (!s || s.norm || s.norm_making || Date.now() - at > 5000) normalizing.delete(side);
    }
}

// The exports this page started, against the new listing: one whose file the listing shows is done; one the gateway
"""),
    ("""    listing = d;
    followExports();
""", """    listing = d;
    followExports();
    followNormalizing();
"""),
    ("""            const files = ended ? " " + exportCell(r.name, s, "wav") + (d.hdf5 ? " " + exportCell(r.name, s, "h5") : "") : "";
""", """            const files = !ended ? "" : " " + exportCell(r.name, s, "wav") +
                (d.hdf5 ? " " + exportCell(r.name, s, "h5") : "") + " " + normCell(s);
"""),
    ("""    const what = b.dataset.act === "delete_recording" ? "recording" : "snapshot";
""", """    if (b.dataset.act === "normalize") {  // a stream's normalized copy (framework_plan.md, Section 164.4): no question
        folderDismissed = null;
        if (!send({type: "files", action: "normalize", sidecar: b.dataset.side}, "folder")) return;
        normalizing.set(b.dataset.side, Date.now());
        setTimeout(() => { if (listing) showListing(listing); }, 0);
        setTimeout(refresh, 500);
        return;
    }
    const what = b.dataset.act === "delete_recording" ? "recording" : "snapshot";
"""),
]

PAGE_HTML = [
    ("""                <h2 style="margin-top: 12px">Recordings</h2>
""", """                <h2 style="margin-top: 12px">Recordings<button type="button" class="info" id="rec-files-help-i" data-info="rec-files-help" aria-label="Information">&#xE946;</button><span id="rec-files-help" class="info-pop" popover="manual">Export as WAV and Export as HDF5 write a stream's samples into the data folder, then download them. Normalize adds a copy for listening in other programs to the recording, NAME_STREAM.norm.wav: 24-bit, one gain for all its channels that brings its largest sample to −1 dBFS; the gain is in its link's tooltip and in the file's comment. The copy is listed, zipped and deleted with the recording. Measurements use the recording itself.</span></h2>
"""),
]

PAGE_CHECK = [
    ("""// Section 86.13): its rows, links and Delete, and a refused Delete on the folder's line. No browser and no gateway
// are used.
""", """// Section 86.13): its rows, links and Delete, and a refused Delete on the folder's line; and a stream's normalized copy
// (framework_plan.md, Section 164.4): its button, the message a click sends, its share done while it is made and its
// link. No browser and no gateway are used.
"""),
    ("""// ---- the folder's tables while the listing cannot be read: since when they are old (interfaces.md, Section 8.3) ----
""", """// ---- a stream's normalized copy (framework_plan.md, Section 164.4) -------------------------------------------------
const NORM = JSON.parse(JSON.stringify(EXPORTS));
Object.assign(NORM.recordings[0].streams[0], {norm: false, norm_note: null, norm_making: false, norm_done: null});
show(NORM);
check("the normalized copy: a Normalize button that names the stream's sidecar (1 = yes)",
      rowOf().includes('<button type="button" data-act="normalize" data-side="rec-x_input.json"') &&
      rowOf().includes(">Normalize</button>") ? 1 : 0, 1, 0);
const sentBefore = sent.length, confirmsBefore = confirms.length;
run("onFolderClick")({target: {dataset: {act: "normalize", side: "rec-x_input.json"}}});
const normAsk = sent[sent.length - 1];
check("  a click sends files/normalize with the sidecar and asks nothing (1 = yes)",
      sent.length === sentBefore + 1 && normAsk.type === "files" && normAsk.action === "normalize" &&
      normAsk.sidecar === "rec-x_input.json" && confirms.length === confirmsBefore ? 1 : 0, 1, 0);
show(NORM);
check("  then its progress in the button's place until the listing shows the copy (1 = yes)",
      /Normalize <span class="fw" style="width:3ch">-<\\/span> %/.test(rowOf()) &&
      !rowOf().includes(">Normalize</button>") ? 1 : 0, 1, 0);
const normMaking = JSON.parse(JSON.stringify(NORM));
Object.assign(normMaking.recordings[0].streams[0], {norm_making: true, norm_done: 0.731});
show(normMaking);
check("  the share done from the listing, in a fixed box (1 = yes)",
      /Normalize <span class="fw" style="width:3ch">73<\\/span> %/.test(rowOf()) ? 1 : 0, 1, 0);
const normMade = JSON.parse(JSON.stringify(NORM));
Object.assign(normMade.recordings[0].streams[0], {norm: true,
    norm_note: "Normalized copy of rec-x_input.f32: gain +39.00 dB, sample peak -40.00 dBFS to -1.00 dBFS"});
show(normMade);
check("  once made, a link that downloads it, the gain in its title (1 = yes)",
      rowOf().includes('<a href="/api/download/rec-x_input.norm.wav" download title="Normalized copy of ' +
                       'rec-x_input.f32: gain +39.00 dB') && rowOf().includes(">Normalized WAV</a>") ? 1 : 0, 1, 0);

// ---- the folder's tables while the listing cannot be read: since when they are old (interfaces.md, Section 8.3) ----
"""),
]

# In the order of the commit.
FILES = {"files_h": ("gateway/src/record_files.h", FILES_H),
         "files_cpp": ("gateway/src/record_files.cpp", FILES_CPP),
         "web_h": ("gateway/src/record_web.h", WEB_H),
         "web_cpp": ("gateway/src/record_web.cpp", WEB_CPP),
         "dispatch": ("gateway/src/files.cpp", FILES_DISPATCH),
         "page_js": ("frontend/web/files.js", PAGE_JS),
         "page_html": ("frontend/web/files.html", PAGE_HTML),
         "page_check": ("frontend/checks/files_page_check.js", PAGE_CHECK)}


def edit(path, pairs):
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if a == "APPEND":
            t = t.rstrip("\n") + "\n" + b
            continue
        if t.count(a) != 1:
            sys.exit(f"{path}: not once ({t.count(a)}): {a[:70]}")
        t = t.replace(a, b)
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("edited", path)


def main():
    if sys.argv[1] == "--file":
        edit(sys.argv[2], FILES[sys.argv[3]][1])
        return
    root = Path(sys.argv[1])
    for key in sys.argv[2:] or list(FILES):
        rel, pairs = FILES[key]
        edit(root / rel, pairs)


if __name__ == "__main__":
    main()
