"""One-off edit of frontend/checks/meters_live_check.py after its first live run with the meters' true peaks (plan
Section 155.11): the Save CSV table names the readings that the peak method changes "true ..." while the method is not
the samples' (gateway/src/files.cpp), and the oversampling method is the default, so the check's lookup of the row
'peak (FS)' failed with a KeyError. The check now reads the peak row under the name of the method in force (the state's
`meters_peaks`) and checks that name. Each old text must occur exactly once.

Argument: the path of meters_live_check.py (a copy of HEAD's, or the working file).
"""
import sys

EDITS = [
    ("""            try:
                for row, key, lvl in (("rms (FS)", "rms", False), ("peak (FS)", "peak", False),
                                      ("L_ZF (dB re a full-scale sine)", "zf", True)):
                    v = float(rows[row][0])""",
     """            # While the peaks are read between the samples (the state's meters_peaks other than "samples"; plan
            # Section 155.11) the CSV names the readings the method changes "true ...".
            true_peaks = page.state.get("meters_peaks", "samples") != "samples"
            peak_row = "true peak (FS)" if true_peaks else "peak (FS)"
            check_true(f"CSV: the peak's row named as the method in force asks ('{peak_row}')", peak_row in rows,
                       repr(page.state.get("meters_peaks")))
            try:
                for row, key, lvl in (("rms (FS)", "rms", False), (peak_row, "peak", False),
                                      ("L_ZF (dB re a full-scale sine)", "zf", True)):
                    v = float(rows[row][0])"""),
    ("                check_true(\"CSV: rows 'rms (FS)', 'peak (FS)' and 'L_ZF (dB re a full-scale sine)' "
     "readable\", False,\n                           repr(e))",
     """                check_true(f"CSV: rows 'rms (FS)', '{peak_row}' and 'L_ZF (dB re a full-scale sine)' readable",
                           False, repr(e))"""),
]


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for a, b in EDITS:
        if t.count(a) != 1:
            sys.exit(f"not once ({t.count(a)}): {a[:60]}")
        t = t.replace(a, b)
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("meters_live_check.py edited")


if __name__ == "__main__":
    main()
