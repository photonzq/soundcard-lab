"""dsp_checks.cpp: the per-sample checks for the exact dwell law (each pixel the share of the interval's time)."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
old = s[s.index("    // Counting per sample: every interval between two samples adds one, spread along its line."):
        s.index("    persist_free(&p);\n}\n\n// ---- frequency response")]
new = '''    // Counting per sample: every interval between two samples adds one, shared among the pixels its line crosses in
    // proportion to the time it spends in each. The step's trace has 639 intervals. A flat pixel holds the time the
    // trace spends in its column, one column of 0.1 column per interval: 10 intervals. The step's own interval crosses
    // 28.8 rows (30.4 to 1.6), so each row it crosses whole holds 1/28.8 of it, rows 2 .. 29 together 28/28.8.
    pc.flags = PERSIST_ON | PERSIST_PER_SAMPLE;
    check("persistence set: infinite, per sample", persist_set(&p, &pc, 1), 1, 0);
    for (uint64_t j = 0; j < span; ++j) tr[j] = j <= 324 ? -0.9f : 0.9f;
    add(&p);
    double total = 0.0, steep = 0.0;
    for (uint32_t r = 0; r < 32; ++r)
        for (uint32_t x = 0; x < 64; ++x) {
            const double h = hits_at(&p, 0, r, x);
            total += h;
            if (x == 32 && r >= 2 && r <= 29) steep += h;
        }
    check("per sample: one per interval in all (639 intervals)", total, 639.0, 1e-9);
    check("per sample: a flat pixel holds the time of the 10 intervals in its column", hits_at(&p, 0, 30, 10), 10.0,
          1e-12);
    check("per sample: a row the step crosses whole holds 1/28.8 of its interval", hits_at(&p, 0, 15, 32), 1.0 / 28.8,
          1e-12);
    check("per sample: rows 2 .. 29 of the step's column hold 28/28.8 of it", steep, 28.0 / 28.8, 1e-12);
    // A line that leaves the levels counts only its time inside them: a step from 0 FS (row 16) to 100 FS (row -1584)
    // spends 16 of its 1600 rows, 0.01 of its time, in the picture; the 324 intervals before it lie on row 16 and the
    // 314 after it outside. In all 324.01.
    persist_clear(&p);
    for (uint64_t j = 0; j < span; ++j) tr[j] = j <= 324 ? 0.0f : 100.0f;
    add(&p);
    total = 0.0;
    for (uint32_t r = 0; r < 32; ++r)
        for (uint32_t x = 0; x < 64; ++x) total += hits_at(&p, 0, r, x);
    check("per sample: a line leaving the levels counts its time inside them (324 + 0.01)", total, 324.01, 1e-9);
'''
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")
