"""A look by eye at the Impedance page's results bar (Representation and the tick Uncorrected) and the Sweep panel's
buttons (Save result CSV, Save ZMA, Snapshot, Clear), rendered by headless Microsoft Edge from the page's markup and
style sheets without the gateway (impedance_plan.md, Section 9.4). Writes bar_clear.png into the scratch folder given;
nothing into the repository.

Run:  python render_bar_clear.py <a scratch folder outside the repository>
"""
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEB = HERE.parents[3] / "frontend" / "web"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")


def main():
    scratch = Path(sys.argv[1]).resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    html = (WEB / "impedance.html").read_text(encoding="utf-8")
    a = html.index('<div class="fra-result-bar">')
    bar = html[a:html.index('<div id="imp-spot-panel"', a)]
    s = html.index("<h2>Sweep</h2>")
    sweep = html[s:html.index("</section>", s)].replace("disabled", "")  # the buttons as with a sweep shown
    base = WEB.as_uri() + "/"
    src = scratch / "bar_clear.html"
    src.write_text(f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="{base}style.css"><link rel="stylesheet" href="{base}impedance.css">
<style>body{{padding:8px}} .demo{{display:flex; gap:24px; align-items:flex-start}} .bar{{width:760px}}</style></head>
<body><main class="imp-main"><div class="demo"><aside><section class="panel">{sweep}</section></aside>
<section class="plots imp-plots bar">{bar}</section></div></main></body></html>""", encoding="utf-8")
    shot = scratch / "bar_clear.png"
    shot.unlink(missing_ok=True)
    subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={scratch / 'profile'}",
                    "--window-size=1180,360", "--force-device-scale-factor=1", f"--screenshot={shot}", src.as_uri()],
                   check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(20):
        if shot.exists():
            break
        time.sleep(0.5)
    if not shot.exists():
        raise SystemExit(f"Microsoft Edge at {EDGE} wrote no screenshot: check that it is installed there")
    print(shot)


if __name__ == "__main__":
    main()
