"""One-off edit of frontend/web/calibration.html for plan Section 95: the Amplitude (V pp) columns, the Input
reading panel and the information texts. Argument: the path of calibration.html.
"""
import sys

path = sys.argv[1]
t = open(path, encoding="utf-8", newline="").read()
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")


def sub(old, new, count=1):
    global t
    n = t.count(old)
    if n != count:
        sys.exit(f"expected {count} of {old[:70]!r}, found {n}")
    t = t.replace(old, new)


M = '<math xmlns="http://www.w3.org/1998/Math/MathML" display="{d}"><mrow>{b}</mrow></math>'
def mi(b): return M.format(d="inline", b=b)
def mb(b): return M.format(d="block", b=b)

VPP_SYM = '<msub><mi>V</mi><mrow><mi mathvariant="normal">p</mi><mi mathvariant="normal">p</mi></mrow></msub>'
VPP_EQ = mi(VPP_SYM + '<mo>&#x0003D;</mo><mn>2</mn><msqrt><mrow><mn>2</mn></mrow></msqrt><mspace width="0.167em" /><mi>V</mi>')
XBAR = '<mover><mi>x</mi><mo>&#x000AF;</mo></mover>'
XK = '<msub><mi>x</mi><mi>k</mi></msub>'
MEAN = mb(XBAR + '<mo>&#x0003D;</mo><mfrac><mrow><mn>1</mn></mrow><mrow><mi>N</mi></mrow></mfrac>'
          '<munderover><mo>&#x02211;</mo><mrow><mi>k</mi><mo>&#x0003D;</mo><mn>1</mn></mrow><mrow><mi>N</mi></mrow></munderover>'
          + XK + '<mo>&#x0002C;</mo>')
LEVEL = mi('<mn>20</mn><msub><mi>log</mi><mrow><mn>10</mn></mrow></msub><mo stretchy="false">&#x00028;</mo>'
           '<msqrt><mrow><mn>2</mn></mrow></msqrt><mspace width="0.167em" />' + XBAR + '<mo stretchy="false">&#x00029;</mo>')

# 1. The headers: Amplitude (V pp) right of DMM (V rms).
sub('<th>Tone (dBFS peak)</th><th></th><th>DMM (V rms)</th><th></th>',
    '<th>Tone (dBFS peak)</th><th></th><th>DMM (V rms)</th><th>Amplitude (V pp)</th><th></th>')
sub('<th>Reading</th><th>DMM (V rms)</th><th></th>',
    '<th>Reading</th><th>DMM (V rms)</th><th>Amplitude (V pp)</th><th></th>')

# 2. The Outputs' text.
sub(' with the DMM at the output\'s connector, type it under DMM (V rms) and press Set K. ',
    ' with the DMM at the output\'s connector, type it under DMM (V rms) and press Set K. Or type the tone\'s '
    'peak-to-peak voltage ' + mi(VPP_SYM) + ' under Amplitude (V pp), as an oscilloscope gives it: each of the two '
    'fields fills the other as you type, ' + VPP_EQ + ' for a sine (plan, Eq. 359), and Set K takes the one typed '
    'last. ')

# 3. The Inputs' text: the averages and the V pp field.
X_RMS_END = ('<mo>&#x0002F;</mo><msqrt><mrow><mn>2</mn></mrow></msqrt></mrow></math>. Measure the same tone with the '
             'DMM across the input')
sub(X_RMS_END, X_RMS_END.replace('. Measure the same tone with the DMM across the input',
    '. With Averages (s) above 1 under Input reading, it reads each of the newest seconds so and takes the mean of '
    'their rms values (plan, Eq. 356). Measure the same tone with the DMM across the input'))
sub('</mrow></math> in V/FS, under Factor. Reading shows ',
    '</mrow></math> in V/FS, under Factor. Or type its peak-to-peak voltage ' + mi(VPP_SYM) + ' under Amplitude '
    '(V pp), as a signal generator sets it: each of the two fields fills the other as you type, ' + VPP_EQ + ' for a '
    'sine (plan, Eq. 359), and Set K takes the one typed last. A generator\'s setting holds at the load it is set '
    'for: one with a 50 &#x003A9; source set for a 50 &#x003A9; load gives about twice its setting into an input of high '
    'impedance, so the DMM\'s reading is the surer value. Reading shows ')
sub('; a reading in which a sample reached 0.999 of full scale says clipped.',
    ' and, for an average, the number of seconds; a reading in which a sample reached 0.999 of full scale says '
    'clipped.')

# 4. The Input reading panel under the calibration file's.
READ_PANEL = (
    '        <section class="panel">\n'
    '            <h2>Input reading<button type="button" class="info" id="cal-read-about-i" data-info="cal-read-about" '
    'aria-label="Information">&#xE946;</button><span id="cal-read-about" class="info-pop info-math" popover="manual">'
    'Read in the Inputs table takes the newest ' + mi('<mi>N</mi>') + ' seconds of the input, '
    + mi('<mi>N</mi>') + ' typed under Averages (s), 1 to 10. It reads each second ' + mi('<mi>k</mi>')
    + ' as one reading, the tone\'s rms ' + mi(XK) + ' in FS, and gives their mean ' + MEAN
    + ' as a DMM\'s statistics average its readings in volts (plan, Eq. 356); Reading then shows ' + LEVEL
    + ' dBFS. The seconds are those before the press, all taken at once from the engine\'s ring, so let the tone '
    'run steady for ' + mi('<mi>N</mi>') + ' seconds before Read. 10 s is the most the ring always holds, and a longer '
    'average would hardly help: the gain\'s own flicker sets a floor of about 1 ppm from 1 to 10 s, and beyond 10 s '
    'the gain wanders (plan, Section 95). The browser keeps the setting.</span></h2>\n'
    '            <div class="form">\n'
    '                <label for="cal-avg">Averages (s)</label>\n'
    '                <input id="cal-avg" type="number" min="1" max="10" step="1" value="1">\n'
    '            </div>\n'
    '        </section>\n')
sub('''            <p id="cal-file-msg" class="small msg-line-2" role="status"></p>
        </section>
''', '''            <p id="cal-file-msg" class="small msg-line-2" role="status"></p>
        </section>
''' + READ_PANEL)

if crlf:
    t = t.replace("\n", "\r\n")
open(path, "w", encoding="utf-8", newline="").write(t)
print("calibration.html edited")
