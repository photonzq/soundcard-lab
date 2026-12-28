// The floor of db_levels (db_levels.h), built as the rest of the program is, so that a NaN keeps its meaning here: a
// power not above 1e-30, or NaN, which compares false, becomes 1e-30, whose 10 log10 is -300 dB exactly in each of the
// forms of db_levels_log.cpp (scripts_archive/vector_log/logbench.cpp gave the floor's inputs 0, 1e-35, 0.5e-30, NaN
// and -1 the same float as the branch the engine had). Then the logarithm.
#include "db_levels.h"

namespace {
// 1e-30 FS^2 is the power whose 10 log10 is -300 dB, the frames' floor (interfaces.md, Section 10, "Values")
const double kFloorPower = 1e-30;
}

void db_levels(const double* p, double scale, size_t n, float* out, double* q) {
    for (size_t i = 0; i < n; ++i) {
        const double x = scale * p[i];
        q[i] = x > kFloorPower ? x : kFloorPower;
    }
    db_levels_log(q, n, out);
}
