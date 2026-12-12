r"""frontend/checks/fra_live_check.py, after sweepharm_live.py: the swept harmonics compared with the stepped sine's by
their noise floor (plan, Eq. 151): where the sweep's level stands 10 dB or more above its floor, the median difference
within 6 dB; where it is within 10 dB of its floor, the reading is an upper bound, and the stepped harmonic may not
pass it by more than 3 dB (median). The floors are checked to come with every level. Each replacement must occur
exactly once. Argument: the repository root."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "frontend" / "checks" / "fra_live_check.py"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
OLD_DOC = """6. The harmonics from the synchronised sweep (Section 13.3): the impulse kept from L ln 6 ahead of the origin, the
   swept run's `fra_harmonics` (its windows, frequencies and levels over each harmonic's range, the THD against the
   harmonics), and its 2nd and 3rd harmonics against the stepped sine's at the same level, where the stepped harmonic
   stands at -50 dBc or more: the median difference within 6 dB, the room's reflections inside the sweep's window of
   92 ms being part of the one and not the other.
"""
NEW_DOC = """6. The harmonics from the synchronised sweep (Section 13.3): the impulse kept from L ln 6 ahead of the origin, the
   swept run's `fra_harmonics` (its windows, frequencies and levels over each harmonic's range with their noise
   floors, the THD against the harmonics), and its 2nd and 3rd harmonics against the stepped sine's at the same level:
   where the sweep's level stands 10 dB or more above its floor, the median difference within 6 dB (the room's
   reflections inside the sweep's window of 92 ms are part of the one and not the other); where it is within 10 dB of
   its floor, the reading is an upper bound, and the stepped harmonic may not pass it by more than 3 dB (median).
"""
OLD = s[s.index("    if stepped_res is None or len(stepped_res.get(\"rows\") or []) < 10:"):s.index("async def run(args, url):")]
NEW = '''    floors = {hk["k"]: np.array([x if finite(x) else math.nan for x in (hk.get("noise_dbc") or [])], dtype=float)
              for hk in h.get("harmonics") or []}
    check("harmonics: the noise window found (noise_from_ms finite, 1 = yes)", float(finite(h.get("noise_from_ms"))), 1.0,
          0)
    check("harmonics: levels without a noise floor (count)",
          sum(int(np.sum(np.isfinite(levels[k]) & ~np.isfinite(floors.get(k, np.full(f.size, np.nan)))))
              for k in levels), 0, 0)
    if stepped_res is None or len(stepped_res.get("rows") or []) < 10:
        print("  (no stepped result with harmonic rows to compare)")
        return
    rows = stepped_res["rows"]
    fs_ = np.array(rows[0], dtype=float)
    for k, row in ((2, 7), (3, 8)):
        if k not in levels:
            continue
        hd_step = np.array([x if finite(x) else math.nan for x in rows[row]], dtype=float)
        above, near = [], []
        print(f"  harmonic {k} (dBc): stepped, swept, the swept reading's noise floor")
        for fi, hs in zip(fs_, hd_step):
            if not math.isfinite(hs):
                continue
            j = int(np.argmin(np.abs(np.log(f / fi))))
            if not (math.isfinite(levels[k][j]) and abs(math.log(f[j] / fi)) < math.log(2) / 24):
                continue
            sw, fl = levels[k][j], floors[k][j]
            print(f"    {fi:8.1f} Hz: stepped {hs:7.2f}, swept {sw:7.2f}, floor {fl:7.2f}")
            (above if sw >= fl + 10.0 else near).append((fi, hs, sw))
        if len(above) >= 2:
            med = float(np.median([abs(b - a) for _, a, b in above]))
            check(f"harmonics: the {k}th 10 dB or more above its floor against the stepped sine's, median |difference| "
                  f"over {len(above)} frequencies (dB)", med, 0.0, 6.0)
        else:
            print(f"  (the {k}th stands 10 dB above its floor at {len(above)} frequencies: no comparison of levels)")
        if near:
            med = float(np.median([a - b for _, a, b in near]))
            check_at_most(f"harmonics: the {k}th near its floor, an upper bound: stepped minus swept, median over "
                          f"{len(near)} frequencies (dB)", med, 3.0)


'''
for a, b in ((OLD_DOC, NEW_DOC), (OLD, NEW)):
    if s.count(a) != 1:
        raise SystemExit(f"not found once: {a[:70]!r}")
    s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", p)
