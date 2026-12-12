"""The FFT length and window chosen in a dialog (web/fftdialog.js) instead of two dropdown lists, on the main page's
spectrum and spectrogram and the Generator page's preview of the output: the lists stay in the page, hidden, as the
settings' store; two buttons open the dialog; a line under them gives the bin spacing and the noise bandwidth; the
dialog's markup (title with its information bubble, window list, table, Close) once per page; fftdialog.js loaded
before the page's script.

Argument: the repository root.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1]) / "frontend" / "web"

DIALOG = """<dialog id="fft-dialog" class="floating fft-dialog" aria-labelledby="fft-title">
    <h2><span id="fft-title">FFT length and window</span><button type="button" class="info" id="fft-about-i" data-info="fft-about" aria-label="Information">&#xE946;</button><span id="fft-about" class="info-pop" popover="manual">Each row is one FFT length N at the stream's sample rate fs. Bin: the spacing of the spectrum's points, fs/N. ENBW: the window's equivalent noise bandwidth, the width a noise density is read in, ENBW bins times fs/N; a longer length or a narrower window gives a smaller one. Segment: the stretch of signal one FFT takes, N/fs. New frame every: how often a new FFT frame comes with the overlap set, (1 - overlap) N/fs. A click on a row applies its length; the dialog stays open.</span></h2>
    <div class="form">
        <label for="fft-window">Window</label>
        <select id="fft-window"></select>
    </div>
    <p id="fft-basis" class="small"></p>
    <table class="counters fft-table" id="fft-table"></table>
    <div class="buttons dialog-buttons"><button id="fft-close" type="button">Close</button></div>
</dialog>
"""


def patch(rel, edits):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for old, new in edits:
        if s.count(old) != 1:
            sys.exit(f"{rel}: expected one match: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(f"{rel}: {len(edits)} edits")


patch("index.html", [
    # the spectrum: two buttons, the lists hidden, the resolution line
    ("""                <label for="nfft">FFT length</label>
                <select id="nfft">""",
     """                <label for="nfft-pick">FFT length</label>
                <button type="button" id="nfft-pick" class="fft-pick" aria-haspopup="dialog"></button>
                <label for="window-pick">Window</label>
                <button type="button" id="window-pick" class="fft-pick" aria-haspopup="dialog"></button>
                <p id="spec-res" class="small value fft-res"></p>
                <select id="nfft" hidden>"""),
    ("""                <label for="window">Window</label>
                <select id="window">
                    <option value="flattop" selected>Flat top</option>""",
     """                <select id="window" hidden>
                    <option value="flattop" selected>Flat top</option>"""),
    # the spectrogram
    ("""                <label for="sg-nfft">FFT length</label>
                <select id="sg-nfft">""",
     """                <label for="sg-nfft-pick">FFT length</label>
                <button type="button" id="sg-nfft-pick" class="fft-pick" aria-haspopup="dialog"></button>
                <label for="sg-window-pick">Window</label>
                <button type="button" id="sg-window-pick" class="fft-pick" aria-haspopup="dialog"></button>
                <p id="sg-res" class="small value fft-res"></p>
                <select id="sg-nfft" hidden>"""),
    ("""                <label for="sg-window">Window</label>
                <select id="sg-window">""",
     """                <select id="sg-window" hidden>"""),
    # the dialog, before the input controls' dialog; its script before the page's
    ("""<dialog id="ic-dialog" class="floating ic-dialog" aria-labelledby="ic-title">""",
     DIALOG + """<dialog id="ic-dialog" class="floating ic-dialog" aria-labelledby="ic-title">"""),
    ("""<script src="/static/units.js"></script>
<script src="/static/app.js"></script>""",
     """<script src="/static/units.js"></script>
<script src="/static/fftdialog.js"></script>
<script src="/static/app.js"></script>"""),
])

patch("generator.html", [
    ("""                    <label for="pv-nfft">FFT length</label>
                    <select id="pv-nfft">""",
     """                    <label for="pv-nfft-pick">FFT length</label>
                    <button type="button" id="pv-nfft-pick" class="fft-pick" aria-haspopup="dialog"></button>
                    <label for="pv-window-pick">Window</label>
                    <button type="button" id="pv-window-pick" class="fft-pick" aria-haspopup="dialog"></button>
                    <p id="pv-res" class="small value fft-res"></p>
                    <select id="pv-nfft" hidden>"""),
    ("""                    <label for="pv-window">Window</label>
                    <select id="pv-window">""",
     """                    <select id="pv-window" hidden>"""),
    ("""<script src="/static/units.js"></script>
<script src="/static/filterblocks.js"></script>""",
     """<script src="/static/units.js"></script>
<script src="/static/fftdialog.js"></script>
<script src="/static/filterblocks.js"></script>"""),
])

# the dialog's markup on the generator page: before its first dialog
gp = root / "generator.html"
g = gp.read_text(encoding="utf-8")
anchor = """<dialog id="src-dialog" class="floating" aria-labelledby="d-title">"""
if g.count(anchor) != 1:
    sys.exit("generator.html: dialog anchor")
gp.write_text(g.replace(anchor, DIALOG + anchor), encoding="utf-8", newline="")
print("generator.html: dialog added")

# the style: the buttons fill their cell, the line spans the form, the table's current row
css = root / "style.css"
c = css.read_text(encoding="utf-8")
anchor = """.dialog-buttons {"""
if c.count(anchor) != 1:
    sys.exit("style.css anchor")
c = c.replace(anchor, """/* The FFT length and window (fftdialog.js): the buttons fill their cell like the lists they replace, cut with an
   ellipsis; the resolution line spans the form and keeps its height when empty; the dialog's current row in the accent
   colour, every row a click target. */
button.fft-pick { width: 100%; text-align: left; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.form > .fft-res { grid-column: 1 / -1; margin: 0; min-height: 16px; white-space: nowrap; }
dialog.fft-dialog .form { grid-template-columns: auto 200px; }
table.fft-table th { text-align: right; padding: 0 8px 2px 0; font-weight: normal; }
table.fft-table tr[data-n] { cursor: pointer; }
table.fft-table tr.current td { color: var(--accent-dark2, #385C9E); font-weight: 600; }
table.fft-table button.fft-row { min-width: 72px; text-align: right; }

""" + anchor, 1)
css.write_text(c, encoding="utf-8", newline="")
print("style.css: FFT dialog rules")
