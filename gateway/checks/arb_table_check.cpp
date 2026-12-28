// Unit checks for short arbitrary waveforms (arb_table.h, arb_table.cpp, and generator.cpp's table command):
// WAV/RF64 decoding (PCM 8/16/24/32, IEEE float 32/64, WAVE_FORMAT_EXTENSIBLE, stereo channels and mono mix),
// CSV/text parsing (1-column, inline, 2-column monotonic, comments/headers), recording sidecar decoding,
// Kaiser-sinc resampling (upsampling and anti-aliased downsampling), rate-mismatch modes (resample, native, refuse),
// peak normalisation, presets, and code 40 command building for SRK_TABLE.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>

#include "arb_table.h"
#include "gen_commands.h"
#include "generator.h"
#include "record_files.h"

namespace {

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

void push16(std::vector<uint8_t>* b, uint16_t v) {
    b->push_back(static_cast<uint8_t>(v & 0xFF));
    b->push_back(static_cast<uint8_t>((v >> 8) & 0xFF));
}
void push32(std::vector<uint8_t>* b, uint32_t v) {
    for (int i = 0; i < 4; ++i) b->push_back(static_cast<uint8_t>((v >> (8 * i)) & 0xFF));
}
void push64(std::vector<uint8_t>* b, uint64_t v) {
    for (int i = 0; i < 8; ++i) b->push_back(static_cast<uint8_t>((v >> (8 * i)) & 0xFF));
}
void push4(std::vector<uint8_t>* b, const char s[4]) { b->insert(b->end(), s, s + 4); }

std::vector<uint8_t> make_wav(uint16_t format_tag, uint16_t channels, uint32_t rate, uint16_t bits,
                              const std::vector<uint8_t>& pcm, bool rf64 = false, bool extensible = false) {
    std::vector<uint8_t> out;
    const uint16_t ba = static_cast<uint16_t>(channels * (bits / 8));
    const uint32_t fmt_size = extensible ? 40u : 16u;
    push4(&out, rf64 ? "RF64" : "RIFF");
    push32(&out, rf64 ? 0xFFFFFFFFu : 0u);  // patched below
    push4(&out, "WAVE");
    if (rf64) {
        push4(&out, "ds64");
        push32(&out, 28);
        push64(&out, 0);  // riffSize
        push64(&out, static_cast<uint64_t>(pcm.size()));
        push64(&out, 0);  // sampleCount
        push32(&out, 0);  // tableLength
    }
    push4(&out, "fmt ");
    push32(&out, fmt_size);
    push16(&out, extensible ? 0xFFFEu : format_tag);
    push16(&out, channels);
    push32(&out, rate);
    push32(&out, rate * ba);
    push16(&out, ba);
    push16(&out, bits);
    if (extensible) {
        push16(&out, 22);
        push16(&out, bits);
        push32(&out, 0);
        push16(&out, format_tag);
        static const uint8_t kGuidTail[14] = {0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x80,
                                              0x00, 0x00, 0xAA, 0x00, 0x38, 0x9B, 0x71};
        out.insert(out.end(), kGuidTail, kGuidTail + 14);
    }
    push4(&out, "data");
    push32(&out, rf64 ? 0xFFFFFFFFu : static_cast<uint32_t>(pcm.size()));
    out.insert(out.end(), pcm.begin(), pcm.end());
    if (pcm.size() & 1u) out.push_back(0);
    if (!rf64) {
        const uint32_t sz = static_cast<uint32_t>(out.size() - 8);
        out[4] = static_cast<uint8_t>(sz & 0xFF);
        out[5] = static_cast<uint8_t>((sz >> 8) & 0xFF);
        out[6] = static_cast<uint8_t>((sz >> 16) & 0xFF);
        out[7] = static_cast<uint8_t>((sz >> 24) & 0xFF);
    }
    return out;
}

void check_wav_formats() {
    std::printf("WAV and RF64 decoding\n");
    ArbDecoded dec;
    // PCM16 stereo: ch0 = {0.5, -0.5, 0.25, -0.25}, ch1 = {-0.25, 0.25, -0.5, 0.5}
    {
        const int16_t s[8] = {16384, -8192, -16384, 8192, 8192, -16384, -8192, 16384};
        std::vector<uint8_t> pcm(sizeof(s));
        std::memcpy(pcm.data(), s, sizeof(s));
        const auto wav = make_wav(1, 2, 44100, 16, pcm);
        check("PCM16 ch0 decode (1 = ok)", arb_decode_wav(wav.data(), wav.size(), 0, &dec), 1, 0);
        check("PCM16 ch0 rate", dec.sample_rate, 44100, 0);
        check("PCM16 ch0 channels", dec.channels, 2, 0);
        check("PCM16 ch0 sample 0", dec.samples[0], 0.5, 1e-6);
        check("PCM16 ch0 sample 1", dec.samples[1], -0.5, 1e-6);
        check("PCM16 ch1 decode (1 = ok)", arb_decode_wav(wav.data(), wav.size(), 1, &dec), 1, 0);
        check("PCM16 ch1 sample 0", dec.samples[0], -0.25, 1e-6);
        check("PCM16 mono mix decode (1 = ok)", arb_decode_wav(wav.data(), wav.size(), -1, &dec), 1, 0);
        check("PCM16 mono mix sample 0 (0.5 and -0.25 -> 0.125)", dec.samples[0], 0.125, 1e-6);
        check("PCM16 ch2 out of range refused (0 = fail)", arb_decode_wav(wav.data(), wav.size(), 2, &dec), 0, 0);
    }
    // PCM8 unsigned
    {
        std::vector<uint8_t> pcm = {128, 192, 64, 128};
        const auto wav = make_wav(1, 1, 48000, 8, pcm);
        check("PCM8 decode (1 = ok)", arb_decode_wav(wav.data(), wav.size(), 0, &dec), 1, 0);
        check("PCM8 sample 1 (+0.5)", dec.samples[1], 0.5, 1e-6);
        check("PCM8 sample 2 (-0.5)", dec.samples[2], -0.5, 1e-6);
    }
    // PCM24 signed
    {
        std::vector<uint8_t> pcm;
        auto push24 = [&](int32_t v) {
            pcm.push_back(static_cast<uint8_t>(v & 0xFF));
            pcm.push_back(static_cast<uint8_t>((v >> 8) & 0xFF));
            pcm.push_back(static_cast<uint8_t>((v >> 16) & 0xFF));
        };
        push24(4194304);   // +0.5
        push24(-4194304);  // -0.5
        const auto wav = make_wav(1, 1, 48000, 24, pcm, false, true);  // extensible PCM24
        check("PCM24 extensible decode (1 = ok)", arb_decode_wav(wav.data(), wav.size(), 0, &dec), 1, 0);
        check("PCM24 sample 0 (+0.5)", dec.samples[0], 0.5, 1e-7);
        check("PCM24 sample 1 (-0.5)", dec.samples[1], -0.5, 1e-7);
    }
    // Float32 RF64
    {
        const float f[4] = {0.1f, -0.2f, 0.3f, -0.4f};
        std::vector<uint8_t> pcm(sizeof(f));
        std::memcpy(pcm.data(), f, sizeof(f));
        const auto wav = make_wav(3, 1, 96000, 32, pcm, true, false);
        check("RF64 float32 decode (1 = ok)", arb_decode_wav(wav.data(), wav.size(), 0, &dec), 1, 0);
        check("RF64 float32 rate", dec.sample_rate, 96000, 0);
        check("RF64 float32 sample 2", dec.samples[2], 0.3, 1e-6);
    }
    // Float64
    {
        const double d[3] = {0.25, -0.75, 0.5};
        std::vector<uint8_t> pcm(sizeof(d));
        std::memcpy(pcm.data(), d, sizeof(d));
        const auto wav = make_wav(3, 1, 48000, 64, pcm);
        check("WAV float64 decode (1 = ok)", arb_decode_wav(wav.data(), wav.size(), 0, &dec), 1, 0);
        check("WAV float64 sample 1", dec.samples[1], -0.75, 1e-6);
    }
    // Bad header refused
    {
        const uint8_t junk[16] = {'N', 'O', 'P', 'E'};
        check("non-WAV refused (0 = fail)", arb_decode_wav(junk, sizeof(junk), 0, &dec), 0, 0);
    }
}

void check_csv_and_recording() {
    std::printf("CSV/text and recording decoding\n");
    ArbDecoded dec;
    // Inline comma/space separated
    check("CSV inline decode (1 = ok)", arb_decode_csv("0, 0.5, 1.0, 0.5, 0, -0.5", &dec), 1, 0);
    check("CSV inline count", static_cast<double>(dec.samples.size()), 6, 0);
    check("CSV inline sample 2", dec.samples[2], 1.0, 1e-6);

    // 2-column monotonic time,value with comments and header
    const std::string csv2 =
        "# exported trace\n"
        "time_s,amplitude\n"
        "0.000, 0.1\n"
        "0.001, -0.2\n"
        "0.002, 0.4\n"
        "0.003, -0.8\n";
    check("CSV 2-column decode (1 = ok)", arb_decode_csv(csv2, &dec), 1, 0);
    check("CSV 2-column count", static_cast<double>(dec.samples.size()), 4, 0);
    check("CSV 2-column takes value column", dec.samples[3], -0.8, 1e-6);

    // Non-finite rejected
    check("CSV NaN refused (0 = fail)", arb_decode_csv("0.1\nNaN\n0.2\n", &dec), 0, 0);
    check("CSV single value refused (0 = fail)", arb_decode_csv("0.5\n", &dec), 0, 0);

    // Recording sidecar + .f32 in temp dir
    namespace fs = std::filesystem;
    const fs::path tmp = fs::temp_directory_path() / "scm_arb_table_check_rec";
    std::error_code ec;
    fs::create_directories(tmp, ec);
    const fs::path f32 = tmp / "test_in.f32";
    const fs::path meta = tmp / "test_in.json";
    {
        std::ofstream os(f32, std::ios::binary);
        const float frames[6] = {0.2f, -0.4f, 0.6f, -0.8f, 0.1f, 0.3f};  // 3 stereo frames
        os.write(reinterpret_cast<const char*>(frames), sizeof(frames));
    }
    {
        std::ofstream os(meta);
        os << "{\"rate\": 48000, \"channels\": 2, \"files\": {\"samples\": \"test_in.f32\"}}";
    }
    check("recording ch1 decode (1 = ok)", arb_decode_recording(fs_text(meta), 1, &dec), 1, 0);
    check("recording rate", dec.sample_rate, 48000, 0);
    check("recording ch1 sample 1", dec.samples[1], -0.8, 1e-6);
    check("recording mix decode (1 = ok)", arb_decode_recording(fs_text(meta), -1, &dec), 1, 0);
    check("recording mix sample 2 ((0.1+0.3)/2 = 0.2)", dec.samples[2], 0.2, 1e-6);
    fs::remove_all(tmp, ec);
}

void check_resampling_and_prepare() {
    std::printf("Resampling, rate modes, normalisation and presets\n");
    // Upsample 1 kHz sine from 44.1 kHz to 48 kHz and verify accuracy in the interior
    const double fs_in = 44100.0, fs_out = 48000.0, f0 = 1000.0;
    const size_t N = 2205;  // 50 ms
    std::vector<float> in(N);
    for (size_t i = 0; i < N; ++i) in[i] = static_cast<float>(std::sin(2.0 * kPi * f0 * i / fs_in));
    std::vector<float> out;
    std::string err;
    check("resample 44.1->48 kHz (1 = ok)", arb_resample(in, fs_in, fs_out, kMaxArbTable, &out, &err), 1, 0);
    check("resample output length", static_cast<double>(out.size()), 2400, 1);
    double max_err = 0.0;
    for (size_t i = 100; i + 100 < out.size(); ++i) {
        const double ref = std::sin(2.0 * kPi * f0 * i / fs_out);
        const double e = std::fabs(out[i] - ref);
        if (e > max_err) max_err = e;
    }
    check("resample 1 kHz sine interior error (< 1e-4)", max_err, 0.0, 1e-4);

    // Downsample 96 kHz -> 48 kHz: a 35 kHz tone (above new Nyquist 24 kHz) must be strongly attenuated
    const size_t N96 = 4800;
    std::vector<float> hi(N96);
    for (size_t i = 0; i < N96; ++i) hi[i] = static_cast<float>(std::sin(2.0 * kPi * 35000.0 * i / 96000.0));
    check("downsample 96->48 kHz (1 = ok)", arb_resample(hi, 96000.0, 48000.0, kMaxArbTable, &out, &err), 1, 0);
    double hi_peak = 0.0;
    for (size_t i = 200; i + 200 < out.size(); ++i) hi_peak = std::max(hi_peak, std::fabs(static_cast<double>(out[i])));
    check("downsample 35 kHz alias rejection (< 1e-4, > 80 dB)", hi_peak, 0.0, 1e-4);

    // Rate-mismatch modes via arb_prepare
    ArbDecoded dec;
    dec.samples = in;
    dec.sample_rate = fs_in;
    for (float& v : dec.samples) v *= 0.25f;  // raw peak 0.25
    ArbPrepared prep;
    check("prepare refuse mode rejects mismatch (0 = fail)",
          arb_prepare(dec, fs_out, ARB_RATE_REFUSE, true, kMaxArbTable, &prep), 0, 0);
    check("prepare native mode keeps length (1 = ok)",
          arb_prepare(dec, fs_out, ARB_RATE_NATIVE, false, kMaxArbTable, &prep), 1, 0);
    check("prepare native length unchanged", static_cast<double>(prep.samples.size()), static_cast<double>(N), 0);
    check("prepare native unnormalised peak", prep.peak, 0.25, 1e-3);
    check("prepare native resampled flag is false", prep.resampled ? 1.0 : 0.0, 0.0, 0);
    check("prepare resample+normalise (1 = ok)",
          arb_prepare(dec, fs_out, ARB_RATE_RESAMPLE, true, kMaxArbTable, &prep), 1, 0);
    check("prepare normalised peak is 1.0", prep.peak, 1.0, 1e-6);
    check("prepare raw_peak preserved (~0.25)", prep.raw_peak, 0.25, 0.005);
    check("prepare resampled flag is true", prep.resampled ? 1.0 : 0.0, 1.0, 0);

    // Presets
    const char* presets[] = {"half_sine", "harm13", "sinc", "damped_sine", "chirp_burst", "dim30", "dim100"};
    for (const char* p : presets) {
        ArbDecoded pd;
        check(std::string("preset ") + p + " (1 = ok)", arb_preset(p, &pd) && pd.samples.size() >= 64, 1, 0);
    }
    {
        auto bin_amp = [](const std::vector<float>& s, int bin) {
            double c = 0.0, sn = 0.0;
            for (size_t i = 0; i < s.size(); ++i) {
                const double a = 2.0 * kPi * bin * i / s.size();
                c += s[i] * std::cos(a);
                sn += s[i] * std::sin(a);
            }
            return 2.0 * std::hypot(c, sn) / static_cast<double>(s.size());
        };
        // Rate-less fallback (fs = 0): 2560-sample 150 Hz cycle table.
        ArbDecoded d30_0, d100_0;
        check("dim30 fallback length 2560", arb_preset("dim30", &d30_0) ? static_cast<double>(d30_0.samples.size()) : 0.0, 2560, 0);
        check("dim30 fallback sample_rate 0", d30_0.sample_rate, 0.0, 0);
        check("dim100 fallback length 2560", arb_preset("dim100", &d100_0) ? static_cast<double>(d100_0.samples.size()) : 0.0, 2560, 0);
        // Native-rate tables at 96 kHz (640 samples) and 192 kHz (1280 samples).
        ArbDecoded d30_96, d100_192;
        check("dim30 at 96 kHz length 640", arb_preset("dim30", &d30_96, 96000.0) ? static_cast<double>(d30_96.samples.size()) : 0.0, 640, 0);
        check("dim30 at 96 kHz sample_rate", d30_96.sample_rate, 96000.0, 0);
        check("dim100 at 192 kHz length 1280", arb_preset("dim100", &d100_192, 192000.0) ? static_cast<double>(d100_192.samples.size()) : 0.0, 1280, 0);
        check("dim100 at 192 kHz sample_rate", d100_192.sample_rate, 192000.0, 0);
        // Verify bin 21 (3.15 kHz), bin 100 (15 kHz), and bin 189 (9 * 3.15 = 28.35 kHz) 30 kHz vs 100 kHz roll-off.
        // The table is scaled to a peak of 1 (arb_preset), so each amplitude is checked relative to the 15 kHz sine's,
        // which the preset makes a quarter of the square wave's amplitude before scaling: the reference is the
        // unscaled amplitude divided by 0.25.
        const double r30_1 = 3150.0 / 30000.0, r30_9 = 28350.0 / 30000.0;
        const double r100_9 = 28350.0 / 100000.0;
        const double s30 = bin_amp(d30_96.samples, 100), s100 = bin_amp(d100_192.samples, 100);
        check("dim30 bin 21 / bin 100 amplitude (4/pi / sqrt(1 + (3.15/30)^2) / 0.25)",
              bin_amp(d30_96.samples, 21) / s30, (4.0 / kPi) / std::sqrt(1.0 + r30_1 * r30_1) / 0.25, 1e-4);
        check("dim30 bin 189 / bin 100 (28.35 kHz, 30 kHz pole)", bin_amp(d30_96.samples, 189) / s30,
              (4.0 / (kPi * 9.0)) / std::sqrt(1.0 + r30_9 * r30_9) / 0.25, 1e-4);
        check("dim100 bin 189 / bin 100 (28.35 kHz, 100 kHz pole)", bin_amp(d100_192.samples, 189) / s100,
              (4.0 / (kPi * 9.0)) / std::sqrt(1.0 + r100_9 * r100_9) / 0.25, 1e-4);
        // the peak of 1 itself, exact: the largest sample is x / x = 1 before the float conversion, which keeps it
        auto peak_of = [](const std::vector<float>& s) {
            double p = 0.0;
            for (const float v : s) p = std::max(p, std::fabs(static_cast<double>(v)));
            return p;
        };
        check("dim30 at 96 kHz peak 1", peak_of(d30_96.samples), 1.0, 0);
        check("dim100 at 192 kHz peak 1", peak_of(d100_192.samples), 1.0, 0);
        check("dim30 fallback peak 1", peak_of(d30_0.samples), 1.0, 0);
        check("dim100 fallback peak 1", peak_of(d100_0.samples), 1.0, 0);
    }

    // The J-test (Dunn and Dennis 1994, AES preprint 3868, Section 2.6, printed page 4; plan Section 48.3): 192 samples
    // at the output's rate, C00000 C00000 400000 400000 (x 24) then BFFFFF BFFFFF 3FFFFF 3FFFFF (x 24) in 24-bit words.
    std::printf("The J-test presets\n");
    for (const int bits : {24, 16}) {
        const std::string name = bits == 24 ? "jtest24" : "jtest16";
        ArbDecoded jt;
        const bool ok = arb_preset(name, &jt, 44100.0);
        check(name + ": 192 samples at the output's rate (1 = yes)",
              ok && jt.samples.size() == 192 && jt.sample_rate == 44100.0 ? 1 : 0, 1, 0);
        if (!ok || jt.samples.size() != 192) continue;
        const double full = std::ldexp(1.0, bits - 1), half = std::ldexp(1.0, bits - 2);
        const double word[2][4] = {{-half, -half, half, half}, {-half - 1, -half - 1, half - 1, half - 1}};
        double worst = 0.0;
        for (size_t n = 0; n < 192; ++n)
            worst = std::max(worst, std::fabs(static_cast<double>(jt.samples[n]) * full - word[n / 96][n % 4]));
        check(name + ": every sample is Dunn's word exactly (largest difference, LSB)", worst, 0.0, 0.0);
        // the spectrum of one period: line k is at k fs / 192, its amplitude 2|X_k|/N (a sine's peak, full scale 1)
        const auto line = [&](int k) {
            double c = 0.0, sn = 0.0;
            for (size_t n = 0; n < 192; ++n) {
                c += jt.samples[n] * std::cos(2.0 * kPi * k * n / 192.0);
                sn -= jt.samples[n] * std::sin(2.0 * kPi * k * n / 192.0);
            }
            return 2.0 * std::hypot(c, sn) / 192.0;
        };
        check(name + ": the fs/4 line (k = 48), dBFS as a sine's peak", 20.0 * std::log10(line(48)), -3.0103, 1e-4);
        // the LSB square wave's odd harmonics: 4a / (P sin(pi k / P)) with a = 1/2 LSB, P = 192
        const double a = 0.5 / full;
        for (const int k : {1, 33, 63}) {
            const double want = 20.0 * std::log10(4.0 * a / (192.0 * std::sin(kPi * k / 192.0)));
            check(name + ": the LSB square wave's harmonic k = " + std::to_string(k) + " (dBFS)",
                  20.0 * std::log10(line(k)), want, 0.01);
        }
        double even = 0.0;
        for (int k = 2; k < 96; k += 2)
            if (k != 48) even = std::max(even, line(k));
        check(name + ": no even line besides fs/4 (largest, relative to full scale)", even, 0.0, 1e-12);
        double mean = 0.0;
        for (float v : jt.samples) mean += v;
        check(name + ": its mean is -1/2 LSB (LSB)", mean / 192.0 * full, -0.5, 1e-9);
        ArbPrepared jp;
        check(name + ": prepared without normalisation, unchanged (1 = yes)",
              arb_prepare(jt, 44100.0, ARB_RATE_NATIVE, false, kMaxArbTable, &jp) && jp.samples == jt.samples ? 1 : 0,
              1, 0);
    }

    // gen_source_command for kind = "table"
    GenSource gs = {};
    gs.kind = "table";
    gs.sub = 0;
    gs.freq = 440.0;
    gs.level_db = -6.0;
    gs.phase_deg = 90.0;
    gs.ramp_ms = 5.0;
    gs.channels = 3;
    gs.table_load_id = 42;
    const GenCommandArgs cmd = gen_source_command(gs);
    check("gen_source_command table code", static_cast<double>(cmd.iargs[0]), static_cast<double>(SRK_TABLE), 0);
    check("gen_source_command table mask", static_cast<double>(cmd.iargs[1]), 3, 0);
    check("gen_source_command table load_id", static_cast<double>(cmd.iargs[2]), 42, 0);
    check("gen_source_command table freq", cmd.args[0], 440.0, 0);
    check("gen_source_command table phase_rad (pi/2)", cmd.args[7], 0.5 * kPi, 1e-12);
}

}  // namespace

