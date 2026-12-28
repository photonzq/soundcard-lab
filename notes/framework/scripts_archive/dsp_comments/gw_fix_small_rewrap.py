"""Rewraps two comment lines of the small fixes that ran past 120 columns."""
import sys
from pathlib import Path
root = Path(sys.argv[1])


def edit(rel, reps):
    p = root / rel
    t = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in t
    t = t.replace("\r\n", "\n")
    for a, b in reps:
        assert t.count(a) == 1, (rel, a[:70])
        t = t.replace(a, b)
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(rel, "edited")


edit("gateway/src/ts_params.h", [(
"""// 2.83 V rms, the drive voltage of the second sensitivity figure: LIMP manual v1.9.8, Table 5.1, p. 32, which gives
// L_p(2.83 V / 1 m) = L_p(1 W / 1 m) + 20 log(2.83 / sqrt(R_E)). (2.83 V is the voltage that puts 1 W into 8 ohm, rounded:
// sqrt(8) = 2.828.)""",
"""// 2.83 V rms, the drive voltage of the second sensitivity figure: LIMP manual v1.9.8, Table 5.1, p. 32, which gives
// L_p(2.83 V / 1 m) = L_p(1 W / 1 m) + 20 log(2.83 / sqrt(R_E)). (2.83 V is the voltage that puts 1 W into 8 ohm,
// rounded: sqrt(8) = 2.828.)"""),
])
edit("gateway/src/fra_calc.cpp", [(
"""    // The sizes: fmt 18 bytes (2 + 2 + 4 + 4 + 2 + 2, then the 2-byte cbSize), dwAvgBytesPerSec = 4 * rate and
    // wBlockAlign = 4 for one channel of 4-byte samples; fact 4 bytes; cue 4 + 24 = 28 bytes for one cue point. The 1991
    // specification requires the fact chunk for compressed formats; Kabal's page reads the later documents as""",
"""    // The sizes: fmt 18 bytes (2 + 2 + 4 + 4 + 2 + 2, then the 2-byte cbSize), dwAvgBytesPerSec = 4 * rate and
    // wBlockAlign = 4 for one channel of 4-byte samples; fact 4 bytes; cue 4 + 24 = 28 bytes for one cue point. The
    // 1991 specification requires the fact chunk for compressed formats; Kabal's page reads the later documents as"""),
])
