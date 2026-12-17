"""Figure 10 of impedance_plan.md (Section 8.3): the Impedance page's Fixture form with U2's type Mic and with Custom,
rendered by headless Microsoft Edge from the page's own markup and style sheets (style.css, impedance.css), without the
gateway; the Custom copy has the row's class custom, Custom selected and 60000 in the field, as the page sets them.
The render checks by eye that the Custom row keeps the height and place of the other, so that nothing below it moves.

Writes ../../figures/impedance_custom_type.png. Needs Microsoft Edge at its usual place and Pillow.
Run:  python render_type_row.py <a scratch folder outside the repository>
"""
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
WEB = HERE.parents[3] / "frontend" / "web"
FIG = HERE.parents[1] / "figures" / "impedance_custom_type.png"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")


def page():
    html = (WEB / "impedance.html").read_text(encoding="utf-8")
    start = html.index('<div class="form">', html.index('id="imp-fixture-help"'))
    end = html.index('<p id="imp-phantom"')
    block = html[start:end]
    custom = (block.replace('class="imp-type-row" id="imp-type-row"', 'class="imp-type-row custom" id="imp-type-row2"')
              .replace('<option value="custom"', '<option selected value="custom"')
              .replace('id="imp-input-ohm"', 'id="imp-input-ohm2" value="60000"'))
    base = WEB.as_uri() + "/"
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="{base}style.css"><link rel="stylesheet" href="{base}impedance.css">
<style>body{{padding:8px}} .demo{{display:flex; gap:24px}}</style></head><body>
<main class="imp-main"><div class="demo">
<aside><section class="panel"><h2>Fixture (Mic)</h2>{block}</section></aside>
<aside><section class="panel"><h2>Fixture (Custom)</h2>{custom}</section></aside>
</div></main></body></html>"""


def main():
    scratch = Path(sys.argv[1]).resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    src, shot = scratch / "type_row.html", scratch / "type_row.png"
    src.write_text(page(), encoding="utf-8")
    shot.unlink(missing_ok=True)
    subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={scratch / 'profile'}",
                    "--window-size=900,420", "--force-device-scale-factor=2", f"--screenshot={shot}", src.as_uri()],
                   check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(20):
        if shot.exists():
            break
        time.sleep(0.5)
    if not shot.exists():
        raise SystemExit(f"Microsoft Edge at {EDGE} wrote no screenshot: check that it is installed there")
    img = Image.open(shot)
    img.crop((20, 8, 1540, 428)).save(FIG)
    print(f"{FIG.name} written ({img.size[0]} x {img.size[1]} rendered, cropped to the two panels)")


if __name__ == "__main__":
    main()
