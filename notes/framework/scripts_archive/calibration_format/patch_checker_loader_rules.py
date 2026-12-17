"""The change to check_calibration_files.py after a second reading of the gateway's loaders (it was run once from this
folder and then removed; written back here as the record): numbers read as json.cpp's vnum reads them (numeric text and
booleans; the set's version so), text read as C's strtod reads it in a set's lists ("20 " is refused), a calibration
file's channel only from a JSON integer (1.0 reads as 0), a device's rate likewise, a curve point or an equaliser row
with a value that is not a number read as 0 rather than skipped, values after the third of a point dropped on Save, a
channel given twice named as the gateway uses it, and six more self-test cases. Each replacement must match once, so
the script stops on the changed file.

    python patch_checker_loader_rules.py   (from this folder)
"""
from pathlib import Path

p = Path(__file__).resolve().parent / "check_calibration_files.py"
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)


rep('''import json
import math
import sys''', '''import json
import math
import re
import sys''')

rep('''def finite(v):
    return is_num(v) and math.isfinite(v)
''', '''def finite(v):
    return is_num(v) and math.isfinite(v)


def is_int(v):
    """An integer as JSON writes it (1, not 1.0): what yyjson_get_int reads; any other value reads as 0."""
    return isinstance(v, int) and not isinstance(v, bool)


# a whole string as C's strtod reads it with nothing after it (float_list), decimal forms only
_STRTOD = re.compile(r"\\s*[-+]?((\\d+\\.?\\d*|\\.\\d+)([eE][-+]?\\d+)?|inf(inity)?|nan)", re.I)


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
''')

rep('''        elif isinstance(e, str):
            try:
                out.append(float(e))
                r.warn(where, f"{name}[{i}] is text, read as a number")
            except ValueError:
                r.error(where, f"{name}[{i}] is text that is not a number (the load stops here)")
                return None''', '''        elif isinstance(e, str):
            if _STRTOD.fullmatch(e):
                out.append(float(e))
                r.warn(where, f"{name}[{i}] is text, read as a number")
            else:
                r.error(where, f"{name}[{i}] is text that is not a number (the load stops here)")
                return None''')

rep('''    ver = d.get("version")
    if ver is None:
        r.warn("version", "missing: read as 0, accepted")
    elif not is_num(ver):
        r.warn("version", "not a number: read as 0, accepted")
    elif int(ver) > SET_VERSION:
        r.error("version", f"{ver} is newer than {SET_VERSION}: Import keeps the file, Load refuses it")''', '''    ver = d.get("version")
    if ver is None:
        r.warn("version", "missing: read as 0, accepted")
    elif int(vnum(ver, 0.0)) > SET_VERSION:  # py_int: toward zero
        r.error("version", f"{ver!r} is newer than {SET_VERSION}: Import keeps the file, Load refuses it")
    elif not is_int(ver):
        r.warn("version", f"{ver!r} is not the integer the program writes; read as {int(vnum(ver, 0.0))}")''')

rep('''            ch = e.get("channel")
            if not is_num(ch) or int(ch) != ch or ch < 0:
                r.error(w, "channel missing or not a whole number from 0: read as 0")
            elif ch in seen:
                r.warn(w, f"channel {ch} appears twice: the first entry is the one used")
            else:
                seen.add(ch)''', '''            ch = e.get("channel")
            if not is_int(ch) or ch < 0:
                r.error(w, f"channel {ch!r} is not an integer from 0 written without a decimal point: "
                           f"{'read as ' + str(ch) if is_int(ch) else 'read as 0'}")
            elif ch in seen:
                r.warn(w, f"channel {ch} appears twice: the page's lookups use the first entry, the equaliser "
                          f"restored on Load the last")
            else:
                seen.add(ch)''')

rep('''            elif isinstance(blk[side], dict):
                for k, kind in fields:
                    opt(r, f"{part}.{side}", blk[side], k, kind, allow_null=False)''', '''            elif isinstance(blk[side], dict):
                for k, kind in fields:
                    opt(r, f"{part}.{side}", blk[side], k, kind, allow_null=False)
                if part == "devices" and is_num(blk[side].get("rate")) and not is_int(blk[side]["rate"]):
                    r.warn(f"devices.{side}.rate", "not an integer: read as 0")''')

rep('''    else:
        good = [p for p in pts if isinstance(p, list) and len(p) >= 2 and all(is_num(x) for x in p[:3])]
        if len(good) != len(pts):
            r.warn(f"{w}.points", f"{len(pts) - len(good)} points are not [f, dB] or [f, dB, deg]: skipped")
        if len(good) < 2:
            r.warn(f"{w}.points", "fewer than two points")
        f = [p[0] for p in good]
        if any(x <= 0 for x in f) or any(b <= a for a, b in zip(f, f[1:])):
            r.warn(f"{w}.points", "the frequencies are not positive and rising")''', '''    else:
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
            r.warn(f"{w}.points", "the frequencies are not positive and rising")''')

rep('''            for j, row in enumerate(sos):
                if not (isinstance(row, list) and len(row) >= 6 and all(is_num(x) for x in row[:6])):
                    r.warn(f"{w}.sos[{j}]", "not six numbers: skipped")
                elif abs(row[3] - 1.0) > 1e-12:
                    r.warn(f"{w}.sos[{j}]", "a0 is not 1 (the program writes normalised sections)")''', '''            for j, row in enumerate(sos):
                if not (isinstance(row, list) and len(row) >= 6):
                    r.warn(f"{w}.sos[{j}]", "not a list of six values: skipped")
                elif not all(is_num(x) for x in row[:6]):
                    r.warn(f"{w}.sos[{j}]", "a value that is not a number is read as 0")
                elif abs(row[3] - 1.0) > 1e-12:
                    r.warn(f"{w}.sos[{j}]", "a0 is not 1 (the program writes normalised sections)")''')

rep('''    case("cal: channel as text", c, lambda d: d["outputs"][0].update(channel="1"), 1, 0)''', '''    case("set: version as text '2'", s, lambda d: d.update(version="2"), 1, 0)
    case("set: version 1.0", s, lambda d: d.update(version=1.0), 0, 1)
    case("set: a frequency as '20 ' (strtod stops at the space)", s,
         lambda d: d["steps"]["thru"]["f"].__setitem__(0, "20 "), 1, 0)
    case("cal: channel as text", c, lambda d: d["outputs"][0].update(channel="1"), 1, 0)
    case("cal: channel 1.0", c, lambda d: d["inputs"][1].update(channel=1.0), 1, 0)
    case("cal: a point with text", c, lambda d: d["inputs"][1]["curve"]["points"][0].__setitem__(1, "x"), 0, 1)
    case("cal: a point of one value", c, lambda d: d["inputs"][1]["curve"]["points"].append([30.0]), 0, 1)''')
p.write_text(s, encoding="utf-8")
print("patched")
