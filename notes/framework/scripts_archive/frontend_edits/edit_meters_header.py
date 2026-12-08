import pathlib
p = pathlib.Path(r"frontend\web\meters.html")
raw = p.read_bytes()
crlf = b"\r\n" in raw
t = raw.decode("utf-8").replace("\r\n", "\n")
old = """    <a href="/" target="scm-main" class="small">Scope and spectrum</a>
    <a href="/lockin" target="scm-lockin" class="small">Lock-in</a>
    <a href="/fra" target="scm-fra" class="small">FRA</a>
    <button type="button" class="stop-engine">Stop output</button>
    <span class="stop-message small" role="status"></span>
</header>"""
new = """    <nav class="page-links" aria-label="Pages">
        <a href="/" target="scm-main">Scope and spectrum</a>
        <a href="/generator" target="scm-generator">Generator</a>
        <a href="/lockin" target="scm-lockin">Lock-in</a>
        <a href="/fra" target="scm-fra">FRA</a>
        <a href="/meters" target="scm-meters">Meters</a>
        <a href="/files" target="scm-files">Files</a>
    </nav>
    <div class="header-end">
        <span id="hdr-output" class="small accent-text" role="status" hidden></span>
        <span id="hdr-clip-in" class="small status-error clip-badge" role="status" hidden>Input clipping</span>
        <span id="hdr-clip-out" class="small status-error clip-badge" role="status" hidden>Output clipping</span>
        <button type="button" class="stop-engine">Stop output</button>
        <span class="stop-message small" role="status"></span>
    </div>
</header>"""
assert t.count(old) == 1
t = t.replace(old, new)
old2 = '<script src="/static/stop.js"></script>'
assert t.count(old2) == 1
t = t.replace(old2, '<script src="/static/header.js"></script>')
if crlf:
    t = t.replace("\n", "\r\n")
p.write_bytes(t.encode("utf-8"))
print("ok, crlf =", crlf)
