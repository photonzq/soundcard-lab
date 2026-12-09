"""Physical units in the exported traces (notes/framework/interfaces.md, Section 22.6: "Exports carry both units and the
calibration's name"). The Files page's traces (scm_client.filesweb) stay in full scale; annotate() adds the calibration
in force to each trace's info and, beside the full-scale columns or rows, the same values in physical units where the
calibration has what they need:

- a value in FS (a sample, an rms, a peak) times K in V/FS gives V (plan, Eq. 75), and times sqrt(2) p0 10^(L_FS/20)
  gives Pa, with p0 = 20 uPa and L_FS the level in dB SPL of a full-scale sine (Eq. 79);
- a level in dBFS, a full-scale sine reading 0 dBFS, plus 20 log10(K/sqrt 2) gives dBV, plus 2.2185 dB more gives dBu
  (Eq. 76), and plus L_FS gives dB SPL;
- a density in dB re 1 FS^2/Hz plus 20 log10 K gives dB re 1 V^2/Hz;
- a frequency response's gain in dB plus 20 log10(K_response/K_output) gives the gain in V/V against the generator, or
  plus 20 log10(K_response/K_reference) with a reference input (Eq. 82);
- the lock-in's X + iY in FS rms times the gateway's factor K_in H_eq(h f_r) gives V rms (Section 22.6).

A channel without the factor gets an empty value. The names of added columns end in the unit (`ch1_V`, `ch1_dBV`,
`gain_v_db`); added table rows name the unit in brackets as the full-scale rows do."""
import math

import numpy as np

P0 = 20e-6  # Pa, 0 dB SPL
DBU = -20 * math.log10(math.sqrt(0.6))  # dBu - dBV = 2.2185 dB
SENTINEL = -300.0  # the spectrum's stand-in for a value that is not positive (scm_client.filesweb)


def _pa(lfs):
    return None if lfs is None else math.sqrt(2) * P0 * 10 ** (lfs / 20)


def _dbv(k):
    return None if not k else 20 * math.log10(k / math.sqrt(2))


def info(cal):
    """The calibration in force, as each trace's info carries it."""
    ok, msg = cal.volume_status()
    c = cal.cal
    return {"name": c.get("name", ""), "f_cal_hz": c.get("f_cal_hz"), "volume_ok": ok, "volume_message": msg,
            "compensation_on": cal.compensation_on(),
            "inputs": {str(e["channel"]): {"k_v_per_fs": e.get("k_v_per_fs"), "fs_spl_db": e.get("fs_spl_db")}
                       for e in c["inputs"]},
            "outputs": {str(e["channel"]): {"k_v_per_fs": e.get("k_v_per_fs")} for e in c["outputs"]}}


def _has_any(cal):
    c = cal.cal
    return any(e.get("k_v_per_fs") for e in c["inputs"] + c["outputs"]) or \
        any(e.get("fs_spl_db") is not None for e in c["inputs"])


def _channel(name, prefix):
    """The channel index of a column such as ch2 or out1, or None."""
    if name.startswith(prefix) and name[len(prefix):].isdigit():
        return int(name[len(prefix):]) - 1
    return None


def _add_columns(t, new):
    """Append (name, values) rows to a time or frequency trace."""
    if not new:
        return
    v = np.asarray(t["values"], dtype=np.float64)
    t["values"] = np.vstack([v] + [np.asarray(x, dtype=np.float64)[np.newaxis, :] for _, x in new])
    t["columns"] = list(t["columns"]) + [n for n, _ in new]


def _linear(cal, t, prefix, kind):
    """A time trace in FS: per channel V (and Pa for an input with L_FS)."""
    v = np.asarray(t["values"], dtype=np.float64)
    new, units = [], set()
    for i, name in enumerate(t["columns"]):
        ch = _channel(name, prefix)
        if ch is None:
            continue
        k = cal.k(kind, ch)
        if k:
            new.append((f"{name}_V", v[i] * k))
            units.add("_V in V")
        if kind == "input" and cal.fs_spl(ch) is not None:
            new.append((f"{name}_Pa", v[i] * _pa(cal.fs_spl(ch))))
            units.add("_Pa in Pa")
    _add_columns(t, new)
    return units


def _levels(cal, t, prefix, kind):
    """A frequency trace in dBFS: per channel dBV and dBu (and dB SPL for an input with L_FS)."""
    v = np.asarray(t["values"], dtype=np.float64)
    new, units = [], set()
    for i, name in enumerate(t["columns"]):
        ch = _channel(name, prefix)
        if ch is None:
            continue
        keep = v[i] <= SENTINEL + 1  # a value that is not positive stays the stand-in
        o = _dbv(cal.k(kind, ch))
        if o is not None:
            new.append((f"{name}_dBV", np.where(keep, SENTINEL, v[i] + o)))
            new.append((f"{name}_dBu", np.where(keep, SENTINEL, v[i] + o + DBU)))
            units.add("_dBV in dBV, _dBu in dBu")
        lfs = cal.fs_spl(ch) if kind == "input" else None
        if lfs is not None:
            new.append((f"{name}_dBSPL", np.where(keep, SENTINEL, v[i] + lfs)))
            units.add("_dBSPL in dB SPL")
    _add_columns(t, new)
    return units


