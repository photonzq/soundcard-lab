"""Check calibration files against calibration_file_format.md: a fixture calibration set of the impedance page
(format soundcard-impedance-calibration, version 1) or a file of the Calibration page (format scm-calibration-1).

Each finding is an error (the gateway refuses the file, stops reading it, or reads a value other than the one meant)
or a warning (the gateway reads it, but the program itself would not have written it so: a value outside what the
page allows, lists of unequal length that the gateway does not compare, a rule of a later reader). The rules and
their sources in the gateway are those of the document's Sections 3.5 and 4.5 (gateway/src/impedance.cpp: apply_set,
settings_apply, spec_update, float_list; gateway/src/calibration.cpp: parse_cal_file_json).

    python check_calibration_files.py [FILE ...]
    (no files: the document's two examples and the example files in the gateway checks' reference data)
"""
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SET_FORMAT, SET_VERSION = "soundcard-impedance-calibration", 1  # impedance.cpp: kSetFormat, kSetVersion
CAL_FORMAT = "scm-calibration-1"  # calibration.cpp / calibration.py: kCalFormat, FORMAT
STEPS = ("thru", "open", "short", "load")  # impedance_calc.cpp: kImpSteps
INPUT_TYPES = ("mic", "line", "instrument")  # impedance_calc.cpp: kImpInputTypes


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def finite(v):
    return is_num(v) and math.isfinite(v)


def is_int(v):
    """An integer as JSON writes it (1, not 1.0): what yyjson_get_int reads; any other value reads as 0."""
    return isinstance(v, int) and not isinstance(v, bool)


# a whole string as C's strtod reads it with nothing after it (float_list), decimal forms only
_STRTOD = re.compile(r"\s*[-+]?((\d+\.?\d*|\.\d+)([eE][-+]?\d+)?|inf(inity)?|nan)", re.I)


def vnum(v, default):
    """json.cpp's vnum: a number, a boolean as 1 or 0, or numeric text (spaces after it allowed); else the default;
    a value that is not finite also gives the default."""
    if is_num(v):
        x = float(v)
    elif isinstance(v, bool):
        x = 1.0 if v else 0.0
    elif isinstance(v, str) and _STRTOD.fullmatch(v.rstrip(" ")):
        x = float(v)
    else:
        return default
    return x if math.isfinite(x) else default


class Report:
    def __init__(self, label):
        self.label, self.errors, self.warnings = label, [], []

    def error(self, where, text):
        self.errors.append(f"{where}: {text}")

    def warn(self, where, text):
        self.warnings.append(f"{where}: {text}")

    def show(self):
        verdict = "ok" if not self.errors and not self.warnings else ("FAIL" if self.errors else "warn")
        print(f"  {verdict:4} {self.label}: {len(self.errors)} errors, {len(self.warnings)} warnings")
        for e in self.errors:
            print(f"       error   {e}")
        for w in self.warnings:
            print(f"       warning {w}")


# ---- the impedance set ------------------------------------------------------------------------------------------------
def number_list(r, where, v, name):
    """float_list: a list of numbers, null (read as NaN) or numeric text; anything else stops the load."""
    if not isinstance(v, list):
        r.error(where, f"'{name}' is missing or not a list (the load stops here)")
        return None
    out = []
    for i, e in enumerate(v):
        if e is None:
            out.append(math.nan)
        elif isinstance(e, bool):
            r.warn(where, f"{name}[{i}] is a boolean, read as {int(e)}")
            out.append(float(e))
        elif is_num(e):
            out.append(float(e))
        elif isinstance(e, str):
            if _STRTOD.fullmatch(e):
                out.append(float(e))
                r.warn(where, f"{name}[{i}] is text, read as a number")
            else:
                r.error(where, f"{name}[{i}] is text that is not a number (the load stops here)")
                return None
        else:
            r.error(where, f"{name}[{i}] is not a number (the load stops here)")
            return None
    return out


