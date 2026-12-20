// The room parameters of Section 47 as the program computes them (room_acoustics) on the STI cross-check's echo
// response r5 (framework_plan.md, Section 106.11): each octave's C50, C80, D50 and Ts, to set beside room_cut_effect.py's
// emulation with the cut at the start and with zeros before it. Built on the Linux test computer from a copy of the
// tree as gateway/checks/room_cut_check.cpp, so that the checks' glob links it to gateway_lib; not kept in the
// repository. Usage: room_cut_check <path of r5.f32>
#include <cstdio>
#include <vector>

#include "room_acoustics.h"

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    std::FILE* f = std::fopen(argv[1], "rb");
    if (f == nullptr) return 1;
    std::vector<float> x;
    float buf[4096];
    size_t got;
    while ((got = std::fread(buf, sizeof(float), 4096, f)) > 0) x.insert(x.end(), buf, buf + got);
    std::fclose(f);
    FraImpulse imp = {};
    imp.run = 1;
    imp.sample_rate = 48000;
    imp.excitation = 6;  // an external trigger: no sweep's tail cuts the record
    imp.samples = x;
    imp.first_frame = 0;
    imp.end_frame = static_cast<int64_t>(x.size());
    imp.peak_frame = -1;  // found by the search
    const RoomResult r = room_acoustics(imp);
    std::printf("%-10s %7s %7s %6s %6s\n", "band", "C50 dB", "C80 dB", "D50", "Ts ms");
    for (const RoomBand& b : r.bands)
        std::printf("%-10s %7.2f %7.2f %6.3f %6.1f  %s\n", b.label.c_str(), b.c50_db, b.c80_db, b.d50, b.ts_ms,
                    b.note.c_str());
    return r.ok ? 0 : 1;
}
