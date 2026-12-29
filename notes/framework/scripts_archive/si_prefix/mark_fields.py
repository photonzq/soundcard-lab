"""Puts the attribute data-si-prefix on the frequency and linear-level number fields of the pages' HTML
(framework_plan.md, Section 174, Table 400; interfaces.md, Section 9.17), right after the field's type="number", and
loads units.js on the Files page, before record.js, whose recorder trigger fields take the attribute in record.js.
Each field must be found exactly once and be a number field; a field that already has the attribute is left alone.
Line endings are kept as they are.

    python mark_fields.py <repository>"""
import re
import sys
from pathlib import Path

FIELDS = {  # page file: [(id, kind)], kind "f" a frequency in Hz (or Sa/s), "l" a level in FS, V or W
    "index.html": [("freq", "f"), ("src-freq", "f"), ("src-freq2", "f"), ("band-lo", "f"), ("band-hi", "f"),
                   ("m-flo", "f"), ("m-fhi", "f"),
                   ("tlevel", "l"), ("thyst", "l"), ("twlow", "l"), ("twhigh", "l"), ("src-value", "l")],
    "generator.html": [("t-freq", "f"), ("d-freq", "f"), ("d-freq2", "f"),
                       ("pv-level", "l"), ("d-offset", "l"), ("d-value", "l"), ("d-volts", "l"), ("t-volts", "l")],
    "fra.html": [("fra-low", "f"), ("fra-high", "f"), ("fra-trigger", "l")],
    "impedance.html": [("imp-low", "f"), ("imp-high", "f"), ("imp-spot-f", "f")],
    "sweeps.html": [("sw-fstart", "f"), ("sw-fstop", "f"), ("sw-stop-vrms", "l"), ("sw-stop-w", "l")],
    "lockin.html": [("li-freq", "f"), ("li-f-freq", "f"), ("li-pf", "f"), ("li-pbw", "f"), ("li-rate", "f"),
                    ("li-c-sp", "l"), ("li-c-min", "l"), ("li-c-max", "l"), ("li-pmin", "l")],
    "filters.html": [("f-highpass-corner", "f"), ("f-lowpass-corner", "f")],
    "calibration.html": [("cal-fcal", "f")],
    "waterfall.html": [("wf-xlo", "f"), ("wf-xhi", "f")],
    "zoomspectrum.html": [("zs-centre", "f")],
    "xy.html": [("xy-xlo", "l"), ("xy-xhi", "l"), ("xy-ylo", "l"), ("xy-yhi", "l")],
}


def main():
    web = Path(sys.argv[1]) / "frontend" / "web"
    total = 0
    for page, fields in FIELDS.items():
        path = web / page
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        for fid, _ in fields:
            tags = list(re.finditer(r'<input\b[^>]*\bid="' + re.escape(fid) + r'"[^>]*>', text))
            if len(tags) != 1:
                sys.exit(f"{page}: {fid} found {len(tags)} times")
            tag = tags[0].group(0)
            if 'type="number"' not in tag:
                sys.exit(f"{page}: {fid} is not a number field: {tag}")
            if "data-si-prefix" in tag:
                continue
            new = tag.replace('type="number"', 'type="number" data-si-prefix', 1)
            text = text[:tags[0].start()] + new + text[tags[0].end():]
            total += 1
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        print(f"{page}: {len(fields)} fields")
    files = web / "files.html"
    with open(files, encoding="utf-8", newline="") as f:
        text = f.read()
    if '<script src="/static/units.js"></script>' not in text:
        old = '<script src="/static/record.js"></script>'
        if text.count(old) != 1:
            sys.exit("files.html: record.js's script tag not found once")
        nl = "\r\n" if "\r\n" in text else "\n"
        text = text.replace(old, '<script src="/static/units.js"></script>' + nl + old)
        with open(files, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        print("files.html: units.js loaded before record.js")
    print(f"{total} attributes added, {sum(len(v) for v in FIELDS.values())} fields listed")


if __name__ == "__main__":
    main()
