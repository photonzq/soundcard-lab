"""Writes the run times of pz_fit_candidates.py's record (../../research_records/pz_fit/pz_fit_candidates.txt) into
plan Section 111's text (section111.md): the last column of Table 275 (the fitters) and the time column of Table 277
(the climbs), so that the text and the record agree; the times vary from run to run, the other numbers do not (the
noise is seeded). Prints each cell it changes.

Run:  python timings_from_record.py
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECORD = HERE.parent.parent / "research_records" / "pz_fit" / "pz_fit_candidates.txt"
SECTION = HERE / "section111.md"

# the record's fitter names against the table's row labels (Table 275)
NAMES = {"levy": "Powers, single pass", "sk": "Powers, reweighted", "rfp": "Orthonormal, single pass",
         "rfp+nl": "Single pass + refinement", "rfp-sk": "Orthonormal, reweighted",
         "rfp-sk+nl": "Reweighted + refinement", "vf": "Vector fitting"}


def ms(x):
    return str(int(round(float(x))))


def main():
    rec = RECORD.read_text(encoding="utf-8").splitlines()
    sec = SECTION.read_text(encoding="utf-8").split("\n")
    times = {}
    for line in rec:
        m = re.match(r"^([A-E])\s+(\S+)\s+\d+/\d+\s+.*\s(\d+(?:\.\d+)?)$", line)
        if m and m.group(2) in NAMES:
            times[(m.group(1), NAMES[m.group(2)])] = ms(m.group(3))
    # Table 275's rows: "| A | Powers, single pass | ..." or "| | Powers, reweighted | ..." under the last response
    response = None
    in_table = False
    changed = 0
    for i, row in enumerate(sec):
        if row.startswith("*Table 275."):
            in_table = True
            continue
        if in_table and row.startswith("| Response | Fitter"):
            continue
        if in_table and row.startswith("|---"):
            continue
        if in_table and row.startswith("| "):
            cells = row.split("|")
            if cells[1].strip():
                response = cells[1].strip()
            key = (response, cells[2].strip())
            if key in times and cells[-2].strip() != times[key]:
                print(f"Table 275 {key}: {cells[-2].strip()} -> {times[key]}")
                cells[-2] = f" {times[key]} "
                sec[i] = "|".join(cells)
                changed += 1
            continue
        if in_table and row.strip() == "" and response is not None:
            in_table = False
    # Table 277: the climbs' times in the order of the record (Eq. 456 for A, B, C, E, then Eq. 457 for A, B, C)
    climb = [ms(m.group(1)) for line in rec for m in [re.search(r"fits, (\d+) ms;", line)] if m]
    rows = [i for i, row in enumerate(sec) if re.match(r"^\| (?:[A-E] \(\d+ / \d+\)|) ?\| Eq\. 45[67]", row)]
    order = []
    for i in rows:
        cells = sec[i].split("|")
        test = "456" if "Eq. 456" in cells[2] else "457"
        order.append((test, i))
    seq = [i for t, i in order if t == "456"] + [i for t, i in order if t == "457"]
    if len(seq) != len(climb):
        sys.exit(f"{len(seq)} climb rows in the text, {len(climb)} in the record")
    for i, t in zip(seq, climb):
        cells = sec[i].split("|")
        if cells[6].strip() != t:
            print(f"Table 277 row {cells[1].strip() or '(same)'} {cells[2].strip()}: {cells[6].strip()} -> {t}")
            cells[6] = f" {t} "
            sec[i] = "|".join(cells)
            changed += 1
    # the sentence of Section 111.3 that quotes the ranges: the reweighted orthonormal fit, and its refinement
    fit_ms = [int(times[(r, "Orthonormal, reweighted")]) for r in "ABCE" if (r, "Orthonormal, reweighted") in times]
    ref_ms = []
    for line in rec:
        m = re.match(r"^([A-E])\s+rfp-sk\+nl\s+\d+/\d+\s+.*\s(\d+(?:\.\d+)?)$", line)
        if m:
            ref_ms.append(int(ms(m.group(2))))
    text = "\n".join(sec)
    pattern = re.compile(r"The reweighted orthonormal fit takes \d+ to \d+ ms in Python, the largest for twenty poles at"
                         r"(\s+)800(\s+)points, and the refinement \d+ to \d+ ms after it\.")
    m = pattern.search(text)
    if not m:
        sys.exit("the sentence quoting the ranges was not found")
    new_sentence = (f"The reweighted orthonormal fit takes {min(fit_ms)} to {max(fit_ms)} ms in Python, the largest for "
                    f"twenty poles at{m.group(1)}800{m.group(2)}points, and the refinement {min(ref_ms)} to {max(ref_ms)} "
                    f"ms after it.")
    if m.group(0) != new_sentence:
        print(f"ranges: {min(fit_ms)} to {max(fit_ms)} ms and {min(ref_ms)} to {max(ref_ms)} ms")
        text = text[:m.start()] + new_sentence + text[m.end():]
        changed += 1
    SECTION.write_text(text, encoding="utf-8")
    print(f"{changed} cells changed")


if __name__ == "__main__":
    main()
