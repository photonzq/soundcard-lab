"""Usability review 1.8: snapshots and the Files page carry the impulse-response measurement (the impulse, and the
newest gated response) besides the stepped-sine result, which is named with its run; the stepped-sine CSV names all
ten columns, with the same names as the FRA page's Export CSV (H1/gain/relative gain by mode, hd2..hd4 for the
harmonics so that "H2" means only the estimator). Argument: the frontend folder."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("scm_client/filesweb.py", [
    ('''TRACES = ("scope", "spectrum", "measurements", "out_scope", "out_spectrum", "fra", "lockin", "lockin_stream", "meters")''',
     '''TRACES = ("scope", "spectrum", "measurements", "out_scope", "out_spectrum", "fra", "fra_impulse", "fra_gated", "lockin",
          "lockin_stream", "meters")'''),
    ('''FRA_COLUMNS = ["frequency_hz", "gain_db", "phase_deg", "h2_gain_db", "h2_phase_deg", "coherence"]''',
     '''# The stepped-sine result's columns (engine/src/results_layout.h, kFraRows), named as the FRA page's Export CSV names
# them: H1 and H2 with a reference input, the gain relative to 1 kHz when normalized, the plain gain otherwise; the
# harmonics are hd2 to hd4, so that "h2" means only the H2 estimator.
FRA_DIST_COLUMNS = ["thd_dbc", "hd2_dbc", "hd3_dbc", "hd4_dbc"]


def fra_columns(dual, normalized):
    if dual:
        head = ["frequency_hz", "h1_db", "h1_phase_deg", "h2_db", "h2_phase_deg", "coherence"]
    elif normalized:
        head = ["frequency_hz", "relative_gain_db", "relative_phase_deg", "unused_db", "unused_deg", "unused"]
    else:
        head = ["frequency_hz", "gain_db", "phase_deg", "unused_db", "unused_deg", "unused"]
    return head + FRA_DIST_COLUMNS'''),
    ('''        r = json.loads(self.gw.fra_result)
        rows = [list(p) for p in zip(*r["rows"])]
        info = {k: v for k, v in r.items() if k not in ("rows", "type")}
        return {"kind": "table", "title": "Frequency response: frequency, gain and phase (H1 in two-channel mode), H2, "
                "coherence; empty where the engine has no value", "unit": "", "columns": FRA_COLUMNS[:len(r["rows"])],
                "rows": rows, "info": info}''',
     '''        r = json.loads(self.gw.fra_result)
        rows = [list(p) for p in zip(*r["rows"])]
        info = {k: v for k, v in r.items() if k not in ("rows", "type")}
        cols = fra_columns(r.get("reference", -1) >= 0, bool(r.get("normalized")))
        return {"kind": "table", "title": f"Frequency response, stepped sine, run {r.get('run')}: frequency, gain and "
                "phase (H1 and H2 with a reference input, with the coherence), THD and harmonics in dBc; empty where "
                "the engine has no value", "unit": "", "columns": cols[:len(r["rows"])], "rows": rows, "info": info}

    def _fra_impulse(self):
        """The impulse response of the newest swept measurement (scm_client.fra.ImpulseResponse), time from the
        reference origin."""
        imp = self.gw.impulse
        if imp is None:
            return None
        info = {k: v for k, v in imp.message().items() if k != "type"}
        return {"kind": "time", "title": f"Impulse response, swept measurement, run {imp.run}: time from the "
                "reference origin", "unit": "FS", "x0": imp.first / imp.rate, "dx": 1.0 / imp.rate,
                "columns": ["impulse"], "values": np.asarray(imp.samples, dtype=np.float64)[np.newaxis, :], "info": info}

    def _fra_gated(self):
        """The frequency response of the newest gate a page applied to that impulse."""
        g = self.gw.fra_gated
        if g is None:
            return None
        rows = [list(p) for p in zip(*(g["rows"] + [g["unwrapped_phase_deg"]]))]
        info = {k: v for k, v in g.items() if k not in ("rows", "unwrapped_phase_deg", "type")}
        return {"kind": "table", "title": f"Frequency response, gated impulse, run {g.get('run')}, gate "
                f"{g.get('start_ms'):.3f} to {g.get('end_ms'):.3f} ms: frequency, gain, phase and unwrapped phase",
                "unit": "", "columns": ["frequency_hz", "gain_db", "phase_deg", "unwrapped_phase_deg"], "rows": rows,
                "info": info}'''),
])

patch("gateway.py", [
    ('''                    self.impulse_number = captured.number
                    self.impulse = ImpulseResponse(captured)''',
     '''                    self.impulse_number = captured.number
                    self.impulse = ImpulseResponse(captured)
                    self.fra_gated = None  # a gate of the earlier impulse no longer applies'''),
    ('''                except ValueError as e:
                    result = {"type": "fra_gate", "error": str(e)}
            await self._broadcast(''',
     '''                except ValueError as e:
                    result = {"type": "fra_gate", "error": str(e)}
            if "error" not in result:
                self.fra_gated = result
            await self._broadcast('''),
])

patch("web/files.js", [
    ('''                     fra: "Frequency response", lockin: "Lock-in demodulators",''',
     '''                     fra: "Frequency response (stepped sine)", fra_impulse: "Impulse response (swept)",
                     fra_gated: "Frequency response (gated impulse)", lockin: "Lock-in demodulators",'''),
])

patch("web/fra.js", [
    ('''        headers += ",thd_dbc,h2_dbc,h3_dbc,h4_dbc";''',
     '''        headers += ",thd_dbc,hd2_dbc,hd3_dbc,hd4_dbc";  // hd: harmonics, as the gateway's CSV names them'''),
])

# the impulse is forgotten in two places (start and disconnect): the gated response with it, in both
path = f"{root}/gateway.py"
g = open(path, encoding="utf-8", newline="").read()
gnl = "\r\n" if "\r\n" in g else "\n"
a = ("        self.impulse_number = 0\n        self.impulse = None\n").replace("\n", gnl)
if g.count(a) != 2:
    raise SystemExit(f"gateway.py: impulse reset found {g.count(a)} times")
g = g.replace(a, a + "        self.fra_gated = None  # the newest gated response a page asked for (snapshots, Files page)" + gnl)
open(path, "w", encoding="utf-8", newline="").write(g)
print("patched gateway.py (impulse resets)")
