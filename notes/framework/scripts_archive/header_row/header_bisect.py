"""Runs header_row_render_check.py on the frontend as committed at the given commits, cut down to the main page at a
width of 1280 px (HB_WIDTH sets another), and prints for each commit whether the summary is cut with a status
message, with the header's boxes (framework_plan.md, Section 68.6).
Usage: header_bisect.py REPO WORKDIR COMMIT ...
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

PY = sys.executable
repo, work = Path(sys.argv[1]), Path(sys.argv[2])
for commit in sys.argv[3:]:
    d = work / commit
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    tar = subprocess.run(["git", "--no-optional-locks", "-C", str(repo), "archive", commit, "frontend"],
                         capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(d)], input=tar, check=True)
    src = d / "frontend/checks/header_row_render_check.py"
    t = src.read_text(encoding="utf-8")
    t = re.sub(r"PAGES = \[[^\]]*\]", 'PAGES = ["/"]', t, count=1, flags=re.S)
    t = t.replace("for width in (1600, 1440, 1280):", f"for width in ({os.environ.get('HB_WIDTH', '1280')},):")
    # the summary's text width and Clear's width besides
    t = t.replace("statusText: textWidth,",
                  "statusText: textWidth, summaryText: (() => { const h = q('#hdr-health'); if (!h) return 0; "
                  "const r = document.createRange(); r.selectNodeContents(h); return r.getBoundingClientRect().width; "
                  "})(), clearW: box(q('#hdr-health-clear')) ? box(q('#hdr-health-clear'))[2] - "
                  "box(q('#hdr-health-clear'))[0] : null,")
    # after the summary's check with a status message, the measurements themselves
    anchor = '    check(f"{tag}: with a status message the summary\'s text is not cut", b["summaryCut"] is False,\n'
    if anchor not in t:
        print(commit, "anchor not found")
        continue
    t = t.replace(anchor, '    print("MEASURE", json.dumps({"quiet": a, "status": b}))\n' + anchor)
    (d / "frontend/checks/header_quick.py").write_text(t, encoding="utf-8")
    r = subprocess.run([PY, "-X", "utf8", "frontend/checks/header_quick.py"], cwd=d, capture_output=True, text=True,
                       encoding="utf-8", timeout=600)
    out = r.stdout + r.stderr
    cut = [ln for ln in out.splitlines() if "summary's text is not cut" in ln]
    m = [ln for ln in out.splitlines() if ln.startswith("MEASURE ")]
    print("==", commit, cut[0].strip() if cut else "no such line", flush=True)
    if m:
        v = json.loads(m[0][8:])
        for k in ("quiet", "status"):
            s = v[k]
            w = lambda b: round(b[2] - b[0], 1) if b else None  # noqa: E731
            print(f"   {k}: links end {s['lastLink'][2] if s['lastLink'] else None}, msgs {w(s['msgs'])} px, "
                  f"status text {round(s['statusText'], 1)} px, summary {w(s['summary'])} px (cut {s['summaryCut']}), "
                  f"summary left {s['summary'][0] if s['summary'] else None}, gear {w(s['gear'])}, "
                  f"output {w(s['output'])}, stop {w(s['stop'])}, header right {s['header'][2]}, "
                  f"summary text {round(s.get('summaryText', 0), 1)} px, clear {s.get('clearW')}")
    else:
        print(out[-1500:])
    shutil.rmtree(d, ignore_errors=True)
