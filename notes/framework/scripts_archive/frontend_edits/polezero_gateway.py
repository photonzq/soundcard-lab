"""The poles and zeros of a generator filter's design for its editor (framework_plan.md, Section 32.6): genfilter.py
records which block each section belongs to and gains roots(); the gateway's genfilter_view carries them.

    python polezero_gateway.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert s.count(old) == 1, (rel, old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


edit("frontend/scm_client/genfilter.py", [
    ("""    \"\"\"{"ok", "problems", "summary", "blocks" (as stored), "fs", "sos" (serial rows), "par" (parallel rows), "taps",
    "sections", "parallel", "length", "delay_ms", "streaming_ok"}. A refused design has ok False and the reason first
    among the problems; the other problems (graphic bands left out) do not stop it.\"\"\"
    out = {"ok": False, "problems": [], "summary": "", "blocks": [], "fs": float(fs), "sos": np.zeros((0, 6)),
           "par": np.zeros((0, 6)), "taps": np.zeros(0), "sections": 0, "parallel": 0, "length": 0, "delay_ms": 0.0,
           "streaming_ok": True}""",
     """    \"\"\"{"ok", "problems", "summary", "blocks" (as stored), "fs", "sos" (serial rows), "par" (parallel rows), "taps",
    "sections", "parallel", "length", "delay_ms", "streaming_ok", "sos_block" (the block of each serial row),
    "par_block" (the parallel group's block, -1 for none)}. A refused design has ok False and the reason first among
    the problems; the other problems (graphic bands left out) do not stop it.\"\"\"
    out = {"ok": False, "problems": [], "summary": "", "blocks": [], "fs": float(fs), "sos": np.zeros((0, 6)),
           "par": np.zeros((0, 6)), "taps": np.zeros(0), "sections": 0, "parallel": 0, "length": 0, "delay_ms": 0.0,
           "streaming_ok": True, "sos_block": [], "par_block": -1}"""),
    ("""        serial, par, fir, parts, notes = [], np.zeros((0, 6)), None, [], []
""", """        serial, par, fir, parts, notes = [], np.zeros((0, 6)), None, [], []
        owners, par_block = [], -1  # the block of each serial section, and of the parallel group
"""),
    ("""                par = np.asarray(p, float)
            if len(sos):
                serial.append(np.asarray(sos, float))
""", """                par = np.asarray(p, float)
                par_block = i
            if len(sos):
                serial.append(np.asarray(sos, float))
                owners.extend([i] * len(sos))
"""),
    ("""                   parallel=len(par), length=n, delay_ms=1000.0 * (n - 1) / (2.0 * fs) if n else 0.0,
                   streaming_ok=n <= MAX_STREAMING_TAPS)""",
     """                   parallel=len(par), length=n, delay_ms=1000.0 * (n - 1) / (2.0 * fs) if n else 0.0,
                   streaming_ok=n <= MAX_STREAMING_TAPS, sos_block=owners, par_block=par_block)"""),
    ("""def tap_groups(d):""", """def _section_roots(row):
    \"\"\"The zeros and poles in the z-plane of one section (b0 b1 b2 1 a1 a2): the roots of b0 z^2 + b1 z + b2 and of
    z^2 + a1 z + a2, both one degree lower for a first-order section (b2 = a2 = 0), so that no root at z = 0 appears
    that would cancel. A numerator of lower degree (b0 = 0, the step-invariant terms) has its other zeros at infinity.\"\"\"
    b = [float(row[0]), float(row[1]), float(row[2])]
    a = [1.0, float(row[4]), float(row[5])]
    if b[2] == 0.0 and a[2] == 0.0:
        b, a = b[:2], a[:2]
    nz = np.trim_zeros(np.asarray(b), "f")
    return (np.roots(nz) if len(nz) > 1 else np.zeros(0, complex)), np.roots(a)


def _natural(r, fs):
    \"\"\"Natural frequency f_n = |s| / 2 pi (Hz) and Q = |s| / (-2 sigma) of the z-plane root r, s = sigma + j omega =
    fs ln r (framework_plan.md, Eq. 99); Q is None on or right of the frequency axis and at s = 0.\"\"\"
    s = fs * np.log(complex(r))
    fn = abs(s) / (2.0 * np.pi)
    q = abs(s) / (-2.0 * s.real) if s.real < -1e-12 * max(abs(s), 1.0) else None
    return float(fn), (None if q is None else float(q))


