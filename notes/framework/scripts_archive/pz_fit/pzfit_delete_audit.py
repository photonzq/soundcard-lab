"""What deleting one row of a fit's table does (the user's question: is a large change from deleting a pole or a zero
intrinsic, or the implementation's?). For each row of real fits (a real root, or a complex pair as the table lists it),
over the points of the fit's own region:

  plain     the response with the row deleted and K as it was;
  dialog    as the dialog deletes it (fra_fit.js, deleteRoot: K corrected by Eq. 464 only beyond 10 times the band's
            top, the region's top);
  level     the plain deletion times the real constant that keeps the band's level best: the geometric mean of the
            magnitude ratio (least squares in dB) with the sign that keeps the phase closest, so that what is left is
            the change of shape alone;
  refine    the remaining roots fitted again from where they are (the dialog's Refine; the gateway's own code,
            pzfit_check --reply, with the fit's settings, the start and the fixed marks as the dialog sends them):
            chi2/nu against the fit's own, and the refined model against the data.

Each change is the largest over the region's points of |dB| and of |degrees| against the fit's own response. Each row
is classed by its modulus against the region [lo, hi]: below (under lo/10), in, or above (over 10 hi, where Eq. 464
corrects it), with the ratio to hi, and named a doublet when a root of the other kind lies within 10 % of its modulus
on the same side of the axis.

Each doublet is then deleted as a pair, its pole row and the zero row nearest it together, and measured the same way.

Fits: response A of Section 111.3 ("A, delay entered", gateway/checks/data/pzfit_reference.json) and the live fits of
the E2x2's analog loop of Section 111.16 (their requests and replies in research_records/pz_fit/local/, ignored).

    python pzfit_delete_audit.py PZFIT_CHECK OUT_TXT
"""
import cmath
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
REPO = FW.parents[1]
LOCAL = FW / "research_records" / "pz_fit" / "local"
FAR = 10.0  # fra_fit.js's FAR (Eq. 464)
LIVE = ["merged_m_max_50k_fl3", "merged_m_max_86k_fl3", "merged_m_fixed_4_0o4_1k_fl3", "merged_m_max_50k_fl2",
        "merged_m_max_50k"]


def expand(rows):
    out = []
    for re, im in rows:
        out += [complex(re, im), complex(re, -im)] if im else [complex(re, 0)]
    return out


def synth(t, f):
    """Eq. 449 at the frequencies f (Hz)."""
    s = 1j * np.asarray(f, dtype=float)
    h = np.full(s.shape, complex(t["gain"]), dtype=complex)
    for z in expand(t["zeros"]):
        h *= s - z
    for p in expand(t["poles"]):
        h /= s - p
    return h * np.exp(-2j * np.pi * np.asarray(f) * (t.get("delay") or 0.0))


def change(h, h0):
    r = h / h0
    return float(np.max(np.abs(20 * np.log10(np.abs(r))))), float(np.max(np.abs(np.degrees(np.angle(r)))))


def dialog_factor(row, side, top):
    re, im = row
    if not math.hypot(re, im) > FAR * top:
        return 1.0
    m2 = re * re + im * im
    return (-1 / re if side == "poles" else -re) if im == 0 else (1 / m2 if side == "poles" else m2)


def level_factor(h, h0):
    """The real constant that keeps the band's level best: the geometric mean of |h0/h| and the sign that keeps the
    phase closest."""
    r = h0 / h
    c = math.exp(float(np.mean(np.log(np.abs(r)))))
    plus = float(np.mean(np.abs(np.angle(r))))
    minus = float(np.mean(np.abs(np.angle(-r))))
    return c if plus <= minus else -c


def without(table, side, index):
    """The table with one row of a side deleted, its fixed marks kept in step (K as it was)."""
    t = {k: (list(v) if isinstance(v, list) else v) for k, v in table.items()}
    rows, key = list(t[side]), "pole_fixed" if side == "poles" else "zero_fixed"
    marks = list(t.get(key) or [False] * len(rows))
    del rows[index]
    del marks[index]
    t[side], t[key] = rows, marks
    return t


