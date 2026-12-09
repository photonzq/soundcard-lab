"""Corrections to definition_bubbles.py after the first render: \\arg, wide equation rows split, spaces kept before the
text appended to an existing bubble."""
from pathlib import Path

P = Path(r"<repository root>/notes/framework/scripts_archive/frontend_edits/definition_bubbles.py")
s = P.read_text(encoding="utf-8")


def sub(a, b):
    global s
    assert s.count(a) == 1, (a[:80], s.count(a))
    s = s.replace(a, b)


# \arg is not known to the converter: an upright arg with a thin space
sub('''    """Prose with $...$ (inline) and $$...$$ (block) LaTeX, to HTML with MathML."""
''', '''    """Prose with $...$ (inline) and $$...$$ (block) LaTeX, to HTML with MathML."""
    text = text.replace("\\\\arg", "\\\\mathrm{arg}\\\\,")  # the converter does not know \\arg
''')
# rows split where the bubble is too narrow
sub(r'''$$\mathrm{RMS}_\mathrm{dBFS}=20\log_{10}\left(\sqrt{2}\,\mathrm{RMS}\right),\qquad
\mathrm{crest\ factor}=\frac{\max\left(|x_\mathrm{max}|,|x_\mathrm{min}|\right)}{\mathrm{RMS}}.$$''',
    r'''$$\mathrm{RMS}_\mathrm{dBFS}=20\log_{10}\left(\sqrt{2}\,\mathrm{RMS}\right),$$
$$\mathrm{crest\ factor}=\frac{\max\left(|x_\mathrm{max}|,|x_\mathrm{min}|\right)}{\mathrm{RMS}}.$$''')
sub(r'''$$\mathrm{THD}=\sqrt{\frac{\sum_n P_n}{P_1}},\quad \mathrm{THD{+}N}=\sqrt{\frac{P_\mathrm{band}-P_1}{P_1}},\quad
\mathrm{SINAD}=10\log_{10}\frac{P_1}{P_\mathrm{band}-P_1},\quad \mathrm{SNR}=10\log_{10}\frac{P_1}{P_\mathrm{noise}}.$$''',
    r'''$$\mathrm{THD}=\sqrt{\frac{\sum_n P_n}{P_1}},\qquad \mathrm{THD{+}N}=\sqrt{\frac{P_\mathrm{band}-P_1}{P_1}},$$
$$\mathrm{SINAD}=10\log_{10}\frac{P_1}{P_\mathrm{band}-P_1},\qquad \mathrm{SNR}=10\log_{10}\frac{P_1}{P_\mathrm{noise}}.$$''')
sub(r'''$$u[n]=\sqrt{2}\,x[n]\,e^{-i\theta[n]},\qquad Z=X+iY=\mathrm{LP}\{u\},\qquad R=|Z|,\qquad \theta_Z=\arg Z,$$''',
    r'''$$u[n]=\sqrt{2}\,x[n]\,e^{-i\theta[n]},\qquad Z=X+iY=\mathrm{LP}\{u\},$$
$$R=|Z|,\qquad \theta_Z=\arg Z,$$''')
sub(r'''$$C_s=-\frac{1}{\omega X_s},\quad L_s=\frac{X_s}{\omega},\quad R_p=\frac{1}{G_p},\quad C_p=\frac{B_p}{\omega},\quad
L_p=-\frac{1}{\omega B_p},\qquad Q=\frac{|X_s|}{R_s}=\frac{|B_p|}{G_p},\quad D=\frac{1}{Q}.$$''',
    r'''$$C_s=-\frac{1}{\omega X_s},\quad L_s=\frac{X_s}{\omega},\quad R_p=\frac{1}{G_p},\quad C_p=\frac{B_p}{\omega},\quad
L_p=-\frac{1}{\omega B_p},$$
$$Q=\frac{|X_s|}{R_s}=\frac{|B_p|}{G_p},\qquad D=\frac{1}{Q}.$$''')
# the text appended to an existing bubble starts after a space (math() trims the leading one)
sub("""'scope\\'s generator trigger. Measure it through a loopback cable, or through the room for acoustic tests.'
            + math(OFFSET_MORE) + '</span>')""",
    """'scope\\'s generator trigger. Measure it through a loopback cable, or through the room for acoustic tests. '
            + math(OFFSET_MORE) + '</span>')""")
sub('''FIXTURE_END[:-len("</span>")] + math(FIXTURE_MORE) + "</span>"''',
    '''FIXTURE_END[:-len("</span>")] + " " + math(FIXTURE_MORE) + "</span>"''')
sub('''     "is flagged &#x201C;coherence&#x201D;." + math(FLAGS_MORE) + "</div>"),''',
    '''     "is flagged &#x201C;coherence&#x201D;. " + math(FLAGS_MORE) + "</div>"),''')
P.write_text(s, encoding="utf-8", newline="\n")
print("done")
