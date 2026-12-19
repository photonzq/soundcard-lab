"""One-off edit of the main page after the review of the cross-spectrum (framework_plan.md, Section 101): the line under
the cross-spectrum's lists names what the average is worth in independent FFT frames, which the engine's equivalent
count now gives with overlapping frames counted by their overlap; the Averaging and Cross-spectrum bubbles give that
count's formula with the overlap correlation in place of "overlapping frames are counted as independent"; and
page_logic_check.js checks the line's new wording.

Argument: the repository root.
"""
import os
import sys

ROOT = sys.argv[1]


def edit(rel, pairs):
    p = os.path.join(ROOT, rel)
    t = open(p, encoding="utf-8", newline="").read()
    crlf = "\r\n" in t
    t = t.replace("\r\n", "\n")
    for old, new in pairs:
        if t.count(old) != 1:
            sys.exit(f"{rel}: expected one of {old[:70]!r}, found {t.count(old)}")
        t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    open(p, "w", encoding="utf-8", newline="").write(t)
    print("edited", rel)


def m(body, display="inline"):
    return f'<math xmlns="http://www.w3.org/1998/Math/MathML" display="{display}"><mrow>{body}</mrow></math>'


MEQ = '<msub><mi>m</mi><mrow><mi mathvariant="normal">e</mi><mi mathvariant="normal">q</mi></mrow></msub>'
VM = "<msub><mi>v</mi><mi>m</mi></msub>"
VL = "<msub><mi>v</mi><mi>l</mi></msub>"
RHO = "<msub><mi>&#x003C1;</mi><mrow><mi>m</mi><mi>l</mi></mrow></msub>"
OC = '<mrow><mi mathvariant="normal">O</mi><mi mathvariant="normal">C</mi></mrow>'
TM = "<msub><mi>t</mi><mi>m</mi></msub>"
TL = "<msub><mi>t</mi><mi>l</mi></msub>"
W_N = '<mi>w</mi><mo stretchy="false">[</mo><mi>n</mi><mo stretchy="false">]</mo>'
W_NS = '<mi>w</mi><mo stretchy="false">[</mo><mi>n</mi><mo>&#x0002B;</mo><mi>s</mi><mo stretchy="false">]</mo>'
BLOCK = m(MEQ + "<mo>&#x0003D;</mo><mfrac><mrow><mn>1</mn></mrow><mrow><msub><mo>&#x02211;</mo><mi>m</mi></msub>"
          "<msub><mo>&#x02211;</mo><mi>l</mi></msub>" + VM + VL + RHO + "</mrow></mfrac><mo>&#x0002C;</mo>", "block")
RHO_DEF = m(RHO + "<mo>&#x0003D;</mo>" + OC + '<msup><mrow><mo stretchy="false">&#x00028;</mo>' + TL +
            "<mo>&#x02212;</mo>" + TM + '<mo stretchy="false">&#x00029;</mo></mrow><mn>2</mn></msup>')
OC_DEF = m(OC + '<mo stretchy="false">&#x00028;</mo><mi>s</mi><mo stretchy="false">&#x00029;</mo><mo>&#x0003D;</mo>'
           "<msub><mo>&#x02211;</mo><mi>n</mi></msub>" + W_N + '<mspace width="0.167em" />' + W_NS +
           "<mo>&#x0002F;</mo><msub><mo>&#x02211;</mo><mi>n</mi></msub>" + W_N.replace(
               '<mo stretchy="false">]</mo>', '<msup><mo stretchy="false">]</mo><mn>2</mn></msup>'))
OVERLAP_TEXT = (
    " being frame " + m("<mi>m</mi>") + "'s weight in the average now (the weights sum to 1), " + m(TM) +
    " its first sample and " + RHO_DEF + " how much frames " + m("<mi>m</mi>") + " and " +
    m("<mi>l</mi>") + " overlap, from the overlap correlation " + OC_DEF + " of frames " + m("<mi>s</mi>") +
    " samples apart, summed over the " + m("<mi>n</mi>") + " where both lie in the frame: 1 for a frame with itself and "
    "0 for frames that do not overlap. Without overlap ")

