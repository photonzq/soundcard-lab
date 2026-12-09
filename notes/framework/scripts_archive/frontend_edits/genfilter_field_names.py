r"""The generator filter's refusal of a field that is no number names the field in words ("the frequency", not
"freq hz"), and genfilter_check.py allows the plots' six significant digits in the phase (0.01 degree above 1000
degrees). Keeps line endings. Usage: python genfilter_field_names.py <repository root>"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert t.count(old) == 1, (rel, old[:70])
        t = t.replace(old, new)
    p.write_bytes(t.replace("\n", nl).encode("utf-8"))
    print("edited", rel)


edit("frontend/scm_client/genfilter.py", [
    ("""def _num(block, key, name):
    try:
        v = float(block[key])
    except (TypeError, ValueError, KeyError):
        raise Refused(f"{name}: {key.replace('_', ' ')} is not a number")
    if not math.isfinite(v):
        raise Refused(f"{name}: {key.replace('_', ' ')} is not a number")
    return v
""", """FIELD_NAMES = {"order": "the order", "corner_hz": "the corner", "freq_hz": "the frequency", "q": "Q",
               "gain_db": "the gain", "bands_per_octave": "the bands per octave", "gain": "a band's gain",
               "f": "a point's frequency", "level": "a point's level", "taps": "the taps"}


def _num(block, key, name):
    try:
        v = float(block[key])
    except (TypeError, ValueError, KeyError):
        v = math.nan
    if not math.isfinite(v):
        raise Refused(f"{name}: {FIELD_NAMES.get(key, key)} is not a number")
    return v
"""),
])

edit("frontend/checks/genfilter_check.py", [
    ("""    check("  phase less the FIR's delay, against response() (largest wrapped difference, degrees)",
          float(np.degrees(np.max(np.abs(dphi)))), 0.0, 1e-3)
""", """    # six significant digits again: 0.001 degree from 100 degrees, 0.01 degree from 1000 degrees
    check("  phase less the FIR's delay, against response() (largest wrapped difference, degrees)",
          float(np.degrees(np.max(np.abs(dphi)))), 0.0, 1e-2)
"""),
    ("""        ("a field that is no number", [{"kind": "notch", "freq_hz": None, "q": 5.0}], fs, "block 1 (notch)"),
""", """        ("a field that is no number", [{"kind": "notch", "freq_hz": None, "q": 5.0}], fs,
         "block 1 (notch): the frequency is not a number"),
"""),
])
