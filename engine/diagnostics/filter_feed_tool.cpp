// Runs the engine's packet ingest with its input filter (engine/src/input_filter.h) on packets read from files, for
// input_filter_check.py, which compares the result with SciPy.
//
//   filter_feed_tool <script.txt> <input.f32> <output.f32> <records.txt>
//
// The script's lines (the input file holds the packets' frames, interleaved 32-bit floats, in order):
//   stream <channels> <fs> <largest_write> <capacity_frames> <block_capacity>
//   apply <mask> <settle_frames> <n_sections> <n_parallel> <gaussian_sigma>   followed by n_sections lines
//         "b0 b1 b2 a1 a2"; the last n_parallel sections are summed (settle_frames 0: the engine's own)
//   taps <n> t0 ... t(n-1)  raw FIR taps that the next apply uses (its gaussian_sigma then 0; plan Section 62)
//   packet <frames> <device_position> <flags>
// The output holds every frame of the filtered ring, from index 0; the records file one line per record of the
// filtered stream: "first_index frames flags", and at the end "resyncs N", "settle_frames N" for the last apply and
// "start S settled T".
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#include "events.h"
#include "ingest.h"
#include "input_filter.h"
#include "shm_layout.h"

struct Mem {
    void* p = nullptr;
    uint64_t bytes = 0;
};

static Mem alloc_zero(uint64_t bytes) {
    Mem m;
    m.p = std::calloc(1, static_cast<size_t>(bytes));
    m.bytes = bytes;
    return m;
}

