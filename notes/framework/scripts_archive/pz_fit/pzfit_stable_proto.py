"""Prototype of options O1 to O3 of framework_plan.md, Section 118.5, as the user chose them: the floor of Eq. 459 at
3e-3 by default, the delay fitted by default from a start that the converters' edge does not bias, and the poles held
in the left half-plane by a tick box that is on by default. The reference fit (pzfit_reference.py) is patched here,
not edited, to compare the ways before the gateway and the reference take one:

  stable "off"    the fit as built;
  stable "flip"   each pole that the reweighted fit puts in the right half-plane moved to its mirror image (its real
                  part's sign changed, as vector fitting does: B. Gustavsen, A. Semlyen, "Rational approximation of
                  frequency domain responses by vector fitting", IEEE Transactions on Power Delivery 14(3), 1052-1061
                  (1999), https://doi.org/10.1109/61.772353, Section 2, the end of Stage #1, after Eq. (8), p. 1053),
                  and the refinement's bounds holding every free pole's real part at or below 0;
  stable "zeros"  as "flip", and the zeros fitted again to the flipped poles by least squares before the refinement.

  start "top"     Eq. 460 over the region's top octave (as built);
  start "below"   Eq. 460 over the octave below the top octave;
  start "zero"    0;
  start "multi"   the three above, each a whole fit, the best score kept;
  start "fewest"  the three above, each a whole fit, the good one with the fewest free roots kept (then the least
                  score), else the closest; Max Order's own rule.

On the E2x2's loop measured from 1 Hz to 95 kHz (the ignored research_records/pz_fit/local/) and on responses A to C
of Section 111.3 (pz_fit_candidates.py, the reference's seed): the outcome, the orders, chi2/nu, the delay, the poles
in the right half-plane and the largest deviation from the points, with the time each fit took.

    python pzfit_stable_proto.py RESULT_JSON [--chosen]   (--chosen: the last part alone)
"""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import scipy.optimize as so

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pz_fit_candidates as pc  # noqa: E402
import pzfit_reference as pr  # noqa: E402

MODE = {"stable": "off", "start": "top"}
_refine0, _linear0, _delay0 = pr.refine, pr.linear_fit, pr.delay_start


def flipped(roots):
    return [complex(-abs(r.real), r.imag) for r in roots]


def zeros_for(f, h, w, poles_hz, n_zeros):
    """The zeros that fit N(x) / D(x) to h by weighted least squares for the poles given (x = j f / f_s, the points
    mirrored to -f, N real), as the reweighted fit's numerator is found."""
    if n_zeros == 0:
        return []
    fs = math.sqrt(float(np.min(f)) * float(np.max(f)))
    x = 1j * f / fs
    xm, hm, wm = np.concatenate([x, np.conj(x)]), np.concatenate([h, np.conj(h)]), np.concatenate([w, w])
    dm = np.ones(xm.size, complex)
    for p in poles_hz:
        dm *= xm - p / fs
    sw = np.sqrt(wm) / np.abs(dm)
    qn, hn = pc.arnoldi(xm, sw.astype(complex), n_zeros)
    c = np.real(qn.conj().T @ (sw * hm * dm))
    return pr.canon([z * fs for z in pc.clean_conj(pr.basis_roots(np.real(hn), c))])


def linear_fit(f, h, w, n_poles, n_zeros):
    out = _linear0(f, h, w, n_poles, n_zeros)
    if MODE["stable"] != "off" and any(p.real > 0 for p in out["poles"]):
        out["poles"] = pr.canon(flipped(out["poles"]))
        if MODE["stable"] == "zeros":
            out["zeros"] = zeros_for(f, h, w, out["poles"], n_zeros)
        out["k"] = pr.gain_of(h, pc.eval_pz(f, 1.0, out["zeros"], out["poles"]), w)
    return out


def refine(D, zeros0, poles0, t0, n_par):
    """The reference's refinement (pzfit_reference.refine, the same steps), with each free pole's real part bounded
    at 0 when stable, a start on the right flipped first."""
    if MODE["stable"] == "off":
        return _refine0(D, zeros0, poles0, t0, n_par)
    poles0 = flipped(poles0)
    zv, zk = pr.pack(zeros0, D.fs)
    pv, pk = pr.pack(poles0, D.fs)
    x0 = zv + pv + ([t0 * D.fs] if D.fit_t else [])
    lb, ub = [], []
    for side, kinds in ((0, zk), (1, pk)):
        for kd in kinds:
            lb.append(-pr.BOUND)
            ub.append(0.0 if side else pr.BOUND)
            if kd:
                lb.append(0.0)
                ub.append(pr.BOUND)
    if D.fit_t:
        lb.append(-pr.BOUND)
        ub.append(pr.BOUND)
    sw = np.sqrt(D.w)

    def roots(x):
        zz, nz = pr.unpack(x, zk, D.fs)
        pp, npl = pr.unpack(x[nz:], pk, D.fs)
        t = x[nz + npl] / D.fs if D.fit_t else t0
        return zz, pp, t

    def res(x):
        zz, pp, t = roots(x)
        q = pr.shape(D, zz, pp, t)
        k = pr.gain_of(D.h, q, D.w)
        r = sw * (D.h - k * q)
        return np.concatenate([r.real, r.imag])

    x = np.clip(np.array(x0, float), lb, ub) if x0 else np.zeros(0)
    if x.size:
        try:
            x = so.least_squares(res, x, bounds=(lb, ub), method="trf", jac="2-point", x_scale=1.0, ftol=1e-8,
                                 xtol=1e-8, gtol=1e-8, max_nfev=pr.MAX_NFEV, loss="linear", tr_solver="exact").x
        except ValueError:
            pass
    zz, pp, t = roots(list(x))
    k = pr.gain_of(D.h, pr.shape(D, zz, pp, t), D.w)
    return pr.Fit(zz, pp, k, t, pr.score_of(D, zz, pp, k, t, n_par), n_par)


