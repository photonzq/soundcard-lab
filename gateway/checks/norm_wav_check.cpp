// The normalized copy of a recording's stream (record_files.cpp: rec_normalize, rec_norm_note, rec_file_parts;
// record_web.cpp: the files message's action normalize and the listing; framework_plan.md, Sections 164.3 and 164.4),
// without an engine:
//
//   1. rec_normalize on made-up recordings in a temporary folder. A stereo second at 48 kHz, a 1 kHz sine of peak 0.01
//      on the left and a 2 kHz sine of peak 0.001 on the right (the test file of Section 164.1): the gain of +39 dB to
//      a peak of -1 dBFS, the header (24-bit integer PCM, two channels, 48 kHz), the comment read back, every sample
//      the source's times the one gain to the nearest step, the two channels' 20 dB apart kept. Then a peak in the last
//      of many small blocks, with the share done rising to 1; zeros kept zeros; a negative peak; a peak above full
//      scale lowered; silence and a sample that is not finite refused, with no file left; RF64 when asked; a mono file
//      of an odd frame count padded; three channels as WAVE_FORMAT_EXTENSIBLE.
//   2. The names: NAME_STREAM.norm.wav is one of the recording's files, its plain WAV as before.
//   3. The gateway, its HTTP server on a port of its own and its data folder a temporary one: the listing before and
//      after the copy (norm, norm_note, norm_making), the action normalize and its reply, a second request while one
//      runs refused, a recording that has not ended refused, the copy's download, the recording's Zip holding it, its
//      Delete removing it, and the ordinary WAV export byte for byte the same with the copy there.
//
// Each check prints ok or FAIL, its name, the value, the reference, the error and the tolerance; the count failed at
// the end; the program exits 1 if any failed.
//
//     norm_wav_check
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

#include "civetweb.h"
#include "engine_link.h"
#include "gw.h"
#include "json.h"
#include "record_files.h"
#include "server.h"

namespace fs = std::filesystem;

static int g_checks = 0, g_failed = 0;

static std::string num(double v) {
    char b[48];
    std::snprintf(b, sizeof b, "%.10g", v);
    return b;
}

static void report(bool ok, const std::string& name, const std::string& value, const std::string& reference,
                   const std::string& error, const std::string& tolerance) {
    ++g_checks;
    g_failed += !ok;
    std::printf("%s %s: value %s, reference %s, error %s, tolerance %s\n", ok ? "ok   " : "FAIL ", name.c_str(),
                value.c_str(), reference.c_str(), error.c_str(), tolerance.c_str());
}

static void check_num(const std::string& name, double value, double reference, double tol) {
    const double err = std::fabs(value - reference);
    report(err <= tol, name, num(value), num(reference), num(err), num(tol));
}

static void check_int(const std::string& name, int64_t value, int64_t reference) {
    report(value == reference, name, std::to_string(value), std::to_string(reference),
           std::to_string(value - reference), "0");
}

static void check_text(const std::string& name, const std::string& value, const std::string& reference) {
    report(value == reference, name, "\"" + value + "\"", "\"" + reference + "\"", value == reference ? "0" : "differs",
           "0");
}

static void check_yes(const std::string& name, bool yes) {
    report(yes, name + " (1 = yes)", yes ? "1" : "0", "1", yes ? "0" : "1", "0");
}

// ---- made-up recordings, and the copies read back -------------------------------------------------------------------

static std::string json_text(const std::string& s) {  // a JSON string's content
    std::string out;
    for (char c : s) {
        if (c == '\\' || c == '"') out += '\\';
        out += c;
    }
    return out;
}