def refine(exe, request, t):
    """The dialog's Refine of a table: fixed roots stay fixed, the others start where they are."""

    def split(s):
        k = "pole_fixed" if s == "poles" else "zero_fixed"
        m = t.get(k) or [False] * len(t[s])
        return [r for r, f in zip(t[s], m) if f], [r for r, f in zip(t[s], m) if not f]
    fp, free_p = split("poles")
    fz, free_z = split("zeros")
    settings = dict(request["settings"])
    settings.update(fixed_poles=fp, fixed_zeros=fz, cancel=False)
    msg = dict(request)
    msg["settings"] = settings
    msg["start"] = {"poles": free_p, "zeros": free_z, "delay": t.get("delay") or 0.0}
    with tempfile.TemporaryDirectory() as d:
        q, a = Path(d) / "q.json", Path(d) / "a.json"
        q.write_text(json.dumps(msg), encoding="utf-8")
        subprocess.run([exe, "--reply", str(q), str(a)], check=True, capture_output=True)
        return json.loads(a.read_text(encoding="utf-8"))


def doublet(row, side, table):
    r = complex(*row)
    for other in table["zeros" if side == "poles" else "poles"]:
        o = complex(*other)
        if abs(abs(o) - abs(r)) <= 0.1 * abs(r) and (o.real > 0) == (r.real > 0) and abs(r) > 0:
            return True
    return False


def audit(name, request, table, exe, out):
    f = np.asarray(request["f"], dtype=float)
    lo = table["region"][0] if table["region"][0] else float(np.min(f[f > 0]))
    hi = table["region"][1]
    sel = (f >= lo) & (f <= hi)
    data = (np.asarray([v if v is not None else np.nan for v in request["re"]]) +
            1j * np.asarray([v if v is not None else np.nan for v in request["im"]]))
    sel &= ~np.isnan(data)
    fr = f[sel]
    h0 = synth(table, fr)
    fit_err = change(data[sel], h0)
    out.append(f"{name}: {len(table['poles'])} pole rows and {len(table['zeros'])} zero rows, K {table['gain']:.6g}, "
               f"T {table.get('delay') or 0:.4g} s, region {lo:.4g} to {hi:.6g} Hz ({len(fr)} points), chi2/nu "
               f"{table['chi2_nu']:.4g}; the fit against the data: {fit_err[0]:.3g} dB, {fit_err[1]:.3g} deg at most")
    out.append(f"  {'row':<40} {'class':<16} {'plain dB / deg':>17} {'dialog dB / deg':>17} {'level dB / deg':>17} "
               f"{'refined chi2/nu':>15} {'refined vs data dB / deg':>25}")
    rows = []
    for side in ("poles", "zeros"):
        for i, row in enumerate(table[side]):
            r = complex(*row)
            mod = abs(r)
            cls = "below" if mod < lo / FAR else "above" if mod > FAR * hi else "in"
            cls += f" ({mod / hi:.3g} hi)"
            t1 = dict(table)
            t1[side] = [x for k, x in enumerate(table[side]) if k != i]
            h1 = synth(t1, fr)
            plain = change(h1, h0)
            dia = change(h1 * dialog_factor(row, side, hi), h0)
            lev = change(h1 * level_factor(h1, h0), h0)
            rep = refine(exe, request, without(table, side, i))
            if rep.get("ok"):
                hr = synth({"gain": rep["gain"], "delay": rep["delay"], "poles": rep["poles"], "zeros": rep["zeros"]}, fr)
                rd = change(hr, data[sel])
                ref = f"{rep['chi2_nu']:.4g}"
            else:
                rd, ref = (float("nan"), float("nan")), "refused"
            kind = side[:-1] + (" pair" if row[1] else "")
            dbl = ", doublet" if doublet(row, side, table) else ""
            words = f"{kind} {row[0]:.5g}" + (f" +-{abs(row[1]):.5g}j" if row[1] else "") + dbl
            out.append(f"  {words:<40} {cls:<16} {plain[0]:8.3g} / {plain[1]:6.3g} {dia[0]:8.3g} / {dia[1]:6.3g} "
                       f"{lev[0]:8.3g} / {lev[1]:6.3g} {ref:>15} {rd[0]:12.3g} / {rd[1]:8.3g}")
            rows.append({"fit": name, "side": side, "row": row, "class": cls, "plain": plain, "dialog": dia,
                         "level": lev, "refined_chi2": rep.get("chi2_nu"), "refined_vs_data": rd, "doublet": bool(dbl)})
    # the doublets deleted as pairs: each doublet pole row with the zero row of the same kind nearest it
    pairs = []
    for i, prow in enumerate(table["poles"]):
        if not doublet(prow, "poles", table):
            continue
        cand = [(abs(complex(*z) - complex(*prow)), j) for j, z in enumerate(table["zeros"]) if bool(z[1]) == bool(prow[1])]
        if cand:
            pairs.append((i, min(cand)[1]))
    if pairs:
        out.append(f"  doublets deleted as pairs (pole row with the nearest zero row):")
        for i, j in pairs:
            t2 = without(without(table, "poles", i), "zeros", j)
            h2 = synth(t2, fr)
            plain = change(h2, h0)
            lev = change(h2 * level_factor(h2, h0), h0)
            rep = refine(exe, request, t2)
            hr = synth({"gain": rep["gain"], "delay": rep["delay"], "poles": rep["poles"], "zeros": rep["zeros"]}, fr)
            rd = change(hr, data[sel])
            pr, zr = table["poles"][i], table["zeros"][j]
            words = (f"pole {pr[0]:.5g}" + (f" +-{abs(pr[1]):.5g}j" if pr[1] else "") + f" with zero {zr[0]:.5g}" +
                     (f" +-{abs(zr[1]):.5g}j" if zr[1] else ""))
            out.append(f"  {words:<56} {plain[0]:8.3g} / {plain[1]:6.3g} {lev[0]:8.3g} / {lev[1]:6.3g} "
                       f"{rep['chi2_nu']:>12.4g} {rd[0]:10.3g} / {rd[1]:7.3g}")
            rows.append({"fit": name, "side": "doublet", "row": [pr, zr], "plain": plain, "level": lev,
                         "refined_chi2": rep.get("chi2_nu"), "refined_vs_data": rd})
    out.append("")
    return rows


