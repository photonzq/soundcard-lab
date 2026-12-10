"""Fixes in the Python gateway of the faults found while porting it (framework_plan.md, Section 36.7):

1. The Filters page's plots of the applied design were cached under id() of the design, which a new design can reuse
   once the old one is freed: each stored design now carries a serial number, and the cache key uses it.
2. filt_seen, the number of the last filter result read, now goes back to 0 when the results mapping closes, so that a
   new engine's filter slot is read from its first result.
3. A channel whose only filter is the Gaussian FIR (no sections) beside an equaliser on another channel was switched
   off: a channel is switched off only when it has neither sections nor a Gaussian width.
4. The generator filter's pole-zero list: SciPy pairs an odd-order filter's roots so that one section has two zeros
   and one pole and another one zero and two poles; each then carries a root at z = 0 that the other cancels. The
   roots at the origin of one block now cancel in pairs, and a root left at the origin (a pure delay or advance, with
   no image in the s-plane) is left out of the natural frequencies, where its frequency was infinite and refused the
   whole preview.
5. _resolve_tone_freq read the engine's state record by attribute and fields that do not exist: it now takes the input
   and output streams' rates from _input_slot and _output_slot.
6. The FRA phase goes back to idle when the results mapping closes, and the pages hear of it.

Argument: the repository root.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def patch(rel, edits):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{rel}: expected one match, found {n}: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(f"{rel}: {len(edits)} edits")


patch("frontend/gateway.py", [
    # 1. the design serial
    ("""        self.filt_applied_plots = (None, None)  # (key, plots) of the applied design last analysed
""",
     """        self.filt_applied_plots = (None, None)  # (key, plots) of the applied design last analysed
        self.filt_serial = 0  # the serial number of the last design stored, the plots' cache key (not id(), reused)
"""),
    ("""                key = (id(d), fs, want_time)  # the applied design changes only on an apply: analyse it once""",
     """                key = (d["serial"], fs, want_time)  # the applied design changes only on an apply: analyse it once"""),
    ("""        for c in chans:
            self.filt_applied[c] = d["cfg"]
            self.filt_design[c] = d
        self.filt_fs = fs
        settle = r["results"][2]""",
     """        self.filt_serial += 1
        d["serial"] = self.filt_serial
        for c in chans:
            self.filt_applied[c] = d["cfg"]
            self.filt_design[c] = d
        self.filt_fs = fs
        settle = r["results"][2]"""),
    ("""        if d is not None:
            self.filt_applied[c] = d["cfg"]
            self.filt_design[c] = d  # the high-pass and low-pass alone: the FRA's correction leaves the equaliser in""",
     """        if d is not None:
            self.filt_serial += 1
            d["serial"] = self.filt_serial
            self.filt_applied[c] = d["cfg"]
            self.filt_design[c] = d  # the high-pass and low-pass alone: the FRA's correction leaves the equaliser in"""),
    # 3. the Gaussian alone beside an equaliser
    ("""        if not rows:
            r = await self._cmd(L.CMD_FILTER_OFF, iargs=(0, 0, 1 << c, 0))""",
     """        if not rows and (d is None or not d["sigma"]):  # a Gaussian FIR alone has no sections but is a filter
            r = await self._cmd(L.CMD_FILTER_OFF, iargs=(0, 0, 1 << c, 0))"""),
    # 2. and 6. when the results mapping closes
    ("""        self.fra_gated = None  # the newest gated response a page asked for (snapshots, Files page)
        self.cached.pop("fra", None)
        self.sweeps.stop("engine")""",
     """        self.fra_gated = None  # the newest gated response a page asked for (snapshots, Files page)
        self.cached.pop("fra", None)
        self.filt_seen = 0  # a new mapping counts its results from 0
        if self.fra_phase != "idle":  # no FRA runs without the engine: the pages' headers stop showing one
            self.fra_phase = "idle"
            self.state_dirty = True
        self.sweeps.stop("engine")"""),
    # 5. the rate for the bin lock
    ("""        elif self.state is not None:
            ins = self.state.streams[0]
            outs = self.state.streams[1]
            if ins.active and ins.sample_rate:
                fs = float(ins.sample_rate)
            elif outs.active and outs.sample_rate:
                fs = float(outs.sample_rate)""",
     """        elif self.state is not None:  # no input attached yet: the engine's input stream, else its output stream
            _, ins = self._input_slot()
            _, outs = self._output_slot()
            if ins is not None and int(ins["sample_rate"]):
                fs = float(ins["sample_rate"])
            elif outs is not None and int(outs["sample_rate"]):
                fs = float(outs["sample_rate"])"""),
])

patch("frontend/scm_client/genfilter.py", [
    ("""def _natural(r, fs):""",
     """ORIGIN = 1e-12  # |z| at or below which a root counts as z = 0


def _natural(r, fs):"""),
    ("""    out = []
    for r in items:
        if r.imag < -1e-12 * max(abs(r), 1e-300):
            continue
        fn, q, real = _natural(r, fs)""",
     """    out = []
    for r in items:
        if r.imag < -1e-12 * max(abs(r), 1e-300) or abs(r) <= ORIGIN:  # z = 0 has no image in the s-plane
            continue
        fn, q, real = _natural(r, fs)"""),
    ("""    for row in d["par"]:
        take(d.get("par_block", -1), [], _section_roots(row)[1])
    blocks = []""",
     """    for row in d["par"]:
        take(d.get("par_block", -1), [], _section_roots(row)[1])
    # SciPy pairs an odd-order filter's roots so that one section has two zeros and one pole and another one zero and
    # two poles; each then carries a root at z = 0 that the other cancels. A block's roots at the origin cancel in pairs.
    for blk, e in per.items():
        k = min(sum(abs(r) <= ORIGIN for r in e["z"]), sum(abs(r) <= ORIGIN for r in e["p"]))
        for key, flat in (("z", zeros), ("p", poles)):
            left = k
            kept = []
            for r in e[key]:
                if left and abs(r) <= ORIGIN:
                    left -= 1
                else:
                    kept.append(r)
            e[key] = kept
            left = k
            for i in range(len(flat) - 1, -1, -1):
                if left and flat[i][2] == blk and abs(complex(flat[i][0], flat[i][1])) <= ORIGIN:
                    del flat[i]
                    left -= 1
    blocks = []"""),
])