// NAME_STREAM.f32 of the frames (interleaved), and its sidecar NAME_STREAM.json as the recorder writes it at the end.
static void write_recording(const fs::path& dir, const std::string& name, const std::string& stream, int rate,
                            int channels, const std::vector<float>& samples, const char* phase = "ended") {
    const std::string stem = name + "_" + stream;
    std::ofstream(dir / (stem + ".f32"), std::ios::binary)
        .write(reinterpret_cast<const char*>(samples.data()), static_cast<std::streamsize>(samples.size() * 4));
    const size_t frames = samples.size() / static_cast<size_t>(channels);
    std::ofstream(dir / (stem + ".json"), std::ios::binary)
        << "{\"phase\": \"" << phase << "\", \"started_utc\": \"2026-12-26T00:00:00Z\", \"stream\": {\"device\": "
        << "\"check\", \"direction\": \"" << stream << "\"}, \"sample_rate\": " << rate << ", \"channels\": "
        << channels << ", \"sample_format\": \"float32\", \"first_index\": 0, \"files\": {\"samples\": \"" << stem
        << ".f32\", \"blocks\": \"" << stem << ".blocks\"}, \"frames\": " << frames
        << ", \"frames_missed\": 0, \"missed\": [], \"ended\": \"complete\"}";
}

