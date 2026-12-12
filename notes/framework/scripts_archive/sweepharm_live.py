r"""frontend/checks/fra_live_check.py: the harmonics from the synchronised sweep (interfaces.md, Section 13.3): the
page keeps the `fra_harmonics` messages; the impulse's first frame is max(0.1 s, L ln(K + 1)) ahead of the origin for
the synchronised sweep; the swept run's `fra_harmonics` is checked (its run, K, L, the windows, the frequencies, the
levels read over each range, the THD against the harmonics, no message) and its 2nd and 3rd harmonics are compared with
the stepped sine's at the same level where the stepped harmonic stands at -50 dBc or more. Each replacement must occur
exactly once. Argument: the repository root.

    python sweepharm_live.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "frontend" / "checks" / "fra_live_check.py"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
REP = [
    ("""5. A second page subscribing to the `fra` view gets the newest result and impulse at once (Section 13: the gateway
   replays them to a new subscriber).
""",
     """5. A second page subscribing to the `fra` view gets the newest result and impulse at once (Section 13: the gateway
   replays them to a new subscriber).
6. The harmonics from the synchronised sweep (Section 13.3): the impulse kept from L ln 6 ahead of the origin, the
   swept run's `fra_harmonics` (its windows, frequencies and levels over each harmonic's range, the THD against the
   harmonics), and its 2nd and 3rd harmonics against the stepped sine's at the same level, where the stepped harmonic
   stands at -50 dBc or more: the median difference within 6 dB, the room's reflections inside the sweep's window of
   92 ms being part of the one and not the other.
"""),
    ("""        self.impulses = []  # fra_impulse messages
""",
     """        self.impulses = []  # fra_impulse messages
        self.harmonics = []  # fra_harmonics messages (Section 13.3)
"""),
    ("""                elif t == "fra_impulse":
                    self.impulses.append(m)
""",
     """                elif t == "fra_impulse":
                    self.impulses.append(m)
                elif t == "fra_harmonics":
                    self.harmonics.append(m)