def main():
    exe, out_txt = sys.argv[1], Path(sys.argv[2])
    out, all_rows = [], []
    ref = json.loads((REPO / "gateway" / "checks" / "data" / "pzfit_reference.json").read_text(encoding="utf-8"))
    c = ref["cases"]["A"]
    e = next(x for x in ref["fits"] if x["name"] == "A, delay entered")
    x = e["expect"]
    req = {"type": "fra", "action": "fit", "id": 1, "f": c["f"], "re": c["re"], "im": c["im"], "snr_db": c["snr_db"],
           "settings": dict(e.get("settings") or {"mode": "max", "poles": 20, "zeros": 20, "test": "chi2", "k": 3,
                                                  "s0": 2, "weights": "snr", "floor": 0, "delay_mode": "entered",
                                                  "delay": 0.00025, "f_lo": None, "f_hi": None, "cancel": False,
                                                  "fixed_poles": [], "fixed_zeros": []})}
    table = {"gain": x["gain"], "delay": x["delay"], "poles": x["poles"], "zeros": x["zeros"],
             "pole_fixed": x["pole_fixed"], "zero_fixed": x["zero_fixed"], "region": [x["f_lo"], x["f_hi"]],
             "chi2_nu": x["chi2_nu"]}
    all_rows += audit("A, delay entered (Section 111.3)", req, table, exe, out)
    for name in LIVE:
        q = json.loads((LOCAL / f"{name}_request.json").read_text(encoding="utf-8"))
        a = json.loads((LOCAL / f"{name}_reply.json").read_text(encoding="utf-8"))
        table = {"gain": a["gain"], "delay": a["delay"], "poles": a["poles"], "zeros": a["zeros"],
                 "pole_fixed": a["pole_fixed"], "zero_fixed": a["zero_fixed"], "region": [a["f_lo"], a["f_hi"]],
                 "chi2_nu": a["chi2_nu"]}
        all_rows += audit(f"E2x2 loop, {name.replace('merged_', '')} (Section 111.16)", q, table, exe, out)
    out_txt.write_text("\n".join(out) + "\n", encoding="utf-8")
    out_txt.with_suffix(".json").write_text(json.dumps(all_rows), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