// An RF64 file whose ds64 chunk gives a data size of 2^64 - 8 (framework_plan.md, Section 147.5, fix C): the walk over
// its chunks added that size to its position, wrapped below the file's length, and came back to the data chunk for
// ever; it now compares the size with the bytes left, ends, and refuses the file (no fmt chunk).
void check_rf64_walk() {
    std::printf("an RF64 file whose data size wraps the walk over its chunks\n");
    std::vector<uint8_t> b;
    push4(&b, "RF64");
    push32(&b, 0xFFFFFFFFu);
    push4(&b, "WAVE");
    push4(&b, "ds64");
    push32(&b, 28);
    push64(&b, 0);                       // the RIFF size
    push64(&b, 0xFFFFFFFFFFFFFFF8ull);  // the data size
    push64(&b, 0);                       // the sample count
    push32(&b, 0);                       // the table's length
    push4(&b, "data");
    push32(&b, 0xFFFFFFFFu);
    push64(&b, 0);
    ArbDecoded out;
    const bool ok = arb_decode_wav(b.data(), b.size(), -1, &out);
    check("the walk ends and the file is refused (1 = yes)", ok ? 0 : 1, 1, 0);
}

// A table file read only as far as the decoder needs it (framework_plan.md, Section 147.5, fix D): a WAV whose data
// holds one frame more than a table takes is refused unread, with the decoder's own reason; a WAV with a large chunk
// after its data is read only up to its data's end, and decodes as before; a text file is read whole.
void check_table_file_extent() {
    std::printf("a table file read only as far as its data\n");
    const std::filesystem::path dir = std::filesystem::temp_directory_path() / "scm_arb_table_extent_check";
    std::error_code ec;
    std::filesystem::remove_all(dir, ec);
    std::filesystem::create_directories(dir, ec);
    auto write = [](const std::filesystem::path& p, const std::vector<uint8_t>& b) {
        std::ofstream os(p, std::ios::binary);
        os.write(reinterpret_cast<const char*>(b.data()), static_cast<std::streamsize>(b.size()));
    };
    const std::string base = fs_text(dir);
    {  // 8-bit mono, 4194305 frames: one more than a table takes
        std::vector<uint8_t> wav = make_wav(1, 1, 48000, 8, std::vector<uint8_t>(4194305, 128));
        write(dir / "long.wav", wav);
        std::string bytes, err;
        const bool ok = arb_read_table_file(base + "/long.wav", &bytes, &err);
        check("a WAV of 4194305 frames refused (1 = yes)", ok ? 0 : 1, 1, 0);
        check("  unread (bytes held)", static_cast<double>(bytes.size()), 0, 0);
        check("  with the decoder's reason (1 = yes)", err.rfind("WAV is too long for short arb", 0) == 0 ? 1 : 0, 1, 0);
    }
    {  // a short WAV with a chunk of 1 MiB after its data
        std::vector<uint8_t> pcm;
        for (int i = 0; i < 100; ++i) {
            push16(&pcm, static_cast<uint16_t>(static_cast<int16_t>(1000 * (i % 7))));
        }
        std::vector<uint8_t> wav = make_wav(1, 1, 48000, 16, pcm);
        const size_t data_end = wav.size();
        push4(&wav, "junk");
        push32(&wav, 1u << 20);
        wav.resize(wav.size() + (1u << 20), 0);
        write(dir / "tail.wav", wav);
        std::string bytes, err;
        const bool ok = arb_read_table_file(base + "/tail.wav", &bytes, &err);
        check("a WAV with a chunk after its data read (1 = yes)", ok ? 1 : 0, 1, 0);
        check("  up to its data's end only (bytes)", static_cast<double>(bytes.size()), static_cast<double>(data_end), 0);
        ArbDecoded out;
        check("  and decoded (samples)",
              arb_decode_wav(reinterpret_cast<const uint8_t*>(bytes.data()), bytes.size(), 0, &out)
                  ? static_cast<double>(out.samples.size())
                  : -1.0,
              100, 0);
    }
    {  // a text table, read whole
        const std::string text = "0.1\n0.2\n0.3\n";
        write(dir / "t.csv", std::vector<uint8_t>(text.begin(), text.end()));
        std::string bytes, err;
        const bool ok = arb_read_table_file(base + "/t.csv", &bytes, &err);
        check("a text table read whole (bytes)", ok ? static_cast<double>(bytes.size()) : -1.0,
              static_cast<double>(text.size()), 0);
    }
    std::filesystem::remove_all(dir, ec);
}