def element(r, where, v):
    """spec_update: {ohm >= 1e-3, extra none|c|l, c_pf >= 0, l_nh >= 0}; other values are clamped or kept."""
    if not isinstance(v, dict):
        r.warn(where, "not an object; the present value is kept")
        return
    if not finite(v.get("ohm")) or v["ohm"] < 1e-3:
        r.warn(where, "ohm missing, not a number or below 1e-3 (raised to 1e-3 or kept)")
    if v.get("extra") not in ("none", "c", "l"):
        r.warn(where, "extra is not none, c or l; the present value is kept")
    for k in ("c_pf", "l_nh"):
        if not finite(v.get(k)) or v[k] < 0:
            r.warn(where, f"{k} missing, not a number or negative (raised to 0 or kept)")


def check_set(d, r):
    if not isinstance(d, dict) or d.get("format") != SET_FORMAT:
        r.error("format", f"not '{SET_FORMAT}': refused")
        return
    ver = d.get("version")
    if ver is None:
        r.warn("version", "missing: read as 0, accepted")
    elif int(vnum(ver, 0.0)) > SET_VERSION:  # py_int: toward zero
        r.error("version", f"{ver!r} is newer than {SET_VERSION}: Import keeps the file, Load refuses it")
    elif not is_int(ver):
        r.warn("version", f"{ver!r} is not the integer the program writes; read as {int(vnum(ver, 0.0))}")
    if not isinstance(d.get("name", ""), str):
        r.warn("name", "not text")
    if not isinstance(d.get("comment", ""), str):
        r.warn("comment", "not text; the page shows it as the gateway turns it into text")
    if not finite(d.get("saved_at")):
        r.warn("saved_at", "missing or not a number: the list shows no age")
    if not isinstance(d.get("settings"), dict):
        r.warn("settings", "missing or not an object (read by no one; written by the program)")
    cfg = d.get("cfg")
    if not isinstance(cfg, dict):
        r.warn("cfg", "missing or not an object: the present settings stay")
        cfg = {}
    if cfg.get("mode", "series") not in ("series", "shunt"):
        r.warn("cfg.mode", "not series or shunt: the present mode stays")
    for k in ("u1", "u2"):
        if k in cfg and (not is_num(cfg[k]) or cfg[k] < 0 or int(cfg[k]) != cfg[k]):
            r.warn(f"cfg.{k}", "not a whole number from 0")
    if "input_type" in cfg and cfg["input_type"] not in INPUT_TYPES:
        r.warn("cfg.input_type", "not mic, line or instrument: the present type stays")
    if "outputs" in cfg and (not is_num(cfg["outputs"]) or int(cfg["outputs"]) & 0xFFFFFFFF == 0):
        r.warn("cfg.outputs", "not a mask with a bit set: the present outputs stay")
    bounds = {"dbfs": (-math.inf, 0.0), "low_hz": (0.0, math.inf), "high_hz": (0.0, math.inf),
              "settle_ms": (5.0, math.inf), "dwell_ms": (0.0, math.inf)}
    for k, (lo, hi) in bounds.items():
        if k in cfg and (not is_num(cfg[k]) or not lo <= cfg[k] <= hi):
            r.warn(f"cfg.{k}", f"outside [{lo}, {hi}] or not a number: clamped or kept")
    if "points" in cfg and (not is_num(cfg["points"]) or cfg["points"] < 2):
        r.warn("cfg.points", "below 2 or not a number: raised to 2 or kept")
    for k in ("r", "std"):
        if k in cfg:
            element(r, f"cfg.{k}", cfg[k])
    skip = cfg.get("skip", {})
    if not isinstance(skip, dict) or any(k not in STEPS for k in skip):
        r.warn("cfg.skip", "not an object of the four steps")
    if cfg.get("interp", "linear") not in ("linear", "pchip"):
        r.warn("cfg.interp", "not linear or pchip: the present rule stays")
    steps = d.get("steps")
    if not isinstance(steps, dict):
        r.warn("steps", "missing or not an object: every step is cleared")
        steps = {}
    for k in steps:
        if k not in STEPS:
            r.warn("steps", f"unknown step '{k}' is ignored")
    for s in STEPS:
        st = steps.get(s)
        if not st:
            continue  # null, false or absent: the step is cleared
        w = f"steps.{s}"
        if not isinstance(st, dict):
            r.error(w, "not an object or null (the load stops here)")
            return
        f = number_list(r, w, st.get("f"), "f")
        re_ = number_list(r, w, st.get("re"), "re") if f is not None else None
        im = number_list(r, w, st.get("im"), "im") if re_ is not None else None
        if im is None:
            return
        if not (len(f) == len(re_) == len(im)):
            r.error(w, "f, re and im differ in length: 'the reading is incomplete' (the load stops here)")
            return
        coh = st.get("coherence")
        if coh:
            c = number_list(r, w, coh, "coherence")
            if c is None:
                return
            if len(c) != len(f):
                r.warn(w, "coherence differs in length from f (not compared by the gateway)")
        if any(not math.isfinite(x) or x <= 0 for x in f):
            r.warn(w, "a frequency is not a positive number")
        elif any(b <= a for a, b in zip(f, f[1:])):
            r.warn(w, "the frequencies do not rise (read correctly all the same: the interpolation sorts them)")
        if not finite(st.get("measured_at")):
            r.warn(w, "measured_at missing or not a number: the step shows no age")
        if not isinstance(st.get("settings"), dict):
            r.warn(w, "settings missing or not an object: read as {}, so every setting is marked as differing")


