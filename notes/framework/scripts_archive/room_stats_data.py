"""The scatter and bias of room_acoustics()'s decay times and clarity over 1000 independent rooms (plan Section 47,
Tables 109 and 110, Figure 153), as printed by `room_acoustics_stats.cpp` with its defaults: generator 0 (Box-Muller on
mt19937's raw outputs, the check's own), 1000 rooms, seeds from 20000, T = 0.8 s. Imported by `fig_room_stats.py` and
`room_tolerance_numbers.py`."""

import math

T = 0.8
ROOMS = 1000
BANDS = ["broadband", "63", "125", "250", "500", "1k", "2k", "4k", "8k"]


def band_width(i: int) -> float:
    """The band's width B = f2 - f1 (Hz): 20 Hz to 20 kHz for the broadband, else the base-10 octave of Eq. (168)."""
    if i == 0:
        return 20000.0 - 20.0
    fm = 1000.0 * 10.0 ** (0.3 * (i - 5))
    return fm * (10.0 ** 0.15 - 10.0 ** -0.15)


# one room's standard deviation relative to T
SD = {
    "EDT": [0.0126, 0.2649, 0.1957, 0.1355, 0.0940, 0.0634, 0.0476, 0.0326, 0.0239],
    "T20": [0.0062, 0.1314, 0.0939, 0.0674, 0.0477, 0.0339, 0.0237, 0.0169, 0.0120],
    "T30": [0.0041, 0.0836, 0.0594, 0.0429, 0.0301, 0.0210, 0.0145, 0.0106, 0.0076],
}
# relative bias of the mean, and its standard error, of T30 over ISO 3382's range (-5 to -35 dB on the curve itself)
T30_BIAS = [0.0002, 0.0254, 0.0143, 0.0043, 0.0033, 0.0026, 0.0005, 0.0005, 0.0004]
T30_SE = [0.0001, 0.0026, 0.0019, 0.0014, 0.0010, 0.0007, 0.0005, 0.0003, 0.0002]
# the same for T30 fitted over the fixed window where the true decay is -5 to -35 dB (70 ms to 470 ms after the start)
FIXED_BIAS = [0.0002, 0.0126, 0.0066, 0.0007, 0.0011, 0.0015, 0.0001, 0.0003, 0.0003]
FIXED_SE = [0.0001, 0.0026, 0.0018, 0.0013, 0.0009, 0.0007, 0.0004, 0.0003, 0.0002]
# EDT's and T20's relative bias
EDT_BIAS = [0.0011, 0.0658, 0.0307, 0.0242, 0.0147, 0.0059, 0.0040, 0.0029, 0.0012]
T20_BIAS = [0.0002, 0.0437, 0.0245, 0.0094, 0.0071, 0.0041, 0.0009, 0.0007, 0.0004]
# the broadband's clarity: bias against the exponential's exact value and one room's standard deviation
CLARITY = {  # name: (exact, bias, sd)
    "C50 (dB)": (1.3716, 0.0139, 0.1515),
    "C80 (dB)": (4.7437, 0.0091, 0.1281),
    "D50": (0.5783, 0.0008, 0.0085),
    "Ts (ms)": (57.9059, -0.1073, 0.7306),
}


def constant(name: str) -> float:
    """k in sd / T = k / sqrt(B T) (Eq. 227), the mean over the nine bands."""
    return sum(s * math.sqrt(band_width(i) * T) for i, s in enumerate(SD[name])) / len(BANDS)


def inverse_bt_fit(bias, se) -> float:
    """c in bias = c / (B T) (Eq. 229), least squares weighted by 1 / se^2."""
    num = sum(b / (band_width(i) * T) / s ** 2 for i, (b, s) in enumerate(zip(bias, se)))
    den = sum(1.0 / (band_width(i) * T) ** 2 / s ** 2 for i, s in enumerate(se))
    return num / den