def _table_rows(cal, t, prefix, kind):
    """A table of quantities (the first column) by channel: rows in FS gain rows in V and Pa, rows in dBFS or dB re a
    full-scale sine gain rows in dBV, dBu and dB SPL, a density in dB re FS^2/Hz gains one in dB re 1 V^2/Hz."""
    cols = list(t["columns"])
    chans = [_channel(c, prefix) for c in cols]
    added = []

    def row(label, fn):
        out = [label]
        for c in range(1, len(cols)):
            ch = chans[c]
            out.append(None)
            if ch is None or c >= len(src) or not isinstance(src[c], (int, float)) or isinstance(src[c], bool):
                continue
            f = fn(ch)
            if f is not None:
                out[-1] = f(float(src[c]))
        return out if any(x is not None for x in out[1:]) else None

    for src in t["rows"]:
        label = str(src[0])
        if label.endswith(" (FS)"):
            base = label[:-len(" (FS)")]
            cands = [(f"{base} (V)", lambda ch: (lambda x, k=cal.k(kind, ch): x * k) if cal.k(kind, ch) else None)]
            if kind == "input":
                cands.append((f"{base} (Pa)", lambda ch: (lambda x, p=_pa(cal.fs_spl(ch)): x * p)
                              if cal.fs_spl(ch) is not None else None))
        elif label.endswith(" (dBFS)") or label.endswith(" (dB re a full-scale sine)"):
            base = label[:label.rindex(" (")]
            cands = [(f"{base} (dBV)", lambda ch: (lambda x, o=_dbv(cal.k(kind, ch)): x + o)
                      if cal.k(kind, ch) else None),
                     (f"{base} (dBu)", lambda ch: (lambda x, o=_dbv(cal.k(kind, ch)): x + o + DBU)
                      if cal.k(kind, ch) else None)]
            if kind == "input":
                cands.append((f"{base} (dB SPL)", lambda ch: (lambda x, o=cal.fs_spl(ch): x + o)
                              if cal.fs_spl(ch) is not None else None))
        elif label.endswith(" (dB re FS^2/Hz)"):
            base = label[:-len(" (dB re FS^2/Hz)")]
            cands = [(f"{base} (dB re 1 V^2/Hz)", lambda ch: (lambda x, o=20 * math.log10(cal.k(kind, ch)): x + o)
                      if cal.k(kind, ch) else None)]
        else:
            continue
        for lab, fn in cands:
            r = row(lab, fn)
            if r is not None:
                added.append(r)
    t["rows"] = list(t["rows"]) + added
    return {"rows in V, Pa, dBV, dBu, dB SPL as named"} if added else set()


def _ratio_db(cal, response, other, other_kind):
    """20 log10(K_response / K_other), or None."""
    kr, ko = cal.k("input", response), cal.k(other_kind, other)
    return 20 * math.log10(kr / ko) if kr and ko else None


def _fra(cal, t):
    i = t.get("info", {})
    response, ref, out = int(i.get("response", -1)), int(i.get("reference", -1)), int(i.get("output", 0))
    if response < 0 or i.get("normalized"):
        return set()  # a gain relative to 1 kHz is a ratio of one channel's values and has no unit to change
    cols = list(t["columns"])
    if ref >= 0:
        o = _ratio_db(cal, response, ref, "input")
        targets = [("h1_db", "h1_v_db"), ("h2_db", "h2_v_db")]
        pa = None
    else:
        o = _ratio_db(cal, response, out, "output")
        targets = [("gain_db", "gain_v_db")]
        lfs, ko = cal.fs_spl(response), cal.k("output", out)
        pa = 20 * math.log10(_pa(lfs) / ko) if lfs is not None and ko else None
    new = []
    if o is not None:
        new += [(src, name, o) for src, name in targets if src in cols]
    if pa is not None and "gain_db" in cols:
        new.append(("gain_db", "gain_pa_per_v_db", pa))
    if not new:
        return set()
    rows = []
    for r in t["rows"]:
        extra = []
        for src, _, off in new:
            g = r[cols.index(src)]
            extra.append(None if g is None else g + off)
        rows.append(list(r) + extra)
    t["rows"] = rows
    t["columns"] = cols + [name for _, name, _ in new]
    return {"_v_db in dB re 1 V/V", "_pa_per_v_db in dB re 1 Pa/V"} if pa is not None else {"_v_db in dB re 1 V/V"}


