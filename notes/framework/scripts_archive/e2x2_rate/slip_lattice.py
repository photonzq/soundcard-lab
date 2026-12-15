"""The slip test's openings of 500 s on the E2x2 at 192 kHz under Linux, read statically (framework_plan.md, Section 74):
the events of every opening, steps on different inputs merged into one event when they come within 0.1 s and their
sizes agree modulo the tone's period (so a step read as -97 frames on one input and +95 on the others, at 1 kHz and
192 kHz, is one event of 96 frames); the slips per second in spans after the streams started; the share of openings
that had slipped by 2 s and by 20 s against Section 70.4's openings of 100 s (Fisher's exact test) and the rate from 20
to 100 s against theirs (conditional binomial test); and whether the events after T_MIN seconds lie on a lattice
t0 + k T. For the lattice it scans the period T and computes the Rayleigh statistic (Eq. 263)

    R(T) = |sum_j exp(2 pi i t_j / T)| / N,

which is 1 when every time lies on one lattice and about 1/sqrt(N) for times at random; the peak's significance comes
from the same scan on uniform random times over the openings' recorded spans (Monte Carlo). The lattice is then fitted
by least squares (t0, T) with each event's nearest index k, and the events of other results files (Section 70.4's
openings of 100 s, Section 72's Windows openings, any other results file given with --other) are placed on it. The
spans run in steps of 100 s to the end of the longest recording (Section 74.7 reads openings of 1200 s with it).

    python slip_lattice.py RESULTS [--linux100 FILE ...] [--windows FILE ...] [--other FILE ...] [--tmin 10]
        [--trials 2000] [--json OUT]"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.stats import binomtest, fisher_exact

PERIODS = np.arange(5.0, 80.0, 0.005)  # the periods scanned (s); 5 ms steps resolve a peak of width ~T^2/500 s
MERGE_S = 0.1  # steps on different inputs within this many seconds are one event (the test's rule, Section 70.1)


def opt(name, default, cast=float):
    return cast(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


def opts(name):
    out, i = [], 0
    while i < len(sys.argv):
        if sys.argv[i] == name and i + 1 < len(sys.argv):
            out.append(sys.argv[i + 1])
            i += 2
        else:
            i += 1
    return out


def load(path):
    """Each successful opening: its recorded span and its events [time s, frames, inputs]."""
    rows = []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        if "failed" in r:
            continue
        period = r["rate"] // r["freq"]
        ev = []
        for s in sorted(r.get("slips", []), key=lambda s: s["t_s"]):
            if ev and abs(s["t_s"] - ev[-1][0]) < MERGE_S and (s["frames"] - ev[-1][1]) % period == 0:
                ev[-1][2] += len(s["inputs"])
                continue
            ev.append([s["t_s"], s["frames"], len(s["inputs"])])
        rows.append({"opening": r.get("opening"), "started": r["started"], "from": r["recorded_from_s"],
                     "to": r["recorded_from_s"] + r["recorded_s"], "events": ev, "period": period})
    return rows


def exposure(rows, a, b):
    return sum(max(0.0, min(b, r["to"]) - max(a, r["from"])) for r in rows)


def count(rows, a, b):
    return sum(1 for r in rows for e in r["events"] if a <= e[0] < b)


def rayleigh(t):
    return np.abs(np.exp(2j * np.pi * np.outer(1.0 / PERIODS, t)).sum(axis=1)) / len(t)


def main():
    path = sys.argv[1]
    t_min = opt("--tmin", 10.0)
    trials = opt("--trials", 2000, int)
    rows = load(path)
    rep = {"file": Path(path).name, "openings": len(rows)}
    ev = [e for r in rows for e in r["events"]]
    raw = sum(len(json.loads(ln).get("slips", [])) for ln in Path(path).read_text(encoding="utf-8").splitlines()
              if ln.strip())
    slipped = sum(1 for r in rows if r["events"])
    print(f"{path}: {len(rows)} openings recorded from {min(r['from'] for r in rows):.2f} to "
          f"{max(r['to'] for r in rows):.1f} s; {slipped} slipped; {len(ev)} events ({raw} steps as the test lists "
          f"them); first opening {rows[0]['started']}, last {rows[-1]['started']}")
    sizes = {}
    for e in ev:
        key = e[1] if abs(abs(e[1]) - rows[0]["period"] / 2) > 2 else f"+-{rows[0]['period'] // 2}"
        sizes[key] = sizes.get(key, 0) + 1
    print("event sizes (frames: count):", dict(sorted(sizes.items(), key=lambda kv: str(kv[0]))))
    print("events per opening (count: openings):",
          dict(sorted({n: sum(1 for r in rows if len(r['events']) == n) for n in range(6)}.items())))
    rep.update(slipped=slipped, events=len(ev), steps_listed=raw, sizes={str(k): v for k, v in sizes.items()})

    end = max(r["to"] for r in rows)
    edges = [0.5, 2, 5, 10, 20, 50] + [float(x) for x in range(100, int(end // 100) * 100 + 1, 100)]
    edges = [e for e in edges if e < end] + [math.ceil(end)]
    print("events per second in spans after the streams started:")
    rep["spans"] = []
    for a, b in zip(edges[:-1], edges[1:]):
        n, x = count(rows, a, b), exposure(rows, a, b)
        print(f"  {a:5.1f} to {b:5.0f} s: {n:3d} in {x:8.1f} s = {n / x:.5f} per s")
        rep["spans"].append({"from": a, "to": b, "events": n, "seconds": round(x, 1)})
    late_n, late_x = count(rows, 20, 1e9), exposure(rows, 20, 1e9)
    print(f"  from 20 s on: {late_n} in {late_x:.0f} s = {late_n / late_x:.5f} per s")

    l100 = [r for f in opts("--linux100") for r in load(f)]
    if l100:
        for lim in (2.0, 20.0):
            k1 = sum(1 for r in rows if any(e[0] < lim for e in r["events"]))
            k2 = sum(1 for r in l100 if any(e[0] < lim for e in r["events"]))
            p = fisher_exact([[k1, len(rows) - k1], [k2, len(l100) - k2]])[1]
            print(f"slipped by {lim:g} s: {k1} of {len(rows)} here, {k2} of {len(l100)} in the openings of 100 s; "
                  f"Fisher's p = {p:.3f}")
        n1, x1 = count(rows, 20, 100), exposure(rows, 20, 100)
        n2, x2 = count(l100, 20, 100), exposure(l100, 20, 100)
        p = binomtest(n1, n1 + n2, x1 / (x1 + x2)).pvalue
        print(f"20 to 100 s: {n1} in {x1:.0f} s ({n1 / x1:.5f} per s) here, {n2} in {x2:.0f} s ({n2 / x2:.5f} per s) "
              f"in the openings of 100 s; conditional binomial p = {p:.3f}")
        n1b, n2b = count(rows, 100, 1e9), count(rows, 20, 100)
        x1b, x2b = exposure(rows, 100, 1e9), exposure(rows, 20, 100)
        p = binomtest(n1b, n1b + n2b, x1b / (x1b + x2b)).pvalue
        print(f"here, 100 s to the end against 20 to 100 s: {n1b} in {x1b:.0f} s against {n2b} in {x2b:.0f} s; "
              f"conditional binomial p = {p:.3f}")

    late = np.array([e[0] for e in ev if e[0] > t_min])
    R = rayleigh(late)
    i = int(np.argmax(R))
    peaks = []
    for j in np.argsort(R)[::-1]:
        if all(abs(PERIODS[j] - q) > 0.5 for q, _ in peaks):
            peaks.append((PERIODS[j], R[j]))
        if len(peaks) == 5:
            break
    print(f"lattice: {len(late)} events after {t_min:g} s; R(T) peaks at T = {PERIODS[i]:.3f} s with R = {R[i]:.3f}; "
          f"times at random give about 1/sqrt(N) = {1 / math.sqrt(len(late)):.3f}")
    print("  the highest separate peaks:", ", ".join(f"{q:.3f} s: {v:.3f}" for q, v in peaks))
    rng = np.random.default_rng(1)
    lo = np.array([max(r["from"], t_min) for r in rows])
    hi = np.array([r["to"] for r in rows])
    best = np.empty(trials)
    for n in range(trials):
        k = rng.integers(0, len(rows), len(late))
        best[n] = rayleigh(lo[k] + rng.random(len(late)) * (hi[k] - lo[k])).max()
    reach = int((best >= R[i]).sum())
    print(f"  Monte Carlo, {trials} sets of {len(late)} uniform times over the openings' spans, the same scan: "
          f"its maximum reached {R[i]:.3f} in {reach} sets; median of the maxima {np.median(best):.3f}, 99th "
          f"percentile {np.percentile(best, 99):.3f}, largest {best.max():.3f}")
    T = PERIODS[i]
    t0 = (np.angle(np.exp(2j * np.pi * late / T).sum()) / (2 * np.pi) * T) % T
    for _ in range(6):
        k = np.round((late - t0) / T)
        A = np.vstack([np.ones_like(k), k]).T
        (t0, T), *_ = np.linalg.lstsq(A, late, rcond=None)
    k = np.round((late - t0) / T)
    res = late - (t0 + k * T)
    dof = len(late) - 2
    s2 = float((res ** 2).sum() / dof)
    cov = s2 * np.linalg.inv(A.T @ A)
    print(f"  least-squares lattice: t0 = {t0:.3f} +- {math.sqrt(cov[0, 0]):.3f} s, T = {T:.4f} +- "
          f"{math.sqrt(cov[1, 1]):.4f} s (one standard error); residuals rms {math.sqrt(np.mean(res ** 2)):.3f} s, "
          f"median |r| {np.median(np.abs(res)):.3f} s, largest |r| {np.abs(res).max():.3f} s; k from {int(k.min())} "
          f"to {int(k.max())}")
    print(f"  residual against k: slope {np.polyfit(k, res, 1)[0] * 1e3:+.1f} ms per k; mean residual "
          f"{res.mean():+.3f} s")
    early = sorted(e[0] for e in ev if e[0] <= t_min)
    if early:
        print(f"  events up to {t_min:g} s: {len(early)}, from {early[0]:.2f} to {early[-1]:.2f} s (lattice point k = 0 "
              f"at {t0:.2f} s)")
    else:  # the control run of Section 74.8 had none
        print(f"  events up to {t_min:g} s: none (lattice point k = 0 at {t0:.2f} s)")
    rep["lattice"] = {"events": int(len(late)), "R": round(float(R[i]), 4), "T_scan": round(float(PERIODS[i]), 3),
                      "mc_trials": trials, "mc_reached": reach, "mc_p99": round(float(np.percentile(best, 99)), 4),
                      "t0": round(float(t0), 4), "T": round(float(T), 5), "se_t0": round(math.sqrt(cov[0, 0]), 4),
                      "se_T": round(math.sqrt(cov[1, 1]), 5), "rms": round(float(math.sqrt(np.mean(res ** 2))), 4)}
    hist = np.histogram(((late - t0) / T + 0.5) % 1.0 - 0.5, bins=10, range=(-0.5, 0.5))[0]
    print("  lattice phase of the events, ten bins from -0.5 to +0.5 of a period:", [int(h) for h in hist])
    print("  every event after T_MIN:")
    for r in rows:
        for e in r["events"]:
            if e[0] > t_min:
                kk = round((e[0] - t0) / T)
                print(f"    opening {r['opening']:>3}: {e[0]:8.3f} s, {e[1]:+4d} frames on {e[2]} inputs, k = {kk:>3}, "
                      f"residual {e[0] - t0 - kk * T:+6.3f} s")
    rep["other"] = {}
    for name, files in (("openings of 100 s under Linux", opts("--linux100")),
                        ("openings under Windows", opts("--windows")),
                        ("openings of the other results files", opts("--other"))):
        if not files:
            continue
        print(f"  {name} on the lattice (events after {t_min:g} s):")
        wide = float(np.abs(res).max())
        rms = float(math.sqrt(np.mean(res ** 2)))
        near = near_wide = total = 0
        for f in files:
            for r in load(f):
                for e in r["events"]:
                    if e[0] > t_min:
                        kk = round((e[0] - t0) / T)
                        d = e[0] - t0 - kk * T
                        total += 1
                        near += int(abs(d) <= rms)
                        near_wide += int(abs(d) <= wide)
                        short = " (recording cut short)" if r["to"] - r["from"] < 99 else ""
                        print(f"    {Path(f).name}, opening {r['opening']}: {e[0]:8.3f} s, {e[1]:+4d} frames, "
                              f"k = {kk:>3}, residual {d:+6.3f} s{short}")
        for lab, n_in, w in ((f"{rms:.3f} s (the rms residual above)", near, rms),
                             (f"{wide:.2f} s (the largest residual above)", near_wide, wide)):
            q = 2 * w / T
            tail = binomtest(n_in, total, q, alternative="greater").pvalue
            print(f"    within {lab} of a lattice point: {n_in} of {total}; a time at random lies so near with "
                  f"chance {q:.3f}, and {n_in} or more of {total} so near has chance {tail:.2g}")
        rep["other"][name] = {"events": total, "within_rms": near, "within_largest_residual": near_wide,
                              "largest_residual_s": round(wide, 3)}
    out = opt("--json", None, str)
    if out:
        Path(out).write_text(json.dumps(rep, indent=1), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
