"""The Generator page's preview spectrum at 32768 points by default (the user's choice; 8192 before): the gateway's
default state (gateway/src/state_defaults.inc) and its fallbacks (gateway/src/preview.cpp), the page's list and its
axis before the first frame (frontend/web/generator.html, generator.js), the frontend README and interfaces.md. Run from
the repository's root; each passage must be found exactly once."""
from pathlib import Path


def edit(path, pairs):
    p = Path(path)
    t = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert t.count(old) == 1, (path, old[:90])
        t = t.replace(old, new)
    p.write_text(t, encoding="utf-8")


edit("gateway/src/state_defaults.inc", [
    ('"gen_ref":"tone","level":0.0,"nfft":8192,', '"gen_ref":"tone","level":0.0,"nfft":32768,'),
])
edit("gateway/src/preview.cpp", [
    ('    p.nfft = jnum(c, "nfft", 8192);', '    p.nfft = jnum(c, "nfft", 32768);'),
    ('        const double v = mnum(m, "nfft", jnum(c, "nfft", 8192));',
     '        const double v = mnum(m, "nfft", jnum(c, "nfft", 32768));'),
])
edit("frontend/web/generator.html", [
    ('                        <option value="8192" selected>8192</option>\n'
     '                        <option value="16384">16384</option>\n'
     '                        <option value="32768">32768</option>',
     '                        <option value="8192">8192</option>\n'
     '                        <option value="16384">16384</option>\n'
     '                        <option value="32768" selected>32768</option>'),
])
edit("frontend/web/generator.js", [
    ('const ax = freqAxisOf($("pv-xaxis").value === "log", rate, specFrame ? specFrame.dx : rate / 8192, lo, hi);',
     '// before the first frame, the bin of the length chosen\n'
     '    const ax = freqAxisOf($("pv-xaxis").value === "log", rate,\n'
     '                          specFrame ? specFrame.dx : rate / (parseInt($("pv-nfft").value, 10) || 32768), lo, hi);'),
])
edit("frontend/README.md", [
    ("rising edge on an output, or free running), the vertical range, the FFT length, the window, the averaging and the",
     "rising edge on an output, or free running), the vertical range, the FFT length (32768 points at first), the window,\n"
     "  the averaging and the"),
])
edit("notes/framework/interfaces.md", [
    ("nfft` (a power of two from 256 to 65536), `window` (as for the spectrum, and `blackmanharris7`)",
     "nfft` (a power of two from 256 to 65536; 32768 at first, the user's choice, 8192 before), `window` (as for the "
     "spectrum, and `blackmanharris7`)"),
])
print("ok")
