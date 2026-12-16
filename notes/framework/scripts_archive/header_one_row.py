"""The shared header in one row, as the user asked (interfaces.md, Section 8.3): in the twelve pages with the header
(the ten pages, the X-Y window and the 3D waterfall window) the second row, div.header-line, is removed, and its
status line, clipping badges and Stop output reply move into row 1's div.header-end, in a span.header-msgs before the
output indicator: Stop output's reply first, then the badges, the status line last, next to where header.js puts the
acquisition summary and its Clear (after the span; the recording's indicator it puts after the reply) and settings.js
the gear (before the output indicator). Each file must hold the old block exactly once, or nothing is written; line
endings kept. Run with the repository's root as the argument."""
import sys
from pathlib import Path

OLD = """    <div class="header-end">
        <span id="hdr-output" class="output-icon output-none" role="status" title="Connecting to the gateway" aria-label="Connecting to the gateway">&#xE74F;</span>
        <button type="button" class="stop-engine">Stop output</button>
    </div>
    <div class="header-line">
        <span id="status" title="connecting to the gateway">connecting to the gateway</span>
        <span id="hdr-clip-in" class="small status-error clip-badge off" role="status">Input clipping</span>
        <span id="hdr-clip-out" class="small status-error clip-badge off" role="status">Output clipping</span>
        <span class="stop-message small" role="status"></span>
    </div>
"""

NEW = """    <div class="header-end">
        <span class="header-msgs">
            <span class="stop-message small" role="status"></span>
            <span id="hdr-clip-in" class="small status-error clip-badge off" role="status">Input clipping</span>
            <span id="hdr-clip-out" class="small status-error clip-badge off" role="status">Output clipping</span>
            <span id="status" title="connecting to the gateway">connecting to the gateway</span>
        </span>
        <span id="hdr-output" class="output-icon output-none" role="status" title="Connecting to the gateway" aria-label="Connecting to the gateway">&#xE74F;</span>
        <button type="button" class="stop-engine">Stop output</button>
    </div>
"""

PAGES = ["index.html", "generator.html", "lockin.html", "fra.html", "sweeps.html", "impedance.html", "meters.html",
         "files.html", "filters.html", "calibration.html", "xy.html", "waterfall.html"]


def main():
    web = Path(sys.argv[1]) / "frontend" / "web"
    out = {}
    for name in PAGES:
        raw = (web / name).read_bytes().decode("utf-8")
        crlf = raw.count("\r\n")
        if crlf and raw.count("\n") != crlf:
            sys.exit(f"{name}: mixed line endings; nothing written")
        text = raw.replace("\r\n", "\n")
        n = text.count(OLD)
        if n != 1:
            sys.exit(f"{name}: the old header block found {n} times, expected 1; nothing written")
        out[name] = (text.replace(OLD, NEW), crlf)
    for name, (text, crlf) in out.items():
        (web / name).write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
    print(f"{len(out)} pages: the header in one row")


if __name__ == "__main__":
    main()
