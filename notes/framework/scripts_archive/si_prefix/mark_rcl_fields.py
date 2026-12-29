"""Puts the attribute data-si-prefix on the resistance, capacitance and inductance number fields of the pages' HTML
(framework_plan.md, Section 174.7, Table 400; interfaces.md, Section 9.17), as the user asked after Section 174: the
attribute's value is the power of ten of the field's unit, empty for ohms, -12 for the Impedance page's C in pF and -9
for its L in nH (the gateway's c_pf and l_nh). Inserted right after the field's type="number"; each field must be found
exactly once and be a number field; a field that already has the attribute is left alone. Line endings are kept.

    python mark_rcl_fields.py <repository>"""
import re
import sys
from pathlib import Path

FIELDS = {  # page file: [(id, the attribute's value)]
    "impedance.html": [("imp-input-ohm", ""), ("imp-r-ohm", ""), ("imp-std-ohm", ""), ("imp-ts-re", ""),
                       ("imp-r-c", "-12"), ("imp-std-c", "-12"), ("imp-r-l", "-9"), ("imp-std-l", "-9")],
    "sweeps.html": [("sw-stop-load", ""), ("sw-load", "")],
}


def main():
    web = Path(sys.argv[1]) / "frontend" / "web"
    total = 0
    for page, fields in FIELDS.items():
        path = web / page
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        for fid, unit in fields:
            tags = list(re.finditer(r'<input\b[^>]*\bid="' + re.escape(fid) + r'"[^>]*>', text))
            if len(tags) != 1:
                sys.exit(f"{page}: {fid} found {len(tags)} times")
            tag = tags[0].group(0)
            if 'type="number"' not in tag:
                sys.exit(f"{page}: {fid} is not a number field: {tag}")
            if "data-si-prefix" in tag:
                continue
            attr = "data-si-prefix" if unit == "" else f'data-si-prefix="{unit}"'
            new = tag.replace('type="number"', f'type="number" {attr}', 1)
            text = text[:tags[0].start()] + new + text[tags[0].end():]
            total += 1
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        print(f"{page}: {len(fields)} fields")
    print(f"{total} attributes added")


if __name__ == "__main__":
    main()