# ---- the Calibration page's file --------------------------------------------------------------------------------------
def opt(r, where, obj, key, kind, allow_null=True):
    if key not in obj:
        return
    v = obj[key]
    if v is None and allow_null:
        return
    if kind == "num" and not is_num(v):
        r.warn(f"{where}.{key}", "not a number: read as absent")
    elif kind == "str" and not isinstance(v, str):
        r.warn(f"{where}.{key}", "not text: read as empty or the default")
    elif kind == "bool" and not isinstance(v, bool):
        r.warn(f"{where}.{key}", "not true or false: read as false")


def check_cal(d, r):
    if not isinstance(d, dict) or d.get("format") != CAL_FORMAT:
        r.error("format", f"not '{CAL_FORMAT}': refused")
        return
    for k in ("outputs", "inputs"):
        if not isinstance(d.get(k), list):
            r.error(k, "missing or not a list: refused")
            return
    for k in ("name", "note", "created", "instruments"):
        opt(r, "file", d, k, "str", allow_null=False)
    if not finite(d.get("f_cal_hz")):
        r.warn("f_cal_hz", "missing or not a finite number: read as 1000")
    comp = d.get("compensation", {})
    if isinstance(comp, dict):
        opt(r, "compensation", comp, "on", "bool", allow_null=False)
        opt(r, "compensation", comp, "tolerance_db", "num", allow_null=False)
    for part, fields in (("devices", (("id", "str"), ("name", "str"), ("rate", "num"))),
                         ("volume", (("db", "num"), ("mute", "bool")))):
        blk = d.get(part, {})
        if not isinstance(blk, dict):
            r.warn(part, "not an object: read as empty")
            continue
        for side in blk:
            if side not in ("input", "output"):
                r.warn(part, f"'{side}' is neither input nor output: kept but not read")
            elif isinstance(blk[side], dict):
                for k, kind in fields:
                    opt(r, f"{part}.{side}", blk[side], k, kind, allow_null=False)
                if part == "devices" and is_num(blk[side].get("rate")) and not is_int(blk[side]["rate"]):
                    r.warn(f"devices.{side}.rate", "not an integer: read as 0")
    for kind, keys in (("outputs", ("k_v_per_fs", "v_dmm", "a_fs")),
                       ("inputs", ("k_v_per_fs", "v_dmm", "x_rms_fs", "fs_spl_db", "l_cal_db", "s_v_per_pa"))):
        seen = set()
        for i, e in enumerate(d[kind]):
            w = f"{kind}[{i}]"
            if not isinstance(e, dict):
                r.warn(w, "not an object: skipped")
                continue
            ch = e.get("channel")
            if not is_int(ch) or ch < 0:
                r.error(w, f"channel {ch!r} is not an integer from 0 written without a decimal point: "
                           f"{'read as ' + str(ch) if is_int(ch) else 'read as 0'}")
            elif ch in seen:
                r.warn(w, f"channel {ch} appears twice: the page's lookups use the first entry, the equaliser "
                          f"restored on Load the last")
            else:
                seen.add(ch)
            for k in keys:
                opt(r, w, e, k, "num")
            if "date" in e and e["date"] is not None and not isinstance(e["date"], str):
                r.warn(f"{w}.date", "not text or null: read as no date")
            if kind == "inputs" and isinstance(e.get("curve"), dict):
                check_curve(r, f"{w}.curve", e["curve"])