def delay_start(f, h):
    if MODE["start"] == "zero":
        return 0.0
    if MODE["start"] == "below":
        sel = (f >= f[-1] / 4.0) & (f < f[-1] / 2.0)
        if np.count_nonzero(sel) < 3:
            return 0.0
        up = np.unwrap(np.angle(h))
        x, y = 2.0 * math.pi * f[sel], up[sel]
        dx = x - np.mean(x)
        return -float(np.sum(dx * (y - np.mean(y)))) / float(np.sum(dx * dx))
    return _delay0(f, h)


pr.linear_fit, pr.refine, pr.delay_start = linear_fit, refine, delay_start


def run(f, h, snr, s, stable, start):
    MODE.update(stable=stable, start=start)
    t0 = time.perf_counter()
    if start in ("multi", "fewest"):
        best = None

        def key(o):
            good = o["score"] <= 1.0
            return (0 if good else 1, o["free_poles"] + o["free_zeros"] if good else 0, o["score"])

        for st in ("top", "below", "zero"):
            MODE["start"] = st
            out = pr.fit(f, h, snr, s)
            if not out.get("ok"):
                continue
            if best is None or (out["score"] < best["score"] if start == "multi" else key(out) < key(best)):
                best = out
        out = best
    else:
        out = pr.fit(f, h, snr, s)
    dt = time.perf_counter() - t0
    if not out or not out.get("ok"):
        return f"failed: {out and out.get('error')}", dt
    zs = pr.expand_compact(out["zeros"])
    ps = pr.expand_compact(out["poles"])
    hm = out["gain"] * pc.eval_pz(np.asarray(f), 1.0, zs, ps) * np.exp(-2j * math.pi * np.asarray(f) * out["delay"])
    r = hm / h
    rhp = sum(1 for p in ps if p.real > 0)
    return (f"{out['why']}, {out['free_poles']}/{out['free_zeros']}, chi2/nu {out['chi2_nu']:.4g}, "
            f"T {out['delay'] * 1e6:.3g} us, {rhp} poles on the right, largest "
            f"{np.max(np.abs(20 * np.log10(np.abs(r)))):.3g} dB {np.max(np.abs(np.degrees(np.angle(r)))):.3g} deg, "
            f"{len(out['steps'])} fits"), dt


def main():
    res = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    rows = res["rows"]
    f = np.asarray(rows[0], float)
    h = 10 ** (np.asarray(rows[1], float) / 20) * np.exp(1j * np.radians(np.asarray(rows[2], float)))
    snr = np.asarray(rows[10], float)
    base = {"mode": "max", "poles": 20, "zeros": 20, "test": "chi2", "k": 3.0, "s0": 2.0, "weights": "snr",
            "floor": 3e-3, "delay_mode": "fitted", "delay": 0.0,
            "stable": False}  # the reference's own stable poles (since this prototype) off: the patches here do it
    only_chosen = len(sys.argv) > 2 and sys.argv[2] == "--chosen"
    print("The loop, Max Order to 20/20, all points, the delay fitted:")
    for floor in (() if only_chosen else (3e-3, 1e-3)):
        for stable in ("off", "flip", "zeros"):
            for start in ("top", "below", "zero", "multi"):
                text, dt = run(f, h, snr, dict(base, floor=floor), stable, start)
                print(f"  floor {floor:g}, stable {stable}, start {start}: {text} ({dt:.1f} s)")
    rng = np.random.default_rng(pc.RNG_SEED)
    ca, cb, cc, ce = pc.case_a(rng), pc.case_b(rng), pc.case_c(rng), pc.case_e(rng)
    cd = pc.case_d(np.random.default_rng(pc.RNG_SEED), False)
    print("\nResponses A to C of Section 111.3 (floor 0 as in Section 111.3's runs), the delay fitted:")
    for name, c in (() if only_chosen else (("A", ca), ("B", cb), ("C", cc))):
        for stable in ("off", "zeros"):
            for start in ("top", "below"):
                text, dt = run(c["f"], c["h"], pr.snr_of(c["h"], c["sig"]), dict(base, floor=0.0), stable, start)
                print(f"  {name}, stable {stable}, start {start}: {text} ({dt:.1f} s)")
    print("\nThe chosen way on the loop and on A to E: stable by flipping, the delay fitted, each start alone and the "
          "fewest roots of the three; the floor 3e-3 (the new default) and 0 (Section 111.3's):")
    for floor in (3e-3, 0.0):
        for start in ("top", "below", "zero", "fewest"):
            text, dt = run(f, h, snr, dict(base, floor=floor), "flip", start)
            print(f"  loop, floor {floor:g}, start {start}: {text} ({dt:.1f} s)")
    for name, c in (("A", ca), ("B", cb), ("C", cc), ("D", cd), ("E", ce)):
        for floor in (3e-3, 0.0):
            for start in ("top", "below", "zero", "fewest"):
                text, dt = run(c["f"], c["h"], pr.snr_of(c["h"], c["sig"]), dict(base, floor=floor), "flip", start)
                print(f"  {name}, floor {floor:g}, start {start}: {text} ({dt:.1f} s)")
    MODE.update(stable="off", start="top")


if __name__ == "__main__":
    main()
