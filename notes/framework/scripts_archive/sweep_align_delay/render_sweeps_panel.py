"""A look by eye at the Sweeps page's Sweep panel with the delay shared with the FRA page (framework_plan.md, Section
89.7): the panel from the page's markup and style sheets, rendered by headless Microsoft Edge without the gateway,
with no delay kept and with one kept (the line as sweeps.js writes it, x enabled), cropped to the two panels. Writes
sweeps_panel.png into the scratch folder given, and with a second argument copies it there (Figure 233 of the plan:
notes/framework/figures/framework_sweeps_align_panel.png).

Run:  python render_sweeps_panel.py <a scratch folder outside the repository> [<the PNG to write>]
"""
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEB = HERE.parents[3] / "frontend" / "web"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")


def panel(html, kept):
    a = html.index('<section class="panel">', html.index('<main class="sweeps-main'))
    p = html[a:html.index("</section>", a) + len("</section>")]
    p = p.replace(' disabled>', '>').replace(' disabled ', ' ')
    p = re.sub(r'(<(?:label|input|select)[^>]*data-range[^>]*?)(>)',
               lambda m: m.group(1) + (" hidden" if " hidden" not in m.group(1) else "") + m.group(2), p)
    p = p.replace('Waiting for the audio streams.', 'Speakers (USB audio) → Line in (USB audio), 48000 Hz')
    p = p.replace('<p id="sw-steps" class="small value"></p>',
                  '<p id="sw-steps" class="small value">31 levels × 1 frequency: 31 steps, about 26 s</p>')
    p = p.replace('id="sw-message" class="small" role="status" aria-live="polite"></p>',
                  'id="sw-message" class="small" role="status" aria-live="polite">Delay aligned.</p>')
    if kept:
        p = p.replace("No delay kept: a sweep without a reference input aligns first.",
                      "Delay kept: 107.026 ms (5137.25 frames), quality 0.987, 10:42:17")
    else:
        p = p.replace('<button id="sw-align-forget" type="button"', '<button id="sw-align-forget" type="button" disabled')
    return p


def main():
    scratch = Path(sys.argv[1]).resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    html = (WEB / "sweeps.html").read_text(encoding="utf-8")
    style = html[html.index("<style>"):html.index("</style>") + len("</style>")]
    base = WEB.as_uri() + "/"
    src = scratch / "sweeps_panel.html"
    src.write_text(f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="{base}style.css">{style}
<style>body{{padding:8px}} .demo{{display:flex; gap:24px; align-items:flex-start}}</style></head>
<body><main class="sweeps-main fra-main"><div class="demo"><aside>{panel(html, False)}</aside><aside>{panel(html, True)}</aside>
</div></main></body></html>""", encoding="utf-8")
    shot = scratch / "sweeps_panel.png"
    shot.unlink(missing_ok=True)
    subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={scratch / 'profile'}",
                    "--window-size=760,1000", "--force-device-scale-factor=1", f"--screenshot={shot}", src.as_uri()],
                   check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(20):
        if shot.exists():
            break
        time.sleep(0.5)
    if not shot.exists():
        raise SystemExit(f"Microsoft Edge at {EDGE} wrote no screenshot: check that it is installed there")
    if len(sys.argv) > 2:
        time.sleep(0.5)
        from PIL import Image  # the two panels, without the empty right of the window
        Image.open(shot).crop((0, 0, 680, 800)).save(sys.argv[2])
        print(sys.argv[2])
    print(shot)


if __name__ == "__main__":
    main()
