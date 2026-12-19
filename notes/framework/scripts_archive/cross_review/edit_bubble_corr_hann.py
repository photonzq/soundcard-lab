"""One-off edit of frontend/web/index.html for the user's case C of framework_plan.md, Section 101.3: the
Cross-spectrum information says that the correlation forms take frames of their own with the Hann window whatever the
Window list says, writes the phase transform without the division by c_w and says why, and names the plain form's
division where the edges are explained.

Argument: the repository root.
"""
import os
import sys

p = os.path.join(sys.argv[1], "frontend", "web", "index.html")
t = open(p, encoding="utf-8", newline="").read()
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")


def sub(old, new):
    global t
    if t.count(old) != 1:
        sys.exit(f"expected one of {old[:70]!r}, found {t.count(old)}")
    t = t.replace(old, new)


def m(body):
    return f'<math xmlns="http://www.w3.org/1998/Math/MathML" display="inline"><mrow>{body}</mrow></math>'


HANN = m('<mi>w</mi><mo stretchy="false">[</mo><mi>n</mi><mo stretchy="false">]</mo><mo>&#x0003D;</mo>'
         '<msup><mi>sin</mi><mn>2</mn></msup><mo stretchy="false">&#x00028;</mo><mi>&#x003C0;</mi><mi>n</mi>'
         '<mo>&#x0002F;</mo><mi>N</mi><mo stretchy="false">&#x00029;</mo>')

sub("from the same averaged products summed over all ",
    "from products of frames of their own, taken as the spectrum's are but with the Hann window " + HANN +
    " whatever the Window list says, so that a delay near the edge is found as well as one near 0, averaged as the "
    "spectrum's products and summed over all ")

PHAT_OLD = ('<mfrac><mrow><mfrac><mrow><mn>1</mn></mrow><mrow><mi>N</mi></mrow></mfrac><msub><mo>&#x02211;</mo><mi>k</mi>'
            '</msub><mfrac><mrow><msub><mi>G</mi><mi>k</mi></msub></mrow><mrow><mrow><mo stretchy="true" fence="true" '
            'form="prefix">&#x0007C;</mo><msub><mi>G</mi><mi>k</mi></msub><mo stretchy="true" fence="true" '
            'form="postfix">&#x0007C;</mo></mrow></mrow></mfrac><msup><mi>e</mi><mrow><mn>2</mn><mi>&#x003C0;</mi>'
            '<mi>i</mi><mi>k</mi><mi>&#x003C4;</mi><mo>&#x0002F;</mo><mi>N</mi></mrow></msup></mrow><mrow><msub><mi>c'
            '</mi><mi>w</mi></msub><mo stretchy="false">&#x00028;</mo><mi>&#x003C4;</mi><mo stretchy="false">&#x00029;'
            '</mo></mrow></mfrac>')
PHAT_NEW = ('<mfrac><mrow><mn>1</mn></mrow><mrow><mi>N</mi></mrow></mfrac><msub><mo>&#x02211;</mo><mi>k</mi></msub>'
            '<mfrac><mrow><msub><mi>G</mi><mi>k</mi></msub></mrow><mrow><mrow><mo stretchy="true" fence="true" '
            'form="prefix">&#x0007C;</mo><msub><mi>G</mi><mi>k</mi></msub><mo stretchy="true" fence="true" '
            'form="postfix">&#x0007C;</mo></mrow></mrow></mfrac><msup><mi>e</mi><mrow><mn>2</mn><mi>&#x003C0;</mi>'
            '<mi>i</mi><mi>k</mi><mi>&#x003C4;</mi><mo>&#x0002F;</mo><mi>N</mi></mrow></msup>')
sub(PHAT_OLD, PHAT_NEW)

sub("Its height depends on the band the channels share.",
    "It is not divided by " + m('<msub><mi>c</mi><mi>w</mi></msub><mo stretchy="false">&#x00028;</mo><mi>&#x003C4;'
                                '</mi><mo stretchy="false">&#x00029;</mo>') +
    ": a pure delay makes it 1 at its lag, whatever the lag, once the frames are many, and the division would only "
    "raise the noise at large lags. Its height depends on the band the channels share.")

sub("and the division restores the height but not the noise of the overlap lost",
    "and the plain form's division restores the height but not the noise of the overlap lost")

if crlf:
    t = t.replace("\n", "\r\n")
open(p, "w", encoding="utf-8", newline="").write(t)
print("index.html: the correlation's information for case C")