static std::string read_bytes(const fs::path& p) {
    std::ifstream f(p, std::ios::binary);
    return std::string((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
}

static uint64_t le(const std::string& s, size_t at, int n) {
    uint64_t v = 0;
    for (int i = n - 1; i >= 0; --i) v = (v << 8) | static_cast<unsigned char>(s[at + static_cast<size_t>(i)]);
    return v;
}

struct Wav {
    std::string kind;  // "RIFF" or "RF64"
    uint64_t riff = 0, file = 0, data_bytes = 0;
    uint64_t ds64_riff = 0, ds64_data = 0, ds64_frames = 0;
    uint64_t tag = 0, channels = 0, rate = 0, byte_rate = 0, block = 0, bits = 0, cb = 0, valid = 0, mask = 0;
    std::string guid;
    std::vector<int32_t> samples;  // the 24-bit integers, sign-extended
};

static Wav read_wav(const fs::path& p) {
    Wav w;
    const std::string s = read_bytes(p);
    w.file = s.size();
    if (s.size() < 12) return w;
    w.kind = s.substr(0, 4);
    w.riff = le(s, 4, 4);
    for (size_t at = 12; at + 8 <= s.size();) {
        const std::string id = s.substr(at, 4);
        uint64_t size = le(s, at + 4, 4);
        if (id == "ds64") {
            w.ds64_riff = le(s, at + 8, 8);
            w.ds64_data = le(s, at + 16, 8);
            w.ds64_frames = le(s, at + 24, 8);
        } else if (id == "fmt ") {
            w.tag = le(s, at + 8, 2);
            w.channels = le(s, at + 10, 2);
            w.rate = le(s, at + 12, 4);
            w.byte_rate = le(s, at + 16, 4);
            w.block = le(s, at + 20, 2);
            w.bits = le(s, at + 22, 2);
            if (size >= 40) {
                w.cb = le(s, at + 24, 2);
                w.valid = le(s, at + 26, 2);
                w.mask = le(s, at + 28, 4);
                w.guid = s.substr(at + 32, 16);
            }
        } else if (id == "data") {
            if (w.kind == "RF64") size = w.ds64_data;
            w.data_bytes = size;
            for (uint64_t i = 0; i + 3 <= size && at + 8 + i + 3 <= s.size(); i += 3) {
                int32_t v = static_cast<int32_t>(le(s, static_cast<size_t>(at + 8 + i), 3));
                if (v & 0x800000) v -= 0x1000000;
                w.samples.push_back(v);
            }
        }
        at += 8 + static_cast<size_t>(size) + static_cast<size_t>(size % 2);
    }
    return w;
}

// The largest absolute sample of channel c, in dBFS (full scale 2^23).
static double peak_db(const Wav& w, size_t c) {
    if (w.channels == 0) return -INFINITY;  // no fmt chunk read
    int64_t m = 0;
    for (size_t i = c; i < w.samples.size(); i += static_cast<size_t>(w.channels))
        m = std::max<int64_t>(m, std::llabs(static_cast<long long>(w.samples[i])));
    return 20.0 * std::log10(static_cast<double>(m) / 8388608.0);
}

static bool left_in(const fs::path& dir, const std::string& part) {
    for (const auto& e : fs::directory_iterator(dir))
        if (e.path().filename().string().find(part) != std::string::npos) return true;
    return false;
}

// ---- 1. the copy itself ---------------------------------------------------------------------------------------------

static void copies(const fs::path& dir) {
    std::printf("rec_normalize\n");
    const double pi = 3.14159265358979323846;
    const int rate = 48000;
    std::vector<float> st(2 * rate);
    for (int i = 0; i < rate; ++i) {
        st[2 * static_cast<size_t>(i)] = static_cast<float>(0.01 * std::sin(2 * pi * 1000.0 * i / rate));
        st[2 * static_cast<size_t>(i) + 1] = static_cast<float>(0.001 * std::sin(2 * pi * 2000.0 * i / rate));
    }
    write_recording(dir, "tone", "input", rate, 2, st);
    RecNormalize r;
    const std::string side = (dir / "tone_input.json").string();
    const bool ok = rec_normalize(side, "", kRecNormTargetDb, &r);
    check_yes("a stereo second of 0.01 and 0.001: the copy made", ok);
    check_text("  its file", fs::path(r.out).filename().string(), "tone_input.norm.wav");
    check_num("  p, the largest sample (0.01 as a float)", r.peak, static_cast<double>(0.01f), 0.0);
    check_num("  G = -1 - 20 log10 p (dB)", r.gain_db, -1.0 - 20.0 * std::log10(static_cast<double>(0.01f)), 1e-12);
    check_num("  G near +39 dB", r.gain_db, 39.0, 1e-5);
    const Wav w = read_wav(dir / "tone_input.norm.wav");
    check_text("  RIFF", w.kind, "RIFF");
    check_int("  the RIFF size, the file less 8 bytes", static_cast<int64_t>(w.riff), static_cast<int64_t>(w.file) - 8);
    check_int("  format tag, WAVE_FORMAT_PCM", static_cast<int64_t>(w.tag), 1);
    check_int("  channels", static_cast<int64_t>(w.channels), 2);
    check_int("  sample rate", static_cast<int64_t>(w.rate), rate);
    check_int("  bits", static_cast<int64_t>(w.bits), 24);
    check_int("  block align, 2 x 3 bytes", static_cast<int64_t>(w.block), 6);
    check_int("  byte rate", static_cast<int64_t>(w.byte_rate), 6 * rate);
    check_int("  data bytes, 48 000 frames x 6", static_cast<int64_t>(w.data_bytes), 6 * rate);
    check_text("  the comment read back", rec_norm_note((dir / "tone_input.norm.wav").string()),
               "Normalized copy of tone_input.f32: gain +39.00 dB, sample peak -40.00 dBFS to -1.00 dBFS");
    check_text("  the comment as the result gives it", r.note,
               "Normalized copy of tone_input.f32: gain +39.00 dB, sample peak -40.00 dBFS to -1.00 dBFS");
    check_num("  the left's peak (dBFS)", peak_db(w, 0), -1.0, 1e-5);
    check_num("  the right's peak, 20 dB under it (dBFS)", peak_db(w, 1), -21.0, 1e-4);
    const double g = std::pow(10.0, -1.0 / 20.0) / static_cast<double>(0.01f);
    int64_t worst = 0;
    for (size_t i = 0; i < st.size() && i < w.samples.size(); ++i)
        worst = std::max<int64_t>(worst, std::llabs(static_cast<long long>(w.samples[i]) -
                                                    std::llround(static_cast<double>(st[i]) * g * 8388608.0)));
    check_int("  every sample the source's times g, to the nearest of 2^23 steps (largest difference)", worst, 0);
    check_int("  as many samples as the source", static_cast<int64_t>(w.samples.size()),
              static_cast<int64_t>(st.size()));
    check_text("  a plain float WAV (rec_export) has no such comment",
               [&] {
                   RecExport e;
                   rec_export(side, (dir / "tone_plain.wav").string(), "auto", &e);
                   return rec_norm_note((dir / "tone_plain.wav").string());
               }(),
               "");

    // a peak in the last of many blocks, zeros kept, and the share done
    std::vector<float> mono(10007, 0.0f);
    for (size_t i = 0; i < 5000; ++i) mono[i] = 0.001f * static_cast<float>(static_cast<int>(i % 7) - 3);
    mono.back() = 0.5f;
    write_recording(dir, "late", "input", 8000, 1, mono);
    std::vector<double> shares;
    const bool late = rec_normalize((dir / "late_input.json").string(), "", kRecNormTargetDb, &r, "auto", 4096,
                                    [&](double x) { shares.push_back(x); });
    const Wav wl = read_wav(dir / "late_input.norm.wav");
    check_yes("a peak of 0.5 in the last of 10 blocks of 4096 bytes: the copy made", late);
    check_num("  p found in the last block", r.peak, 0.5, 0.0);
    check_num("  its peak (dBFS)", peak_db(wl, 0), -1.0, 1e-5);
    bool zeros = wl.samples.size() == mono.size();
    for (size_t i = 5000; zeros && i + 1 < mono.size(); ++i) zeros = wl.samples[i] == 0;
    check_yes("  the zeros of a gap stay zeros", zeros);
    bool rising = shares.size() >= 10;
    for (size_t i = 1; rising && i < shares.size(); ++i) rising = shares[i] >= shares[i - 1];
    check_yes("  the share done rises, " + std::to_string(shares.size()) + " reports", rising);
    check_num("  and ends at 1", shares.empty() ? -1.0 : shares.back(), 1.0, 0.0);
    check_int("  a mono file of 10 007 frames: 30 021 data bytes and a pad byte, an even file",
              static_cast<int64_t>(wl.file % 2), 0);
    check_int("  its RIFF size, the file less 8 bytes", static_cast<int64_t>(wl.riff),
              static_cast<int64_t>(wl.file) - 8);

    // a negative peak, and a peak above full scale lowered
    std::vector<float> neg = {0.2f, -0.25f, 0.1f, 0.0f};
    write_recording(dir, "neg", "input", 1000, 1, neg);
    rec_normalize((dir / "neg_input.json").string(), "", kRecNormTargetDb, &r);
    const Wav wn = read_wav(dir / "neg_input.norm.wav");
    check_num("a negative peak of -0.25: p", r.peak, 0.25, 0.0);
    check_int("  its sample, -round(10^(-1/20) 2^23)", wn.samples.size() > 1 ? wn.samples[1] : 0,
              -std::llround(std::pow(10.0, -1.0 / 20.0) * 8388608.0));
    std::vector<float> loud = {2.0f, -1.5f, 0.5f, 0.25f};
    write_recording(dir, "loud", "input", 1000, 1, loud);
    rec_normalize((dir / "loud_input.json").string(), "", kRecNormTargetDb, &r);
    const Wav wo = read_wav(dir / "loud_input.norm.wav");
    check_num("a peak of 2.0 above full scale: a negative gain (dB)", r.gain_db, -1.0 - 20.0 * std::log10(2.0), 1e-12);
    check_num("  its peak (dBFS)", peak_db(wo, 0), -1.0, 1e-5);

    // silence and a sample that is not finite: no copy
    write_recording(dir, "quiet", "input", 1000, 2, std::vector<float>(200, 0.0f));
    const bool quiet = rec_normalize((dir / "quiet_input.json").string(), "", kRecNormTargetDb, &r);
    check_yes("silence refused", !quiet);
    check_text("  the reason", r.error, "every sample is 0, silence: there is nothing to raise");
    check_yes("  no copy and no temporary file left", !left_in(dir, "quiet_input.norm.wav"));
    std::vector<float> bad(20, 0.1f);
    bad[15] = std::nanf("");
    write_recording(dir, "bad", "input", 1000, 2, bad);
    const bool nan = rec_normalize((dir / "bad_input.json").string(), "", kRecNormTargetDb, &r);
    check_yes("a sample that is not finite refused", !nan);
    check_text("  the reason names its frame (sample 15 of two channels: frame 7)", r.error,
               "frame 7 holds a sample that is not finite");
    check_yes("  no copy and no temporary file left", !left_in(dir, "bad_input.norm.wav"));

    // RF64 when asked: the same samples, the sizes in ds64
    rec_normalize(side, (dir / "tone_rf64.norm.wav").string(), kRecNormTargetDb, &r, "rf64");
    const Wav wr = read_wav(dir / "tone_rf64.norm.wav");
    check_text("RF64 when asked", wr.kind, "RF64");
    check_int("  ds64 riffSize, the file less 8 bytes", static_cast<int64_t>(wr.ds64_riff),
              static_cast<int64_t>(wr.file) - 8);
    check_int("  ds64 dataSize", static_cast<int64_t>(wr.ds64_data), 6 * rate);
    check_int("  ds64 sampleCount, the frames", static_cast<int64_t>(wr.ds64_frames), rate);
    check_yes("  its samples those of the WAV", wr.samples == w.samples);
    check_text("  its comment read back", rec_norm_note((dir / "tone_rf64.norm.wav").string()), r.note);

    // three channels: WAVE_FORMAT_EXTENSIBLE
    write_recording(dir, "three", "input", 1000, 3, {0.1f, 0.2f, 0.4f, -0.1f, -0.2f, -0.4f});
    rec_normalize((dir / "three_input.json").string(), "", kRecNormTargetDb, &r);
    const Wav w3 = read_wav(dir / "three_input.norm.wav");
    const std::string pcm("\x01\x00\x00\x00\x00\x00\x10\x00\x80\x00\x00\xAA\x00\x38\x9B\x71", 16);
    check_int("three channels: format tag WAVE_FORMAT_EXTENSIBLE", static_cast<int64_t>(w3.tag), 0xFFFE);
    check_int("  cbSize", static_cast<int64_t>(w3.cb), 22);
    check_int("  valid bits", static_cast<int64_t>(w3.valid), 24);
    check_int("  channel mask, no speaker positions", static_cast<int64_t>(w3.mask), 0);
    check_yes("  subformat KSDATAFORMAT_SUBTYPE_PCM", w3.guid == pcm);
    check_int("  block align, 3 x 3 bytes", static_cast<int64_t>(w3.block), 9);
    check_num("  its peak, the third channel (dBFS)", peak_db(w3, 2), -1.0, 1e-5);
}

// ---- 2. the names ---------------------------------------------------------------------------------------------------

static void names() {
    std::printf("the names\n");
    std::string name, stream, ext;
    const bool norm = rec_file_parts("rec-1_input.norm.wav", &name, &stream, &ext);
    check_yes("rec-1_input.norm.wav is one of recording rec-1's files", norm && name == "rec-1");
    check_text("  its stream", stream, "input");
    check_text("  its suffix", ext, ".norm.wav");
    const bool wav = rec_file_parts("rec-1_output.wav", &name, &stream, &ext);
    check_yes("rec-1_output.wav as before: stream output, suffix .wav", wav && stream == "output" && ext == ".wav");
    check_yes("rec-1_norm.wav is no recording's file (no stream)",
              !rec_file_parts("rec-1_norm.wav", &name, &stream, &ext));
}

// ---- 3. the gateway -------------------------------------------------------------------------------------------------

struct Reply {
    int status = 0;
    std::string body;
};

static Reply http(int port, const char* method, const std::string& path) {
    char err[160] = {};
    Reply out;
    mg_connection* c = mg_download("127.0.0.1", port, 0, err, sizeof(err),
                                   "%s %s HTTP/1.0\r\nHost: localhost\r\nContent-Length: 0\r\n"
                                   "Connection: close\r\n\r\n",
                                   method, path.c_str());
    if (!c) {
        std::printf("HTTP request failed: %s\n", err);
        return out;
    }
    const mg_response_info* info = mg_get_response_info(c);
    if (info) out.status = info->status_code;
    char data[8192];
    int n;
    while ((n = mg_read(c, data, sizeof(data))) > 0) out.body.append(data, static_cast<size_t>(n));
    mg_close_connection(c);
    return out;
}

// A page's message (page 3) handled as the gateway handles one, under its lock.
static void handle(const char* kind, const std::string& text) {
    Msg m;
    if (!msg_parse(text.data(), text.size(), &m)) {
        report(false, "parse of " + text, "not parsed", "parsed", "1", "0");
        return;
    }
    m.page = 3;
    gw_lock();
    gw_handle(kind, &m);
    gw_unlock();
    msg_free(&m);
}

// The stream of recording NAME in the listing, or null.
static yyjson_val* listed_stream(yyjson_doc* doc, const std::string& name, const std::string& stream) {
    yyjson_val* recs = yyjson_obj_get(yyjson_doc_get_root(doc), "recordings");
    size_t i, n, j, k;
    yyjson_val *rec, *s;
    yyjson_arr_foreach(recs, i, n, rec) {
        const char* rn = yyjson_get_str(yyjson_obj_get(rec, "name"));
        if (!rn || name != rn) continue;
        yyjson_arr_foreach(yyjson_obj_get(rec, "streams"), j, k, s) {
            const char* sn = yyjson_get_str(yyjson_obj_get(s, "stream"));
            if (sn && stream == sn) return s;
        }
    }
    return nullptr;
}

static std::string state_message() {
    gw_lock();
    const std::string st = gw_state_message();
    gw_unlock();
    return st;
}

static uint64_t norm_request(const std::string& st) {
    yyjson_doc* d = yyjson_read(st.data(), st.size(), 0);
    auto* files = d ? yyjson_obj_get(yyjson_doc_get_root(d), "files") : nullptr;
    const auto request = yyjson_get_uint(yyjson_obj_get(files, "norm_request"));
    if (d) yyjson_doc_free(d);
    return request;
}

static std::string folder_message() {
    const auto st = state_message();
    yyjson_doc* d = yyjson_read(st.data(), st.size(), 0);
    const char* t = d ? yyjson_get_str(yyjson_obj_get(yyjson_obj_get(yyjson_doc_get_root(d), "files"),
                                                      "folder_message")) : nullptr;
    const std::string out = t ? t : "";
    if (d) yyjson_doc_free(d);
    return out;
}

static void gateway(const fs::path& dir, int port) {
    std::printf("the gateway\n");
    handle("record", "{\"type\": \"record\", \"dir\": \"" + json_text(dir.string()) + "\"}");
    std::vector<float> st(2 * 4800);
    for (int i = 0; i < 4800; ++i) {
        st[2 * static_cast<size_t>(i)] = static_cast<float>(0.01 * std::sin(2 * 3.14159265358979323846 * i / 48.0));
        st[2 * static_cast<size_t>(i) + 1] = 0.001f;
    }
    write_recording(dir, "web", "input", 48000, 2, st);
    write_recording(dir, "busy", "input", 48000, 2, st, "recording");
    const Reply plain1 = http(port, "GET", "/api/wav/web_input.json");
    fs::remove(dir / "web_input.wav");  // exported again below, with the copy there
    Reply l = http(port, "GET", "/api/files");
    yyjson_doc* doc = yyjson_read(l.body.data(), l.body.size(), 0);
    yyjson_val* s = doc ? listed_stream(doc, "web", "input") : nullptr;
    check_yes("the listing before the copy: norm false, norm_making false, norm_note null",
              s && yyjson_is_false(yyjson_obj_get(s, "norm")) && yyjson_is_false(yyjson_obj_get(s, "norm_making")) &&
              yyjson_is_null(yyjson_obj_get(s, "norm_note")));
    if (doc) yyjson_doc_free(doc);

    // two requests at once: the second refused while the first runs (both handled under one hold of the lock)
    Msg a, b;
    const std::string ask = R"({"type":"files","action":"normalize","sidecar":"web_input.json","norm_request":1})";
    const std::string retry = R"({"type":"files","action":"normalize","sidecar":"web_input.json","norm_request":2})";
    msg_parse(ask.data(), ask.size(), &a);
    msg_parse(retry.data(), retry.size(), &b);
    a.page = b.page = 3;
    gw_lock();
    gw_handle("files", &a);
    gw_handle("files", &b);
    const std::string st2 = gw_state_message();
    gw_unlock();
    msg_free(&a);
    msg_free(&b);
    check_yes("a second request for the same copy while one runs refused",
              st2.find("Not normalized: choose a finished recording's stream whose copy is not being made.") !=
                  std::string::npos);
    check_yes("  the refusal identifies the second click", norm_request(st2) == 2);
    bool made = false;
    for (int k = 0; k < 200 && !made; ++k) {
        std::this_thread::sleep_for(std::chrono::milliseconds(50));
        made = folder_message().rfind("Made ", 0) == 0;
    }
    check_text("the reply once made", folder_message(),
               "Made web_input.norm.wav: gain +39.00 dB, sample peak -40.00 dBFS to -1.00 dBFS.");
    check_yes("  completion still identifies the first click", norm_request(state_message()) == 1);
    l = http(port, "GET", "/api/files");
    doc = yyjson_read(l.body.data(), l.body.size(), 0);
    s = doc ? listed_stream(doc, "web", "input") : nullptr;
    const char* note = s ? yyjson_get_str(yyjson_obj_get(s, "norm_note")) : nullptr;
    check_yes("the listing after: norm true, norm_making false", s && yyjson_is_true(yyjson_obj_get(s, "norm")) &&
                                                                    yyjson_is_false(yyjson_obj_get(s, "norm_making")));
    check_text("  norm_note, the copy's comment", note ? note : "",
               "Normalized copy of web_input.f32: gain +39.00 dB, sample peak -40.00 dBFS to -1.00 dBFS");
    bool listed = false;
    if (doc) {
        yyjson_val* recs = yyjson_obj_get(yyjson_doc_get_root(doc), "recordings");
        size_t i, n, j, k;
        yyjson_val *rec, *f;
        yyjson_arr_foreach(recs, i, n, rec) {
            const char* rn = yyjson_get_str(yyjson_obj_get(rec, "name"));
            if (!rn || std::strcmp(rn, "web") != 0) continue;
            yyjson_arr_foreach(yyjson_obj_get(rec, "files"), j, k, f) {
                const char* fn = yyjson_get_str(yyjson_obj_get(f, "file"));
                listed = listed || (fn && std::strcmp(fn, "web_input.norm.wav") == 0);
            }
        }
        yyjson_doc_free(doc);
    }
    check_yes("  the copy among recording web's files", listed);
    const Reply copy = http(port, "GET", "/api/download/web_input.norm.wav");
    check_yes("the copy's download, the file's bytes", copy.status == 200 &&
                                                         copy.body == read_bytes(dir / "web_input.norm.wav"));
    const Reply plain2 = http(port, "GET", "/api/wav/web_input.json");
    check_yes("the ordinary WAV export byte for byte as before the copy",
              plain1.status == 200 && plain2.status == 200 && plain1.body == plain2.body && !plain1.body.empty());
    const Reply zip = http(port, "GET", "/api/zip/recording/web");
    check_yes("the recording's Zip holds the copy", zip.status == 200 &&
                                                       zip.body.find("web_input.norm.wav") != std::string::npos);

    handle("files", R"({"type":"files","action":"normalize","sidecar":"busy_input.json","norm_request":3})");
    bool said = false;
    for (int k = 0; k < 200 && !said; ++k) {
        std::this_thread::sleep_for(std::chrono::milliseconds(50));
        said = folder_message().rfind("Not normalized: the recording has not ended", 0) == 0;
    }
    check_text("a recording that has not ended refused", folder_message(),
               "Not normalized: the recording has not ended.");
    check_yes("  a failure on the worker identifies its click", norm_request(state_message()) == 3);
    check_yes("  no copy of it", !fs::exists(dir / "busy_input.norm.wav"));

    handle("files", R"({"type":"files","action":"delete_recording","name":""})");
    check_yes("  a deletion clears the normalization request number", norm_request(state_message()) == 0);
    handle("files", "{\"type\": \"files\", \"action\": \"delete_recording\", \"name\": \"web\"}");
    bool gone = false;
    for (int k = 0; k < 200 && !gone; ++k) {
        std::this_thread::sleep_for(std::chrono::milliseconds(50));
        gone = !left_in(dir, "web_input");
    }
    check_yes("Delete removes the copy with the recording's other files", gone);
}

int main() {
    gw_init(30);
    const uint64_t nonce = static_cast<uint64_t>(mono_seconds() * 1e6);
    const fs::path dir = fs::temp_directory_path() / ("scm-norm-wav-check-" + std::to_string(nonce));
    std::error_code ec;
    fs::create_directories(dir, ec);
    copies(dir);
    names();
    const int port = 31000 + static_cast<int>(nonce % 24000);
    char err[160] = {};
    if (!server_start("127.0.0.1", port, GATEWAY_DEFAULT_WEB, err, sizeof(err))) {
        report(false, "the server", err, "started", "1", "0");
    } else {
        gateway(dir, port);
    }
    fs::remove_all(dir, ec);
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed ? 1 : 0;
}