"""),
    ("""                stepped = stepped_checks(res, reply, args, rate, points, low, high, noise)""",
     """                stepped = stepped_checks(res, reply, args, rate, points, low, high, noise)
                stepped_res = res"""),
    ("""            stepped = None
            if reply.get("ok"):""",
     """            stepped = None
            stepped_res = None
            if reply.get("ok"):"""),
    ("""            # Section 13: one hundred milliseconds before the reference origin are retained
            check("swept: first frame (100 ms before the origin; one frame)", first, -round(0.1 * rate), 1)""",
     """            # Section 13.3: the synchronised sweep's impulse is kept from b = max(0.1 s, L ln(K + 1)) ahead of the
            # origin, K = min(5, floor(f2/f1)) = 5 here, for its harmonics' responses
            L = round(low * sweep_s / k) / low
            check("swept: first frame, max(0.1 s, L ln 6) before the origin (one frame)", first,
                  -max(round(0.1 * rate), math.ceil(L * math.log(6) * rate)), 1)"""),
    ("""            # ---- gates: the noise before the origin, then the page's first gate round the peak ------------------""",
     """            # ---- the harmonics from the synchronised sweep (Section 13.3) ----------------------------------------
            await page.wait(lambda: any(m.get("run") == run_id for m in page.harmonics), 5, "swept: fra_harmonics")
            hm = [m for m in page.harmonics if m.get("run") == run_id]
            check("swept: fra_harmonics for the run (count)", len(hm), 1, 0)
            if hm:
                harmonics_checks(hm[-1], L, low, high, stepped_res)

            # ---- gates: the noise before the origin, then the page's first gate round the peak ------------------"""),
    ("""async def run(args, url):""",
     """def harmonics_checks(h, L, low, high, stepped_res):
    \"\"\"The swept run's fra_harmonics (interfaces.md, Section 13.3) and its 2nd and 3rd harmonics against the stepped
    sine's at the same level.\"\"\"
    print(f"  fra_harmonics: highest {h.get('highest')}, L {h.get('rate_constant_s')} s, window {h.get('window_ms')} ms, "
          f"pre {h.get('pre_ms')} ms, cut {h.get('cut')}, message {h.get('message')!r}")
    check("harmonics: K = min(5, floor(f2/f1))", h.get("highest", -1), 5, 0)
    check("harmonics: the rate constant L (s)", h.get("rate_constant_s", math.nan), L, 1e-12)
    w = 0.8 * L * math.log(1.25)
    check("harmonics: window w = 0.8 L ln(5/4) (ms)", h.get("window_ms", math.nan), 1000 * w, 1e-9)
    check("harmonics: none cut, no message (1 = yes)", float(not h.get("cut") and h.get("message") == ""), 1.0, 0)
    f = np.array(h.get("freq_hz") or [], dtype=float)
    check("harmonics: frequencies, floor(24 log2(f2/f1)) + 1", f.size, math.floor(24 * math.log2(high / low)) + 1, 0)
    thd = np.array([v if finite(v) else math.nan for v in h.get("thd_dbc") or []], dtype=float)
    levels = {}
    for hk in h.get("harmonics") or []:
        k = hk["k"]
        v = np.array([x if finite(x) else math.nan for x in hk["dbc"]], dtype=float)
        levels[k] = v
        inside = (f >= hk["low_hz"] * (1 - 1e-12)) & (f <= hk["high_hz"] * (1 + 1e-12))
        check(f"harmonics: the {k}th read at every frequency of its range, {hk['low_hz']:.0f} to {hk['high_hz']:.0f} Hz "
              "(count not read)", int(np.sum(inside & ~np.isfinite(v))), 0, 0)
        check(f"harmonics: the {k}th read nowhere outside it (count)", int(np.sum(~inside & np.isfinite(v))), 0, 0)
    if levels and thd.size == f.size:
        stack = np.vstack([levels[k] for k in sorted(levels)])
        power = np.nansum(10 ** (stack / 10), axis=0)
        some = np.any(np.isfinite(stack), axis=0)
        check("harmonics: THD against the root sum of squares of the harmonics read (largest difference, dB)",
              float(np.nanmax(np.abs(thd[some] - 10 * np.log10(power[some])))) if some.any() else math.inf, 0.0, 1e-6)
    if stepped_res is None or len(stepped_res.get("rows") or []) < 10:
        print("  (no stepped result with harmonic rows to compare)")
        return
    rows = stepped_res["rows"]
    fs_ = np.array(rows[0], dtype=float)
    for k, row in ((2, 7), (3, 8)):
        if k not in levels:
            continue
        hd_step = np.array([x if finite(x) else math.nan for x in rows[row]], dtype=float)
        pairs = []
        for fi, hs in zip(fs_, hd_step):
            if not math.isfinite(hs) or hs < -50.0:
                continue
            j = int(np.argmin(np.abs(np.log(f / fi))))
            if math.isfinite(levels[k][j]) and abs(math.log(f[j] / fi)) < math.log(2) / 24:
                pairs.append((fi, hs, levels[k][j]))
        print(f"  harmonic {k}, stepped against swept (dBc), where the stepped stands at -50 dBc or more:")
        for fi, a, b in pairs:
            print(f"    {fi:8.1f} Hz: stepped {a:7.2f}, swept {b:7.2f}, difference {b - a:+6.2f}")
        if len(pairs) >= 2:
            med = float(np.median([abs(b - a) for _, a, b in pairs]))
            check(f"harmonics: the {k}th against the stepped sine's, median |difference| over {len(pairs)} frequencies "
                  "(dB)", med, 0.0, 6.0)
        else:
            print(f"  (fewer than two frequencies where the stepped {k}th harmonic stands at -50 dBc or more: "
                  "no comparison)")


async def run(args, url):"""),
]
for a, b in REP:
    if s.count(a) != 1:
        raise SystemExit(f"not found once: {a[:70]!r}")
    s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", p)
