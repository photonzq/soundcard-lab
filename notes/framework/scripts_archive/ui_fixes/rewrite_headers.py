"""Rewrites the shared header of the ten pages into two rows (ui_audit.md, the user's decision 2; SHR-1):
row 1 the title, the links, the output icon and Stop output; row 2 (div.header-line) the status, both clipping badges
(class "off" instead of the hidden attribute) and the Stop reply. Keeps each file's line endings. Prints what it did
per page and stops without writing if a page does not have the expected header.

    python rewrite_headers.py WEB_DIR"""
import re
import sys
from pathlib import Path

PAGES = ["index", "generator", "lockin", "fra", "sweeps", "impedance", "meters", "files", "filters", "calibration"]

HEADER = re.compile(
    r'<header(?: class="fra-header")?>\n'
    r'(?P<h1>    <h1>[^<]*</h1>\n)'
    r'    <span id="status" class="status-error">connecting to the gateway</span>\n'
    r'(?P<nav>    <nav class="page-links" aria-label="Pages">\n(?:        <a [^\n]*</a>\n){10}    </nav>\n)'
    r'    <div class="header-end">\n'
    r'        <span id="hdr-clip-in" class="small status-error clip-badge" role="status" hidden>Input clipping</span>\n'
    r'        <span id="hdr-clip-out" class="small status-error clip-badge" role="status" hidden>Output clipping</span>\n'
    r'        <span id="hdr-output" class="output-icon output-none" role="status" title="No connection to the gateway"'
    r' aria-label="No connection to the gateway">&#xE74F;</span>\n'
    r'        <button type="button" class="stop-engine">Stop output</button>\n'
    r'        <span class="stop-message small" role="status"></span>\n'
    r'    </div>\n'
    r'</header>\n')

NEW_END = (
    '    <div class="header-end">\n'
    '        <span id="hdr-output" class="output-icon output-none" role="status" title="Connecting to the gateway"'
    ' aria-label="Connecting to the gateway">&#xE74F;</span>\n'
    '        <button type="button" class="stop-engine">Stop output</button>\n'
    '    </div>\n'
    '    <div class="header-line">\n'
    '        <span id="status" class="status-error" title="connecting to the gateway">connecting to the gateway</span>\n'
    '        <span id="hdr-clip-in" class="small status-error clip-badge off" role="status">Input clipping</span>\n'
    '        <span id="hdr-clip-out" class="small status-error clip-badge off" role="status">Output clipping</span>\n'
    '        <span class="stop-message small" role="status"></span>\n'
    '    </div>\n'
    '</header>\n')


def main():
    web = Path(sys.argv[1])
    done = {}
    for name in PAGES:
        p = web / f"{name}.html"
        raw = p.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        found = HEADER.findall(text)
        if len(list(HEADER.finditer(text))) != 1:
            print(f"{p.name}: expected header not found exactly once; nothing written")
            return 1
        new = HEADER.sub(lambda m: "<header>\n" + m["h1"] + m["nav"] + NEW_END, text, count=1)
        done[p] = new.replace("\n", "\r\n") if crlf else new
        print(f"{p.name}: header rewritten ({'CRLF' if crlf else 'LF'})")
    for p, new in done.items():
        p.write_bytes(new.encode("utf-8"))
    print(f"{len(done)} pages written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