edit("frontend/web/index.html", [
    # the Averaging bubble
    ("The number of frames the average is worth, which sets how far the scatter of a noise floor falls, is "
     + m(MEQ + "<mo>&#x0003D;</mo><mfrac><mrow><mn>1</mn></mrow><mrow><msub><mo>&#x02211;</mo><mi>m</mi></msub>"
         "<msubsup><mi>v</mi><mi>m</mi><mn>2</mn></msubsup></mrow></mfrac><mo>&#x0002C;</mo>", "block")
     + " " + m(VM) + " being frame " + m("<mi>m</mi>") + "'s weight in the average now (the weights sum to 1): "
     + m(MEQ + "<mo>&#x0003D;</mo><mi>m</mi>") + " for a linear average of " + m("<mi>m</mi>")
     + " frames and for Peak hold, it tends to "
     + m("<mn>2</mn><msub><mi>N</mi><mi>a</mi></msub><mo>&#x02212;</mo><mn>1</mn>")
     + " for an exponential one, and it is 1 for None. Overlapping frames are counted as independent, which overstates "
     "it a little.",
     "The number of independent frames the average is worth, which sets how far the scatter of a noise floor falls, is "
     + BLOCK + " " + m(VM) + OVERLAP_TEXT
     + m(MEQ + "<mo>&#x0003D;</mo><mi>m</mi>") + " for a linear average of " + m("<mi>m</mi>")
     + " frames and for Peak hold, it tends to "
     + m("<mn>2</mn><msub><mi>N</mi><mi>a</mi></msub><mo>&#x02212;</mo><mn>1</mn>")
     + " for an exponential one, and it is 1 for None; overlap makes it less: 100 frames are worth 100 with HFT144D at "
     "50 % and 17.7 at 96.875 %, and 94.8 and 6.8 with Hann."),
    # the Cross-spectrum bubble
    (". Here " + m(MEQ + "<mo>&#x0003D;</mo><mn>1</mn><mo>&#x0002F;</mo><msub><mo>&#x02211;</mo><mi>m</mi></msub>"
                   "<msubsup><mi>v</mi><mi>m</mi><mn>2</mn></msubsup>")
     + " is the number of frames the average is worth, " + m(VM) + " being frame " + m("<mi>m</mi>")
     + "'s weight in it: " + m("<mi>m</mi>") + " for a linear average of " + m("<mi>m</mi>")
     + " frames or for Peak hold, tending to "
     + m("<mn>2</mn><msub><mi>N</mi><mi>a</mi></msub><mo>&#x02212;</mo><mn>1</mn>") + " for an exponential one of "
     + m("<msub><mi>N</mi><mi>a</mi></msub>")
     + " FFT frames, and 1 for None (latest FFT frame); overlapping frames are counted as independent.",
     ". Here " + m(MEQ) + " is the number of independent frames the average is worth, as Averaging's information "
     "gives it: without overlap " + m("<mi>m</mi>") + " for a linear average of " + m("<mi>m</mi>")
     + " frames or for Peak hold, tending to "
     + m("<mn>2</mn><msub><mi>N</mi><mi>a</mi></msub><mo>&#x02212;</mo><mn>1</mn>") + " for an exponential one of "
     + m("<msub><mi>N</mi><mi>a</mi></msub>")
     + " FFT frames, and 1 for None (latest FFT frame); with overlap less, as overlapping frames share their noise: "
     "100 frames of HFT144D at 96.875 % are worth 17.7, 6.2 dB rather than 10 dB."),
])

edit("frontend/web/app.js", [
    ("""    // The uncorrelated cross-spectrum falls as 1 / sqrt(mEq), 5 dB per tenfold more independent averages.
""", """    // The uncorrelated cross-spectrum falls as 1 / sqrt(mEq), 5 dB per tenfold more independent averages; the engine's
    // equivalent count counts overlapping frames by their overlap (framework_plan.md, Section 101).
"""),
    ("""        ci = `Noise the two channels do not share: about ${fnum(5 * Math.log10(mEq), 2, 1, false)} dB below one channel's ` +
             `own floor after ${fnum(mEq, 6, 0, false)} FFT frames.`;
""", """        ci = `Noise the two channels do not share: about ${fnum(5 * Math.log10(mEq), 2, 1, false)} dB below one channel's ` +
             `own floor; worth ${fnum(mEq, 6, 1, false)} independent frames.`;
"""),
    ("""        `below one channel's own floor after ${Math.round(mEq)} FFT frames.` : "";
""", """        `below one channel's own floor; the average is worth ${mEq.toFixed(1)} independent FFT frames.` : "";
"""),
])

edit("frontend/checks/page_logic_check.js", [
    ("""      elements["cross-info"].textContent === "Noise the two channels do not share: about 10.0 dB below one channel's own " +
      "floor after 100 FFT frames." && /<p id="cross-info" class="small value msg-line-2"/.test(html) ? 1 : 0, 1, 0);
""", """      elements["cross-info"].textContent === "Noise the two channels do not share: about 10.0 dB below one channel's own " +
      "floor; worth 100.0 independent frames." && /<p id="cross-info" class="small value msg-line-2"/
          .test(html) ? 1 : 0, 1, 0);
"""),
    ("""check("cross-spectrum: the readout uses the published equivalent count (1 = yes)",
      elements["cross-info"].textContent.includes("about 3.5 dB below") ? 1 : 0, 1, 0);
""", """check("cross-spectrum: the readout uses the published equivalent count (1 = yes)",
      elements["cross-info"].textContent.includes("about 3.5 dB below") ? 1 : 0, 1, 0);
check(`cross-spectrum: the line names what the average is worth ("${elements["cross-info"].title}"; 1 = yes)`,
      elements["cross-info"].title.endsWith("the average is worth 4.9 independent FFT frames.") ? 1 : 0, 1, 0);
"""),
])
