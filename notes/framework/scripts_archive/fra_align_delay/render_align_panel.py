"""A look by eye at the FRA page's Measurement setup panel with Align delay (framework_plan.md, Section 89): the panel
from the page's markup and style sheets, rendered by headless Microsoft Edge without the gateway, twice: with no delay
kept, and with one kept (its line as fra.js writes it, and x enabled). Writes align_panel.png into the scratch folder
given, and with a second argument copies it there (Figure 232 of the plan: notes/framework/figures/
framework_fra_align_panel.png).

Run:  python render_align_panel.py <a scratch folder outside the repository> [<the PNG to write>]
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
    a = html.index('<section class="panel">', html.index('<main class="fra-main">'))
    p = html[a:html.index("</section>", a) + len("</section>")]
    # as with streams running and the stepped sine on one input: Run, Align delay and the setup enabled, the rows for
    # the impulse methods and for two inputs hidden as fra.js hides them
    p = p.replace(' disabled>', '>').replace(' disabled ', ' ')
    p = re.sub(r'(<(?:label|input|select|span)[^>]*data-fra-(?:impulse|pair)[^>]*?)(>)',
               lambda m: m.group(1) + (" hidden" if " hidden" not in m.group(1) else "") + m.group(2), p)
    p = p.replace('Waiting for the audio streams.', 'Speakers (USB audio) → Line in (USB audio) (shared raw), 48000 Hz')
    p = p.replace('id="fra-message" class="small" role="status" aria-live="polite"></p>',
                  'id="fra-message" class="small" role="status" aria-live="polite">Delay aligned.</p>')
    if kept:
        p = p.replace("No delay kept: the next stepped run aligns first.",
                      "Delay kept: 107.026 ms (5137.25 frames), quality 0.987, 10:42:17")
    else:
        p = p.replace('<button id="fra-align-forget" type="button"', '<button id="fra-align-forget" type="button" disabled')
    return p


def main():
    scratch = Path(sys.argv[1]).resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    html = (WEB / "fra.html").read_text(encoding="utf-8")
    base = WEB.as_uri() + "/"
    src = scratch / "align_panel.html"
    src.write_text(f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="{base}style.css"><link rel="stylesheet" href="{base}fra.css">
<style>body{{padding:8px}} .demo{{display:flex; gap:24px; align-items:flex-start}}</style></head>
<body><main class="fra-main"><div class="demo"><aside>{panel(html, False)}</aside><aside>{panel(html, True)}</aside>
</div></main></body></html>""", encoding="utf-8")
    shot = scratch / "align_panel.png"
    shot.unlink(missing_ok=True)
    subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={scratch / 'profile'}",
                    "--window-size=760,616", "--force-device-scale-factor=1", f"--screenshot={shot}", src.as_uri()],
                   check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(20):
        if shot.exists():
            break
        time.sleep(0.5)
    if not shot.exists():
        raise SystemExit(f"Microsoft Edge at {EDGE} wrote no screenshot: check that it is installed there")
    if len(sys.argv) > 2:
        time.sleep(0.5)
        from PIL import Image  # the two panels, without the empty right of the window (the page's narrow layout
        Image.open(shot).crop((0, 0, 680, 616)).save(sys.argv[2])  # starts below about 760 px, so the window is wider)
        print(sys.argv[2])
    print(shot)


if __name__ == "__main__":
    main()
