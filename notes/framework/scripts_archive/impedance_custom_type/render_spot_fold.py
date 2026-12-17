"""A look by eye at the Impedance page's Spot reading heading with its fold button and its clear button, open and folded
(impedance_plan.md, Section 9.5), rendered by headless Microsoft Edge from the page's markup and style sheets without
the gateway; the open copy gets a few table rows so that the folded one shows what goes. Writes spot_fold.png into the
scratch folder given; nothing into the repository.

Run:  python render_spot_fold.py <a scratch folder outside the repository>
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
    a = html.index('<div id="imp-spot-panel"')
    b = html.index('<div class="panel plot">', a)
    panel = html[a:b].replace(" hidden>", ">", 1)
    rows = ("<tr><td></td><td class=\"num\">now</td><td class=\"num\">mean</td><td></td></tr>"
            "<tr><td>|Z|</td><td class=\"num\">100.02 Ω</td><td class=\"num\">100.01 Ω</td><td></td></tr>"
            "<tr><td>Phase</td><td class=\"num\">0.12°</td><td class=\"num\">0.11°</td><td></td></tr>")
    open_panel = panel.replace('<table id="imp-spot-table" class="imp-readout"></table>',
                               f'<table id="imp-spot-table" class="imp-readout">{rows}</table>')
    open_panel = open_panel.replace('<span id="imp-spot-info" class="small value shrink"></span>',
                                    '<span id="imp-spot-info" class="small value shrink">1.000 kHz, settled, mean over 30 s</span>')
    folded = (open_panel.replace('class="panel imp-spot"', 'class="panel imp-spot folded"')
              .replace('aria-expanded="true"', 'aria-expanded="false"').replace("&#x25BE;", "&#x25B8;"))
    base = WEB.as_uri() + "/"
    src = scratch / "spot_fold.html"
    src.write_text(f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="{base}style.css"><link rel="stylesheet" href="{base}impedance.css">
<style>body{{padding:8px; width:900px}} .imp-spot{{margin-bottom:12px}} canvas{{height:80px}}</style></head>
<body><section class="plots imp-plots">{open_panel}{folded}</section></body></html>""", encoding="utf-8")
    shot = scratch / "spot_fold.png"
    shot.unlink(missing_ok=True)
    subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={scratch / 'profile'}",
                    "--window-size=940,420", "--force-device-scale-factor=1", f"--screenshot={shot}", src.as_uri()],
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