// A table resampled to more than 2^26 samples (framework_plan.md, Section 147.7): 4194304 samples stated at 47 Hz
// would resample at 48 kHz to 4.28e9 samples, 17 GB; they are refused before anything is allocated, while the same
// samples played at their own rate keep the 32-bit limit.
void check_resampled_limit() {
    std::printf("a table resampled to more than 2^26 samples\n");
    ArbDecoded dec;
    dec.sample_rate = 47.0;
    dec.samples.assign(4194304, 0.25f);
    ArbPrepared prep;
    const bool ok = arb_prepare(dec, 48000.0, ARB_RATE_RESAMPLE, false, kMaxArbTable, &prep);
    check("4194304 samples at 47 Hz resampled to 48 kHz: refused (1 = yes)", ok ? 0 : 1, 1, 0);
    check("  with the resampler's reason (1 = yes)", prep.error.rfind("resampled waveform is too long", 0) == 0 ? 1 : 0,
          1, 0);
    check("  nothing kept (samples)", static_cast<double>(prep.samples.size()), 0, 0);
    const bool native = arb_prepare(dec, 48000.0, ARB_RATE_NATIVE, false, kMaxArbTable, &prep);
    check("  the same samples played at their own rate: taken (1 = yes)", native ? 1 : 0, 1, 0);
}

int main() {
    std::printf("checks of arbitrary waveform tables\n");
    check_wav_formats();
    check_csv_and_recording();
    check_resampling_and_prepare();
    check_rf64_walk();
    check_table_file_extent();
    check_resampled_limit();
    std::printf("%d checks, %d failed\n", g_checks, g_failures);
    std::printf("%s\n", g_failures ? "SOME CHECKS FAILED" : "all checks passed");
    return g_failures ? 1 : 0;
}