def check_curve(r, w, c):
    if c.get("source", "csv") not in ("loopback", "csv", "mic"):
        r.warn(f"{w}.source", "not loopback, csv or mic")
    if c.get("range_rule", "taper") not in ("taper", "hold"):
        r.warn(f"{w}.range_rule", "not taper or hold")
    opt(r, w, c, "boost_limit_db", "num")
    pts = c.get("points")
    if not isinstance(pts, list):
        r.warn(f"{w}.points", "missing or not a list: the curve has no points")
    else:
        kept = [p for p in pts if isinstance(p, list) and len(p) >= 2]
        if len(kept) != len(pts):
            r.warn(f"{w}.points", f"{len(pts) - len(kept)} points are not lists of two or more values: skipped")
        for j, p in enumerate(kept):
            if not all(is_num(x) for x in p[:3]):
                r.warn(f"{w}.points", f"point {p!r}: a value that is not a number is read as 0")
            if len(p) > 3:
                r.warn(f"{w}.points", f"point {p!r}: values after the third are dropped when the file is saved again")
        good = [[x if is_num(x) else 0.0 for x in p[:3]] for p in kept]
        if len(good) < 2:
            r.warn(f"{w}.points", "fewer than two points")
        f = [p[0] for p in good]
        if any(x <= 0 for x in f) or any(b <= a for a, b in zip(f, f[1:])):
            r.warn(f"{w}.points", "the frequencies are not positive and rising")
    sos = c.get("sos")
    if sos:
        if not isinstance(sos, list):
            r.warn(f"{w}.sos", "not a list")
        else:
            for j, row in enumerate(sos):
                if not (isinstance(row, list) and len(row) >= 6):
                    r.warn(f"{w}.sos[{j}]", "not a list of six values: skipped")
                elif not all(is_num(x) for x in row[:6]):
                    r.warn(f"{w}.sos[{j}]", "a value that is not a number is read as 0")
                elif abs(row[3] - 1.0) > 1e-12:
                    r.warn(f"{w}.sos[{j}]", "a0 is not 1 (the program writes normalised sections)")
            if len(sos) > 16:
                r.warn(f"{w}.sos", "more than the 16 sections the engine holds")
        opt(r, w, c, "max_error_db", "num")
        if not finite(c.get("fs")):
            r.warn(f"{w}.fs", "missing: the equaliser is designed again at the present rate")


# ---- running ----------------------------------------------------------------------------------------------------------
def check_obj(label, d):
    r = Report(label)
    fmt = d.get("format") if isinstance(d, dict) else None
    if fmt == SET_FORMAT:
        check_set(d, r)
    elif fmt == CAL_FORMAT:
        check_cal(d, r)
    else:
        r.error("format", f"neither '{SET_FORMAT}' nor '{CAL_FORMAT}'")
    r.show()
    return r


def defaults():
    out = []
    ex = HERE.parent.parent / "research_records" / "calibration_format"
    for p in (ex / "example_impedance_set.json", ex / "example_calibration.json"):
        out.append((p.relative_to(REPO).as_posix(), json.loads(p.read_text(encoding="utf-8"))))
    for ref in ("gateway/checks/data/impedance_service.json", "gateway/checks/data/files_traces.json"):
        data = json.loads((REPO / ref).read_text(encoding="utf-8"))
        found = []

        def walk(x, path):
            if isinstance(x, dict):
                if x.get("format") in (SET_FORMAT, CAL_FORMAT):
                    found.append((path, x))
                    return
                for k, v in x.items():
                    walk(v, f"{path}/{k}")
            elif isinstance(x, list):
                for i, v in enumerate(x):
                    walk(v, f"{path}[{i}]")
            elif isinstance(x, str) and x.lstrip().startswith("{") and ('"format"' in x):
                try:  # a file's text kept as a string in the reference data
                    walk(json.loads(x), path + " (text)")
                except ValueError:
                    pass
        walk(data, "")
        out += [(f"{ref}{p}", x) for p, x in found]
    return out