int main(int argc, char** argv) {
    if (argc != 5) {
        std::printf("usage: filter_feed_tool <script.txt> <input.f32> <output.f32> <records.txt>\n");
        return 2;
    }
    FILE* script = std::fopen(argv[1], "r");
    FILE* input = std::fopen(argv[2], "rb");
    FILE* output = std::fopen(argv[3], "wb");
    FILE* records = std::fopen(argv[4], "w");
    if (!script || !input || !output || !records) {
        std::printf("cannot open the files\n");
        return 2;
    }
    char word[32];
    uint32_t C = 0;
    double fs = 0.0;
    uint64_t K = 0, cap = 0, blocks = 0;
    if (std::fscanf(script, "%31s %u %lf %llu %llu %llu", word, &C, &fs, reinterpret_cast<unsigned long long*>(&K),
                    reinterpret_cast<unsigned long long*>(&cap), reinterpret_cast<unsigned long long*>(&blocks)) != 6 ||
        std::strcmp(word, "stream") != 0) {
        std::printf("the script must start with a stream line\n");
        return 2;
    }
    StreamLayout L = stream_layout(cap, C, blocks);
    Mem raw_mem = alloc_zero(L.total_bytes), flt_mem = alloc_zero(L.total_bytes);
    StreamViews raw, flt;
    if (!stream_init(raw_mem.p, raw_mem.bytes, 1, static_cast<uint32_t>(fs), C, cap, K, blocks, &raw) ||
        !stream_init(flt_mem.p, flt_mem.bytes, 1, static_cast<uint32_t>(fs), C, cap, K, blocks, &flt)) {
        std::printf("stream layout failed\n");
        return 2;
    }
    Ingest in;
    std::memset(static_cast<void*>(&in), 0, sizeof(in));
    if (!ingest_init(&in, &raw.ring, &raw.blocks, nullptr, FMT_F32, C, static_cast<uint32_t>(fs), K, cap - K)) {
        std::printf("ingest_init failed\n");
        return 2;
    }
    InputFilter* f = new InputFilter();
    if (!filter_init(f, &flt, C, fs, K, nullptr, 0)) {
        std::printf("filter_init failed\n");
        return 2;
    }
    in.filter = f;
    FilterConfig* cfg = new FilterConfig();
    std::vector<float> packet;
    uint64_t copied = 0, rec_copied = 0, last_settle = 0;
    uint32_t generation = 0;
    std::vector<double> raw_taps;  // the next apply's raw taps (plan Section 62)
    while (std::fscanf(script, "%31s", word) == 1) {
        if (std::strcmp(word, "taps") == 0) {
            unsigned n = 0;
            if (std::fscanf(script, "%u", &n) != 1 || n > kFilterMaxTaps) return 3;
            raw_taps.assign(n, 0.0);
            for (unsigned k = 0; k < n; ++k)
                if (std::fscanf(script, "%lf", &raw_taps[k]) != 1) return 3;
        } else if (std::strcmp(word, "apply") == 0) {
            unsigned mask = 0;
            unsigned long long settle = 0;
            unsigned n = 0, npar = 0;
            double sigma = 0.0;
            if (std::fscanf(script, "%u %llu %u %u %lf", &mask, &settle, &n, &npar, &sigma) != 5) return 3;
            std::memset(static_cast<void*>(cfg), 0, sizeof(FilterConfig));
            FilterChannelConfig chc;
            std::memset(&chc, 0, sizeof(chc));
            chc.n_sections = n;
            chc.n_parallel = npar;
            for (unsigned k = 0; k < n; ++k)
                if (std::fscanf(script, "%lf %lf %lf %lf %lf", &chc.sos[k][0], &chc.sos[k][1], &chc.sos[k][2],
                                &chc.sos[k][3], &chc.sos[k][4]) != 5)
                    return 3;
            if (sigma > 0.0) {
                chc.fir_sigma = sigma;
                chc.n_taps = filter_gaussian_taps(sigma, chc.taps);
            } else if (!raw_taps.empty()) {  // raw taps, as code 98 stages them
                chc.n_taps = static_cast<uint32_t>(raw_taps.size());
                std::memcpy(chc.taps, raw_taps.data(), sizeof(double) * raw_taps.size());
                raw_taps.clear();
            }
            double pm = 0.0;
            if (const char* why = filter_check(&chc, &pm)) {
                std::printf("refused: %s\n", why);
                return 4;
            }
            cfg->mask = mask;
            cfg->generation = ++generation;
            cfg->settle_frames = settle != 0 ? settle : filter_settle_frames(&chc);
            last_settle = cfg->settle_frames;
            for (uint32_t c = 0; c < C; ++c)
                if (mask >> c & 1u) cfg->ch[c] = chc;
            if (!filter_submit(f, cfg, 0)) {
                std::printf("the previous set was not taken\n");
                return 4;
            }
        } else if (std::strcmp(word, "packet") == 0) {
            unsigned frames = 0, flags = 0;
            unsigned long long pos = 0;
            if (std::fscanf(script, "%u %llu %u", &frames, &pos, &flags) != 3) return 3;
            packet.resize(static_cast<size_t>(frames) * C);
            if (std::fread(packet.data(), sizeof(float), packet.size(), input) != packet.size()) return 3;
            ingest_packet(&in, packet.data(), frames, pos, 0, flags);
            // copy out what the filtered ring now has
            const uint64_t wc = ring_write_count(&flt.ring);
            std::vector<float> buf(static_cast<size_t>(wc - copied) * C);
            for (uint64_t i = copied; i < wc; ++i)
                std::memcpy(&buf[static_cast<size_t>(i - copied) * C], ring_frame(&flt.ring, i), C * sizeof(float));
            std::fwrite(buf.data(), sizeof(float), buf.size(), output);
            copied = wc;
            const uint64_t rc = flt.blocks.count->load();
            for (uint64_t s = rec_copied; s < rc; ++s) {
                const BlockRecord& r = flt.blocks.recs[s & flt.blocks.mask];
                std::fprintf(records, "%llu %u %u\n", static_cast<unsigned long long>(r.first_index), r.frames, r.flags);
            }
            rec_copied = rc;
        } else {
            std::printf("unknown script word %s\n", word);
            return 3;
        }
    }
    std::fprintf(records, "resyncs %llu\n", static_cast<unsigned long long>(f->resyncs.load()));
    std::fprintf(records, "settle_frames %llu\n", static_cast<unsigned long long>(last_settle));
    const uint64_t st = f->start_index.load(), se = f->settled_index.load();
    std::fprintf(records, "start %lld settled %lld\n", st == UINT64_MAX ? -1LL : static_cast<long long>(st),
                 se == UINT64_MAX ? -1LL : static_cast<long long>(se));
    std::fclose(output);
    std::fclose(records);
    std::printf("filtered %llu frames\n", static_cast<unsigned long long>(copied));
    return 0;
}
