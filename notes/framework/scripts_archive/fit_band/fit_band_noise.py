"""Plan Section 146: whether fitting the delay over a band around one resonance makes the resonance's frequency and Q
more sensitive to noise (the user: "do consider if delay can make it more sensitive to noise"). The made-up response of
fit_band_trial.py with a delay of 1 ms (as a measurement not aligned in time carries one) is drawn again with 40
independent noise draws at each of two SNRs, 60 and 40 dB, and each draw is fitted by the gateway's own fitter
(pzfit_check --reply) over the two bands, 200 to 450 Hz around the resonance at 300 Hz (Q 8) and 1.5 to 3.8 kHz around
the one at 2.4 kHz (Q 6), with the dialog's defaults and the delay fitted, off, or entered as the true 1 ms. For each
SNR, band and delay setting it gives the fits that ended good, the bias and the spread (standard deviation) of the
fitted pair's natural frequency and Q in per cent of the true values, the spread's ratio to the delay entered (the delay
known: the fewest free parameters), the fitted delay's mean and spread, its correlation with the fitted Q and f0 across
the draws, and the orders the fitter chose. The process runs at below-normal priority. Record:
research_records/fit_band/band_noise.txt; the draws as JSON in the ignored research_records/fit_band/local/.

Run:  python fit_band_noise.py PZFIT_CHECK [DRAWS]
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fit_band_trial as trial  # noqa: E402

FW = HERE.parents[1]
RECORD = FW / "research_records" / "fit_band" / "band_noise.txt"
DRAWS_JSON = FW / "research_records" / "fit_band" / "local" / "band_noise_draws.json"
DELAY = 1e-3
SETTINGS = [("fitted", 0.0), ("none", 0.0), ("entered", DELAY)]


def below_normal():
    try:
        import psutil
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)  # the fitter's processes inherit it
    except Exception as e:  # noqa: BLE001
        print(f"(priority not lowered: {e})")


def one(exe, snr_db, seed, name, mode, entered):
    trial.SNR_DB = snr_db
    f, h, snr = trial.made_up(seed=seed, delay=DELAY)
    f_true, q_true = {n: (f0, q) for n, f0, q in trial.TRUE}[name]
    rep = trial.fit(exe, f, h, snr, trial.BANDS[name], mode, entered)
    if not rep.get("ok"):
        return {"ok": False, "why": rep.get("error")}
    pairs = [r for r in rep["poles"] if r[1]]
    count = lambda roots: sum(2 if y else 1 for _, y in roots)
    out = {"ok": True, "why": rep.get("why"), "poles": count(rep["poles"]), "zeros": count(rep["zeros"]),
           "delay": rep.get("delay", 0.0), "chi2_nu": rep.get("chi2_nu")}
    if pairs:
        best = min(pairs, key=lambda r: abs(trial.natural(r)[0] - f_true))
        f0, q = trial.natural(best)
        out.update(f0_pct=100 * (f0 / f_true - 1), q_pct=100 * (q / q_true - 1))
    return out


def summary(rows):
    good = [r for r in rows if r.get("ok") and r.get("why") == "good" and "f0_pct" in r]
    f0 = np.array([r["f0_pct"] for r in good])
    q = np.array([r["q_pct"] for r in good])
    d = np.array([r["delay"] for r in good])
    orders = [f"{r['poles']}/{r['zeros']}" for r in good]
    common = max(set(orders), key=orders.count) if orders else "-"
    def corr(a, b):
        ok = len(a) > 2 and np.std(a) > 0 and np.std(b) > 0
        return float(np.corrcoef(a, b)[0, 1]) if ok else float("nan")
    return {"n": len(rows), "good": len(good), "f0_bias": float(f0.mean()) if len(f0) else float("nan"),
            "f0_sd": float(f0.std(ddof=1)) if len(f0) > 1 else float("nan"),
            "q_bias": float(q.mean()) if len(q) else float("nan"),
            "q_sd": float(q.std(ddof=1)) if len(q) > 1 else float("nan"),
            "delay_mean_ms": float(1e3 * d.mean()) if len(d) else float("nan"),
            "delay_sd_us": float(1e6 * d.std(ddof=1)) if len(d) > 1 else float("nan"),
            "corr_delay_q": corr(d, q), "corr_delay_f0": corr(d, f0),
            "orders_common": common, "orders_kinds": len(set(orders)),
            "poles_range": [min(r["poles"] for r in good), max(r["poles"] for r in good)] if good else None}


def main():
    exe = sys.argv[1]
    draws = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    below_normal()
    results, lines = {}, []
    lines.append(f"Made-up response of fit_band_trial.py with a delay of {DELAY * 1e3:g} ms, {draws} noise draws per "
                 "SNR (seeds 1000 and up); the dialog's defaults; the pair nearest each resonance; spreads are "
                 "standard deviations over the good fits, in per cent of the true f0 and Q.")
    for snr_db in (60.0, 40.0):
        for name, f_true, q_true in trial.TRUE:
            ref_sd = None
            for mode, entered in SETTINGS[::-1]:  # the delay entered first: the others' spreads are against it
                rows = [one(exe, snr_db, 1000 + k, name, mode, entered) for k in range(draws)]
                s = summary(rows)
                results[f"{snr_db:g} {name} {mode}"] = {"summary": s, "draws": rows}
                if mode == "entered":
                    ref_sd = (s["f0_sd"], s["q_sd"])
                ratio = (s["f0_sd"] / ref_sd[0], s["q_sd"] / ref_sd[1]) if ref_sd else (float("nan"),) * 2
                lines.append(
                    f"SNR {snr_db:g} dB, resonance {name} ({f_true:g} Hz, Q {q_true:g}), band "
                    f"{trial.BANDS[name][0]:g} to {trial.BANDS[name][1]:g} Hz, delay {mode}: "
                    f"good {s['good']}/{s['n']}; "
                    f"f0 {s['f0_bias']:+.4f} +- {s['f0_sd']:.4f} %, Q {s['q_bias']:+.3f} +- {s['q_sd']:.3f} %; "
                    "spreads "
                    f"{ratio[0]:.2f} and {ratio[1]:.2f} times the delay entered's; "
                    f"delay {s['delay_mean_ms']:.4f} ms +- "
                    f"{s['delay_sd_us']:.2f} us, correlation with Q {s['corr_delay_q']:+.2f}, with f0 "
                    f"{s['corr_delay_f0']:+.2f}; orders most often {s['orders_common']} (poles/zeros), "
                    f"{s['orders_kinds']} different, poles {s['poles_range']}")
                print(lines[-1], flush=True)
    RECORD.parent.mkdir(parents=True, exist_ok=True)
    RECORD.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    DRAWS_JSON.parent.mkdir(parents=True, exist_ok=True)
    DRAWS_JSON.write_text(json.dumps(results, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
