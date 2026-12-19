"""One-off edit of the Calibration page for plan Section 95.11, the averaged reading's standard error as decided:
calibration.html's Input reading and Inputs information texts, and calibration.js's reading title with ppmText.
Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    t = p.read_text(encoding="utf-8")
    crlf = "\r\n" in t
    t = t.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            sys.exit(f"{rel}: expected 1 of {old[:70]!r}, found {n}")
        t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    p.write_bytes(t.encode("utf-8"))
    print(rel, "edited")


M = '<math xmlns="http://www.w3.org/1998/Math/MathML" display="{d}"><mrow>{b}</mrow></math>'
def mi(b): return M.format(d="inline", b=b)
def mb(b): return M.format(d="block", b=b)

XBAR = '<mover><mi>x</mi><mo>&#x000AF;</mo></mover>'
XK = '<msub><mi>x</mi><mi>k</mi></msub>'
SE = mb('<mi>u</mi><mo>&#x0003D;</mo><mfrac><mrow><mi>s</mi></mrow><mrow><msqrt><mrow><mi>N</mi></mrow></msqrt>'
        '<mspace width="0.167em" />' + XBAR + '</mrow></mfrac><mo>&#x0002C;</mo><mspace width="1em" />'
        '<mi>s</mi><mo>&#x0003D;</mo><msqrt><mrow><mfrac><mrow><mn>1</mn></mrow><mrow><mi>N</mi><mo>&#x02212;</mo>'
        '<mn>1</mn></mrow></mfrac><munderover><mo>&#x02211;</mo><mrow><mi>k</mi><mo>&#x0003D;</mo><mn>1</mn></mrow>'
        '<mrow><mi>N</mi></mrow></munderover><msup><mrow><mo stretchy="false">&#x00028;</mo>' + XK
        + '<mo>&#x02212;</mo>' + XBAR + '<mo stretchy="false">&#x00029;</mo></mrow><mn>2</mn></msup></mrow></msqrt>'
        '<mo>&#x0002C;</mo>')

READ_END = (' dBFS. The seconds are those before the press, all taken at once from the engine\'s ring, so let the tone '
            'run steady for ')
edit("frontend/web/calibration.html", [
    (READ_END,
     ' dBFS. With two seconds or more, the reply and Reading\'s tooltip also give the standard error of that mean in '
     'ppm, ' + SE + ' ' + mi('<mi>s</mi>') + ' being the sample standard deviation of the ' + mi(XK) + ' (plan, '
     'Eq. 387): it counts what moves the level from one second to the next, the noise beside the tone, the gain\'s '
     'flicker and a source that wanders, and a precision of ' + mi('<msup><mn>10</mn><mrow><mo>&#x02212;</mo><mn>5'
                                                                   '</mn></mrow></msup>') +
     ' is 10 ppm. One second has no spread and gives none. The seconds are those before the press, all taken at once '
     'from the engine\'s ring, so let the tone run steady for '),
    (' and, for an average, the number of seconds; a reading in which a sample reached 0.999 of full scale says '
     'clipped.',
     ' and, for an average, the number of seconds and the standard error in ppm (Input reading); a reading in which a '
     'sample reached 0.999 of full scale says clipped.'),
])

edit("frontend/web/calibration.js", [
    ('                (r.averages > 1 ? `, the mean of ${r.averages} readings of 1 s` : "") : "-");',
     '                (r.averages > 1 ? `, the mean of ${r.averages} readings of 1 s` : "") +\n'
     '                (Number.isFinite(r.std_error) ? `, standard error ${ppmText(r.std_error)} ppm` : "") : "-");'),
    ('const AVG_KEY = "scm-ui:calibration:averages";\n',
     'const AVG_KEY = "scm-ui:calibration:averages";\n'
     '\n'
     '// A relative standard error in ppm as the gateway\'s reply gives it (calibration.cpp, ppm_text; plan Section\n'
     '// 95.11): two significant digits, whole ppm from 99.5 up, and "less than 0.001" below 0.001 ppm.\n'
     'function ppmText(u) {\n'
     '    const p = u * 1e6;\n'
     '    if (p < 0.001) return "less than 0.001";\n'
     '    if (p >= 99.5) return p.toFixed(0);\n'
     '    return String(Number(p.toPrecision(2)));\n'
     '}\n'),
])