def self_test():
    """Broken copies of the two examples, each with the number of errors and warnings it must give."""
    ex = HERE.parent.parent / "research_records" / "calibration_format"
    s = json.loads((ex / "example_impedance_set.json").read_text(encoding="utf-8"))
    c = json.loads((ex / "example_calibration.json").read_text(encoding="utf-8"))
    cases = []

    def case(name, base, change, errors, warnings):
        d = json.loads(json.dumps(base))
        change(d)
        cases.append((name, d, errors, warnings))
    case("set: version 2", s, lambda d: d.update(version=2), 1, 0)
    case("set: no version", s, lambda d: d.pop("version"), 0, 1)
    case("set: another format", s, lambda d: d.update(format="x"), 1, 0)
    case("set: open's im one value short", s, lambda d: d["steps"]["open"]["im"].pop(), 1, 0)
    case("set: short's re missing", s, lambda d: d["steps"]["short"].pop("re"), 1, 0)
    case("set: a frequency as text", s, lambda d: d["steps"]["thru"]["f"].__setitem__(0, "20"), 0, 1)
    case("set: a frequency as words", s, lambda d: d["steps"]["thru"]["f"].__setitem__(0, "twenty"), 1, 0)
    case("set: mode wrong", s, lambda d: d["cfg"].update(mode="parallel"), 0, 1)
    case("set: load cleared (null)", s, lambda d: d["steps"].update(load=None), 0, 0)
    case("cal: another format", c, lambda d: d.update(format="scm-calibration-2"), 1, 0)
    case("cal: no inputs list", c, lambda d: d.pop("inputs"), 1, 0)
    case("set: version as text '2'", s, lambda d: d.update(version="2"), 1, 0)
    case("set: version 1.0", s, lambda d: d.update(version=1.0), 0, 1)
    case("set: a frequency as '20 ' (strtod stops at the space)", s,
         lambda d: d["steps"]["thru"]["f"].__setitem__(0, "20 "), 1, 0)
    case("cal: channel as text", c, lambda d: d["outputs"][0].update(channel="1"), 1, 0)
    case("cal: channel 1.0", c, lambda d: d["inputs"][1].update(channel=1.0), 1, 0)
    case("cal: a point with text", c, lambda d: d["inputs"][1]["curve"]["points"][0].__setitem__(1, "x"), 0, 1)
    case("cal: a point of one value", c, lambda d: d["inputs"][1]["curve"]["points"].append([30.0]), 0, 1)
    case("cal: channel twice", c, lambda d: d["inputs"][1].update(channel=0), 0, 1)
    case("cal: section with a0 = 2", c, lambda d: d["inputs"][1]["curve"]["sos"][0].__setitem__(3, 2.0), 0, 1)
    case("cal: range rule wrong", c, lambda d: d["inputs"][1]["curve"].update(range_rule="clip"), 0, 1)
    failed = 0
    for name, d, ne, nw in cases:
        buf = Report(name)
        (check_set if d.get("format") == SET_FORMAT or name.startswith("set") else check_cal)(d, buf)
        ok = (len(buf.errors), len(buf.warnings)) == (ne, nw)
        failed += not ok
        print(f"  {'ok  ' if ok else 'FAIL'} {name}: errors {len(buf.errors)} (expected {ne}), warnings "
              f"{len(buf.warnings)} (expected {nw})")
    print(f"\n{len(cases) - failed} of {len(cases)} self-test cases as expected")
    return 1 if failed else 0


def main():
    if sys.argv[1:] == ["--self-test"]:
        return self_test()
    files = sys.argv[1:]
    items = [(f, json.loads(Path(f).read_text(encoding="utf-8"))) for f in files] if files else defaults()
    print(f"Checking {len(items)} calibration files against calibration_file_format.md")
    reports = [check_obj(label, d) for label, d in items]
    bad = sum(1 for r in reports if r.errors)
    print(f"\n{len(reports) - bad} of {len(reports)} files without errors")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
