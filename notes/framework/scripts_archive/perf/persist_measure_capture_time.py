"""frontend/tools/persist_measure.py: the traces counted per second of capture time from each picture's records and end_index, instead of the state messages' counts.

    python persist_measure_capture_time.py frontend/tools/persist_measure.py"""
import sys
from pathlib import Path
p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
old_counts = '''    c["published"] = res.published("persist")
    c["t"] = time.monotonic()
    return c
'''
new_counts = '''    c["published"] = res.published("persist")
    c["t"] = time.monotonic()
    # The newest picture's own counts, and the capture index after its latest trace (end_index): traces per second of
    # capture time, independent of when the page or this program happened to look.
    r = res.read("persist")
    if r is not None:
        inf = info_of(r)
        c["e"] = {"records": int(inf["records"]), "skipped": int(inf["skipped"]), "dropped": int(inf["dropped"]),
                  "end": int(r.end_index)}
    return c
'''
assert old_counts in s
s = s.replace(old_counts, new_counts)
old_row = '''            pa, pb = a["p"] or {}, b["p"] or {}
            row = {
                "case": name, "tone_hz": f_tone, "span_s": span, "persist": persist, "count": count,
                "colour": colour, "seconds": dt, "fs": fs,
                "traces_expected_per_s": expected,
                "traces_counted_per_s": (pb.get("records", 0) - pa.get("records", 0)) / dt,
                "skipped": pb.get("skipped", 0) - pa.get("skipped", 0),
                "dropped": pb.get("dropped", 0) - pa.get("dropped", 0),
                "skipped_total": pb.get("skipped", 0), "dropped_total": pb.get("dropped", 0),
'''
new_row = '''            ea, eb = a["e"], b["e"]
            capture_s = (eb["end"] - ea["end"]) / fs
            row = {
                "case": name, "tone_hz": f_tone, "span_s": span, "persist": persist, "count": count,
                "colour": colour, "seconds": dt, "fs": fs, "capture_seconds": capture_s,
                "traces_expected_per_s": expected,
                "traces_counted": eb["records"] - ea["records"],
                "traces_counted_per_s": (eb["records"] - ea["records"]) / capture_s,
                "skipped": eb["skipped"] - ea["skipped"],
                "dropped": eb["dropped"] - ea["dropped"],
                "skipped_total": eb["skipped"], "dropped_total": eb["dropped"],
'''
assert old_row in s
s = s.replace(old_row, new_row)
s = s.replace('''            print(f"{name}: {row['traces_counted_per_s']:.1f} traces/s counted, {expected:.1f} expected; "''',
              '''            print(f"{name}: {row['traces_counted']} traces in {capture_s:.3f} s of capture, "
                  f"{row['traces_counted_per_s']:.2f}/s counted, {expected:.2f} expected; "''')
p.write_text(s, encoding="utf-8")
print("ok")
