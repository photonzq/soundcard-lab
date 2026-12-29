"""Numbers of the periodic noise's band refusals (framework_plan.md, Section 106.9; engine/src/generator.cpp,
periodic_noise and sti_octave_of; engine/src/gen_commands.cpp, SRK_PERIODIC_NOISE; engine/diagnostics/
command_checks.cpp, check_noise_band).

Replays, in double precision as the engine computes them, the bins k_lo .. k_hi a period of N frames holds in a band
at 48 kHz (DC and the Nyquist bin left out), the octave of IEC 60268-16's seven that holds each bin (base-10 octaves,
midbands 1000 x 10^(0.3 m), edges midband x 10^(+-0.15), closed below and open above), and the outcome each case of
check_noise_band expects: refused as empty, refused as outside the seven octaves, or built. Prints each number with
its reference, error and tolerance (plain checks).

Run: python noise_band_refusal_numbers.py
"""
import math

FS = 48000.0
results = []


def check(name, value, reference, tolerance):
    error = value - reference
    ok = abs(error) <= tolerance
    results.append(ok)
    print(f"{'ok  ' if ok else 'FAIL'} {name}: {value!r} (reference {reference!r}, error {error:.3g}, "
          f"tolerance {tolerance})")


def sti_octave_of(f):
    # generator.cpp, sti_octave_of: the same expressions in the same order
    for m in range(-3, 4):
        fm = 1000.0 * math.pow(10.0, 0.3 * m)
        if fm * math.pow(10.0, -0.15) <= f < fm * math.pow(10.0, 0.15):
            return m + 3
    return -1


def band_bins(length, f_lo, f_hi):
    # generator.cpp, periodic_noise: k_lo = ceil(f_lo N / fs), k_hi = floor(f_hi N / fs), then 1 <= k <= N/2 - 1
    k_lo = math.ceil(f_lo * length / FS)
    k_hi = math.floor(f_hi * length / FS)
    k_lo = max(k_lo, 1)
    k_hi = min(k_hi, length // 2 - 1)
    return k_lo, k_hi


def outcome(sub, length, f_lo, f_hi):
    k_lo, k_hi = band_bins(length, f_lo, f_hi)
    if k_hi < k_lo:
        return "empty", k_lo, k_hi, []
    inside = [k for k in range(k_lo, k_hi + 1) if sti_octave_of(k * FS / length) >= 0] if sub == 2 else []
    if sub == 2 and not inside:
        return "outside", k_lo, k_hi, inside
    return "built", k_lo, k_hi, inside


# The seven octaves' outer edges, as sti_octave_of computes them (m = -3 lower, m = 3 upper)
low_edge = 1000.0 * math.pow(10.0, 0.3 * -3) * math.pow(10.0, -0.15)
high_edge = 1000.0 * math.pow(10.0, 0.3 * 3) * math.pow(10.0, 0.15)
print(f"outer edges: {low_edge:.6f} Hz and {high_edge:.4f} Hz")
check("lower edge of the 125 Hz octave, Hz (the text: 89.1)", round(low_edge, 1), 89.1, 0)
check("upper edge of the 8 kHz octave, kHz (the text: 11.22)", round(high_edge / 1000.0, 2), 11.22, 0)

# Bin spacings fs / N
check("bin spacing at N = 16, Hz (the text: 3 kHz)", FS / 16, 3000.0, 0)
check("bin spacing at N = 4096, Hz (the text: 11.72)", round(FS / 4096, 2), 11.72, 0)
check("bin spacing at N = 65536, Hz (the text: 0.73)", round(FS / 65536, 2), 0.73, 0)

# The cases of check_noise_band, with the outcome each expects
cases = [
    ("white noise, period 16, 100 to 1000 Hz", 0, 16, 100.0, 1000.0, "empty"),
    ("pink noise, period 4096, 0 to 10 Hz", 1, 4096, 0.0, 10.0, "empty"),
    ("speech noise, period 16, 100 to 2000 Hz", 2, 16, 100.0, 2000.0, "empty"),
    ("speech noise, period 65536, 20 to 80 Hz", 2, 65536, 20.0, 80.0, "outside"),
    ("speech noise, period 65536, 12 to 20 kHz", 2, 65536, 12000.0, 20000.0, "outside"),
    ("speech noise, period 65536, 80 to 100 Hz", 2, 65536, 80.0, 100.0, "built"),
    ("speech noise, period 65536, 20 Hz to 20 kHz", 2, 65536, 20.0, 20000.0, "built"),
]
names = ["empty", "outside", "built"]
for what, sub, length, lo, hi, want in cases:
    got, k_lo, k_hi, inside = outcome(sub, length, lo, hi)
    span = f"bins {k_lo} to {k_hi}" if k_hi >= k_lo else f"k_lo {k_lo} > k_hi {k_hi}"
    extra = f", {len(inside)} in the octaves" + (f" ({inside[0]} to {inside[-1]})" if inside else "") if sub == 2 \
        and k_hi >= k_lo else ""
    print(f"  {what}: {span}{extra} -> {got}")
    check(f"{what}: outcome (0 empty, 1 outside, 2 built)", names.index(got), names.index(want), 0)

# 80 to 100 Hz at 65 536 frames: the bins in the 125 Hz octave, 122 to 136 (the check's comment and Section 106.9)
_, _, _, inside = outcome(2, 65536, 80.0, 100.0)
check("80 to 100 Hz at N = 65536: first bin in the octaves", inside[0], 122, 0)
check("80 to 100 Hz at N = 65536: last bin in the octaves", inside[-1], 136, 0)
check("80 to 100 Hz at N = 65536: octave of bin 122 (0 = 125 Hz)", sti_octave_of(122 * FS / 65536), 0, 0)
print(f"  bin 121 at {121 * FS / 65536:.4f} Hz, bin 122 at {122 * FS / 65536:.4f} Hz, "
      f"bin 136 at {136 * FS / 65536:.4f} Hz")

# 20 to 80 Hz at N = 65536: its top bin lies below the lower edge
_, k_lo, k_hi, _ = outcome(2, 65536, 20.0, 80.0)
check("20 to 80 Hz at N = 65536: top bin's frequency below 89.1 Hz (1 = yes)", int(k_hi * FS / 65536 < low_edge), 1, 0)
# 12 to 20 kHz: its bottom bin lies at or above the upper edge
_, k_lo, k_hi, _ = outcome(2, 65536, 12000.0, 20000.0)
check("12 to 20 kHz at N = 65536: bottom bin at or above 11.22 kHz (1 = yes)", int(k_lo * FS / 65536 >= high_edge), 1,
      0)

# The reasons' lengths, within a command reply's 63 characters (gen_commands.cpp's comment: 31 and 58)
for reason, n in [("band holds no bin of the period", 31),
                  ("band holds no bin in the STI octaves, 89.1 Hz to 11.22 kHz", 58)]:
    check(f'length of "{reason}"', len(reason), n, 0)
    check(f'"{reason}" fits 63 characters (1 = yes)', int(len(reason) <= 63), 1, 0)

print(f"{len(results)} checks, {results.count(False)} failed")