def _fra_gain_columns(cal, t, gain_col, value_scale):
    """The gated response (a table with gain_db) or the impulse response (a time trace): scaled by the same ratio as
    the stepped-sine result, when its info names the channels."""
    i = t.get("info", {})
    if "response" not in i:
        return set()
    response, ref, out = int(i.get("response", -1)), int(i.get("reference", -1)), int(i.get("output", 0))
    o = _ratio_db(cal, response, ref, "input") if ref >= 0 else _ratio_db(cal, response, out, "output")
    if o is None or response < 0:
        return set()
    if value_scale:
        _add_columns(t, [(f"{t['columns'][0]}_v_per_v", np.asarray(t["values"], dtype=np.float64)[0] * 10 ** (o / 20))])
        return {"_v_per_v in V/V"}
    cols = list(t["columns"])
    if gain_col not in cols:
        return set()
    j = cols.index(gain_col)
    t["rows"] = [list(r) + [None if r[j] is None else r[j] + o] for r in t["rows"]]
    t["columns"] = cols + ["gain_v_db"]
    return {"gain_v_db in dB re 1 V/V"}


def _lockin(cal, t):
    snap = getattr(cal.gw.lockin, "snapshot", None) or {}
    demods = snap.get("demods") or []
    cols = list(t["columns"])
    if "cal" in cols:  # null factors would otherwise appear as a column of empty values
        j = cols.index("cal")
        cols.pop(j)
        t["rows"] = [list(r[:j]) + list(r[j + 1:]) for r in t["rows"]]
    t["columns"] = cols
    if not any(d.get("cal") for d in demods):
        return set()
    ix, iy, ir, ip = (cols.index(k) if k in cols else None for k in ("x", "y", "r", "phase"))
    rows = []
    for n, r in enumerate(t["rows"]):
        c = demods[n].get("cal") if n < len(demods) else None
        extra = [None, None, None, None]
        if c and None not in (ix, iy) and r[ix] is not None and r[iy] is not None:
            h = complex(*c)
            z = complex(r[ix], r[iy]) * h
            extra = [z.real, z.imag, abs(z), (r[ip] + math.atan2(h.imag, h.real)) if ip is not None and
                     r[ip] is not None else None]
        rows.append(list(r) + extra)
    t["rows"] = rows
    t["columns"] = cols + ["x_v", "y_v", "r_v", "phase_v_rad"]
    return {"x_v, y_v, r_v in V rms; phase_v_rad with the factor's phase"}


def _lockin_stream(cal, t):
    snap = getattr(cal.gw.lockin, "snapshot", None) or {}
    demods = snap.get("demods") or []
    v = np.asarray(t["values"], dtype=np.float64)
    cols = list(t["columns"])
    new = []
    for i, name in enumerate(cols):
        if not name.startswith("X"):
            continue
        j = int(name[1:]) - 1
        yname = f"Y{j + 1}"
        if yname not in cols or j >= len(demods) or not demods[j].get("cal"):
            continue
        z = (v[i] + 1j * v[cols.index(yname)]) * complex(*demods[j]["cal"])
        new += [(f"{name}_V", z.real), (f"{yname}_V", z.imag)]
    _add_columns(t, new)
    return {"_V in V rms"} if new else set()


def annotate(cal, key, t):
    """Add the calibration in force to the trace's info and its values in physical units where it can."""
    try:
        t.setdefault("info", {})["calibration"] = info(cal)
        units = set()
        if key == "lockin":  # the factor column goes in any case
            units = _lockin(cal, t)
        elif not _has_any(cal):
            return
        elif key == "scope":
            units = _linear(cal, t, "ch", "input")
        elif key == "out_scope":
            units = _linear(cal, t, "out", "output")
        elif key == "spectrum":
            units = _levels(cal, t, "ch", "input")
        elif key == "out_spectrum":
            units = _levels(cal, t, "out", "output")
        elif key in ("measurements", "meters"):
            units = _table_rows(cal, t, "ch", "input")
        elif key == "fra":
            units = _fra(cal, t)
        elif key == "fra_gated":
            units = _fra_gain_columns(cal, t, "gain_db", False)
        elif key == "fra_impulse":
            units = _fra_gain_columns(cal, t, None, True)
        elif key == "lockin_stream":
            units = _lockin_stream(cal, t)
        if units:
            t["unit"] = (t.get("unit") or "") + ("; " if t.get("unit") else "") + "; ".join(sorted(units))
            t["title"] = t["title"] + f"; physical units from the calibration {cal.cal.get('name') or '(unsaved)'}"
    except (ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
        t.setdefault("info", {})["calibration_error"] = str(e)
