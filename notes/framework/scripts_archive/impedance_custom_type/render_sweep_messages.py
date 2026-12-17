"""A look by eye at the Impedance page's Sweep panel after its message lines stopped keeping room (impedance_plan.md,
Section 9.3): the panel's markup and style sheets rendered by headless Microsoft Edge three times, without the gateway:
idle (both lines hidden), measuring with no message, and measuring with a long refusal and the device's other settings
shown, each wrapping to its whole text. The script sets what impedance.js sets (the hidden attribute, the text, the
status class). Writes sweep_messages.png into the scratch folder given; nothing into the repository.

Run:  python render_sweep_messages.py <a scratch folder outside the repository>
"""
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEB = HERE.parents[3] / "frontend" / "web"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")


def panel(title, progress, message, differs):
    html = (WEB / "impedance.html").read_text(encoding="utf-8")
    start = html.index("<h2>Sweep</h2>")
    block = html[start:html.index("</section>", start)]
    block = block.replace('<p id="imp-progress-text" class="small msg-line"></p>',
                          f'<p id="imp-progress-text" class="small msg-line">{progress}</p>')
    if message:
        block = block.replace('<p id="imp-message" class="small imp-msg-grow" role="status" aria-live="polite" hidden></p>',
                              f'<p id="imp-message" class="small imp-msg-grow status-error" role="status">{message}</p>')
    if differs:
        block = block.replace('<p id="imp-device-differs" class="small status-warning imp-msg-grow" hidden></p>',
                              f'<p id="imp-device-differs" class="small status-warning imp-msg-grow">{differs}</p>')
    return f'<aside><section class="panel"><h2>{title}</h2>{block.replace("<h2>Sweep</h2>", "")}</section></aside>'


def main():
    scratch = Path(sys.argv[1]).resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    base = WEB.as_uri() + "/"
    long_msg = ("The sweep was refused: the FRA needs the input and the output open at one sample rate, and another page's "
                "measurement holds the engine until it ends.")
    differs = "The device's sweep was measured with other settings: the sample rate was 44100 Hz; U2's type was Line."
    body = "".join([panel("Idle", "", "", ""),
                    panel("Measuring", "Measuring the open: 16 of 31 steps.", "", ""),
                    panel("Measuring, with messages", "Measuring the open: 16 of 31 steps.", long_msg, differs)])
    src = scratch / "sweep_messages.html"
    src.write_text(f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="{base}style.css"><link rel="stylesheet" href="{base}impedance.css">
<style>body{{padding:8px}} .demo{{display:flex; gap:24px; align-items:flex-start}}</style></head><body>
<main class="imp-main"><div class="demo">{body}</div></main></body></html>""", encoding="utf-8")
    shot = scratch / "sweep_messages.png"
    shot.unlink(missing_ok=True)
    subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={scratch / 'profile'}",
                    "--window-size=1250,420", "--force-device-scale-factor=1", f"--screenshot={shot}", src.as_uri()],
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
