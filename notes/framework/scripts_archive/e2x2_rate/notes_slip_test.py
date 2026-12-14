"""Inserts plan Section 70 (section70.md beside this script) before the References, the slip test's paragraph in
frontend/README.md, and this change's rows in the archive's README. Each anchor must occur exactly once; the files' line
endings are kept. Argument: the repository root.

    python notes_slip_test.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent


def edit(path, pairs):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: anchor found {n} times: {old[:70]!r}")
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{path.name}: {len(pairs)} edits")


README_ANCHOR = "`frontend/checks/e2x2_gain_stability.py` records the gain and phase of such a loop with the lock-in for an hour"
README_NEW = """`frontend/checks/loopback_slip_test.py` counts how often an interface's output-to-input alignment slips
(framework_plan.md, Section 70): it opens the streams again and again in exclusive mode, plays a tone on the outputs
given while recording the inputs given, finds in each opening the lasting phase steps of whole frames, the runs of exact
zeros and the dips, and appends each opening to a results file under a condition label; `--summary` compares the
labels (share of openings that slipped with its 95 % interval, slip times and sizes, Fisher's exact test between each
pair). It plays sound on the outputs given and refuses to start while another engine runs:

```
python frontend/checks/loopback_slip_test.py --device E2x2 --rate 192000 --openings 30 --label "supply A"
python frontend/checks/loopback_slip_test.py --summary slip_results.jsonl
```

""" + README_ANCHOR

ROW_ANCHOR = "| `e2x2_rate/section69_5.md` | The text of plan Section 69.5, as inserted. | Plan |\n"
ROWS = ROW_ANCHOR + """| `e2x2_rate/notes_slip_test.py` | Inserts plan Section 70 (the slip test) from the file beside it, the test's paragraph in `frontend/README.md`, and these rows. The test itself is `frontend/checks/loopback_slip_test.py`. | Historical |
| `e2x2_rate/section70.md` | The text of plan Section 70, as inserted. | Plan |
"""


def main():
    plan = ROOT / "notes" / "framework" / "framework_plan.md"
    section = (HERE / "section70.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    edit(plan, [("\n## References\n", "\n" + section + "\n## References\n")])
    edit(ROOT / "frontend" / "README.md", [(README_ANCHOR, README_NEW)])
    edit(ROOT / "notes" / "framework" / "scripts_archive" / "README.md", [(ROW_ANCHOR, ROWS)])


if __name__ == "__main__":
    main()