def _group(items, fs):
    \"\"\"The roots with Im >= 0 (each conjugate pair once) as [f_n, Q, count], equal ones counted together.\"\"\"
    out = []
    for r in items:
        if r.imag < -1e-12 * max(abs(r), 1e-300):
            continue
        fn, q = _natural(r, fs)
        for e in out:
            if abs(e[0] - fn) <= 1e-9 * max(fn, 1e-9) + 1e-12 and (e[1] is None) == (q is None) and \\
                    (q is None or abs(e[1] - q) <= 1e-9 * q):
                e[2] += 1
                break
        else:
            out.append([fn, q, 1])
    return out


def roots(d):
    \"\"\"The poles and zeros of a design for the editor's map (framework_plan.md, Section 32.6): {"poles", "zeros"} as
    [re, im, block] of z, each serial section's from its own numerator and denominator, the parallel group's poles
    from its sections' denominators (the zeros of their sum are not computed, Section 27.3, so "parallel_zeros" is
    true when they are left out); the FIR's L - 1 zeros are counted ("fir_zeros") but not listed; and "blocks", per
    block that has roots, {block, kind, poles, zeros}, each a list of [f_n (Hz), Q or None, count] for the roots with
    Im >= 0 (framework_plan.md, Eq. 99).\"\"\"
    fs = d["fs"]
    poles, zeros, per = [], [], {}

    def take(blk, zr, pr):
        e = per.setdefault(blk, {"z": [], "p": []})
        for r in zr:
            zeros.append([float(r.real), float(r.imag), int(blk)])
            e["z"].append(r)
        for r in pr:
            poles.append([float(r.real), float(r.imag), int(blk)])
            e["p"].append(r)

    for row, blk in zip(d["sos"], d.get("sos_block", [])):
        zr, pr = _section_roots(row)
        take(blk, zr, pr)
    for row in d["par"]:
        take(d.get("par_block", -1), [], _section_roots(row)[1])
    blocks = []
    for blk in sorted(per):
        kind = d["blocks"][blk]["kind"] if 0 <= blk < len(d["blocks"]) else ""
        blocks.append({"block": int(blk), "kind": kind, "poles": _group(per[blk]["p"], fs),
                       "zeros": _group(per[blk]["z"], fs)})
    return {"poles": poles, "zeros": zeros, "fir_zeros": max(0, int(d["length"]) - 1),
            "parallel_zeros": bool(len(d["par"])), "blocks": blocks}


def tap_groups(d):"""),
])

edit("frontend/gateway.py", [
    ("""        \"\"\"{type: "genfilter_view", slot, fs, output (false: no output stream, designed at the rate seen last or
        48 kHz), ok, summary, sections, parallel, taps, delay_ms, streaming_ok, problems, f, mag_db, phase_deg, gd_ms}:
        the blocks the page is editing, designed but not loaded.\"\"\"""",
     """        \"\"\"{type: "genfilter_view", slot, fs, output (false: no output stream, designed at the rate seen last or
        48 kHz), ok, summary, sections, parallel, taps, delay_ms, streaming_ok, problems, f, mag_db, phase_deg, gd_ms,
        roots (genfilter.roots: the poles and zeros for the editor's map, framework_plan.md Section 32.6)}: the blocks
        the page is editing, designed but not loaded.\"\"\""""),
    ("""        empty = {"f": [], "mag_db": [], "phase_deg": [], "gd_ms": []}
""", """        empty = {"f": [], "mag_db": [], "phase_deg": [], "gd_ms": [],
                 "roots": {"poles": [], "zeros": [], "fir_zeros": 0, "parallel_zeros": False, "blocks": []}}
"""),
    ("""            out.update(GF.plots(d) if GF.active(d) else empty)
            return json.dumps(out, allow_nan=False)""",
     """            out.update(dict(GF.plots(d), roots=GF.roots(d)) if GF.active(d) else empty)
            return json.dumps(out, allow_nan=False)"""),
])
print("ok")
