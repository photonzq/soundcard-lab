"""The J-test's references with links, and the protocol's clocks made plain: in jtest_protocol.md and in plan Section
48.3's list, [J1] gets the AES e-library's permalink (elib 6364, checked against the page's 2022 copy in the Internet
Archive: Convention 96, paper 3868, Dunn and Dennis; the page's DOI field is empty and Crossref finds none), [J2] Audio
Precision's PDF (August 1999; p. 9-14, "Special J-Test", read on the rendered page), [J3] and [J4] Stereophile's pages
(case-jitters-0, dated 1 January 2009, Figures 1 and 2 the J-Test's waveform and spectrum; jitterbuggin-2020-
measurements, posted 5 January 2020, Figures 1 to 6 the J-Test spectra). In jtest_protocol.md Section 3 gains a third
way to the converter (the pattern from another source) and a paragraph with Table 3: the test needs no loopback on one
interface, and the reading places the lines from the tone it measures; steps 1 and 3 say which devices to choose.
Each anchor must be found once; line ends are kept. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
NOTES = root / "notes" / "framework"

J1 = "https://www.aes.org/e-lib/browse.cfm?elib=6364"
J2 = "https://www.ap.com/fileadmin-ap/technical-library/APWINforSystemTwoUserManual20.pdf"
J3 = "https://www.stereophile.com/content/case-jitters-0"
J4 = "https://www.stereophile.com/content/jitterbuggin-2020-measurements"


def edit(path, pairs):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: anchor found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    path.write_bytes(s.encode("utf-8"))
    print(f"{path.name}: {len(pairs)} edits")


edit(NOTES / "jtest_protocol.md", [
    # the references
    ('Convention, Amsterdam, February 1994, preprint 3868.\n',
     f'Convention, Amsterdam, February 1994, preprint 3868, [AES E-Library]({J1}).\n'),
    ('[J2] Audio Precision, *System Two User\'s Manual for APWIN version 2*, 1999, Chapter 9, "Special J-Test", p. 9-14.\n',
     '[J2] Audio Precision, *System Two User\'s Manual for APWIN version 2*, August 1999, Chapter 9, "Special J-Test",\n'
     f'p. 9-14, [PDF]({J2}).\n'),
    ('[J3] J. Atkinson, "A Case of the Jitters", *Stereophile*, 1 January 2009, Figures 1 and 2.\n',
     f'[J3] J. Atkinson, "A Case of the Jitters", *Stereophile*, 1 January 2009, Figures 1 and 2, [web page]({J3}).\n'),
    ('[J4] J. Atkinson, "Jitterbuggin\' 2020 Measurements", *Stereophile*, 2020, Figures 1 to 6.\n',
     '[J4] J. Atkinson, "Jitterbuggin\' 2020 Measurements", *Stereophile*, posted 5 January 2020, Figures 1 to 6,\n'
     f'[web page]({J4}).\n'),
    # a third way to the converter
    ('Figure 1 shows the chain. The pattern can reach the converter under test in two ways:\n',
     'Figure 1 shows the chain for the first two of the three ways the pattern can reach the converter under test:\n'),
    ('  [J1]: the jitter the receiver takes from the link\'s transitions. The cable belongs to the test; its type and length\n'
     '  are part of the result.\n',
     '  [J1]: the jitter the receiver takes from the link\'s transitions. The cable belongs to the test; its type and length\n'
     '  are part of the result.\n'
     '- **(c) From another source.** A disc or file player plays the same pattern into the converter, and the program only\n'
     '  measures. The reading runs as before; its message asks for the pattern, since it cannot see where it comes from.\n'),
    # no loopback needed
    ('the same converter measured with another input, shows the input\'s share.\n\n## 4. The steps\n',
     'the same converter measured with another input, shows the input\'s share.\n'
     '\n'
     '**The test needs no loopback on one interface.** The engine opens its input and its output on separate devices (the\n'
     'Settings dialog\'s Input and Output lists), and the reading places the lines from the tone it measures: the line $k$\n'
     'at $k f_t/48$, with $f_t$ the centre of the tone\'s lobe, so the lines follow the clock the converter runs on, not the\n'
     'input\'s. A converter whose clock differs from the input\'s by a fraction $\\varepsilon$ moves the tone and every line by\n'
     '$\\varepsilon f$, and the reading moves with them. Its drift during an average blurs a line by the change of\n'
     '$\\varepsilon f$ over the average: a change of $10^{-6}$ at 12 kHz is $10^{-6} \\times 12\\,000 = 0.012$ Hz, against a\n'
     'bin of $48\\,000/65\\,536 = 0.73$ Hz. The loopback on one interface is the arrangement that shows the least, since its\n'
     'shared clock suppresses the clock\'s own jitter (Eq. 7). Table 3 sets the three arrangements side by side.\n'
     '\n'
     '*Table 3. What the J-test shows in each arrangement of the converter\'s and the input\'s clocks.*\n'
     '\n'
     '| Arrangement | The clocks | What the J-test shows |\n'
     '|---|---|---|\n'
     '| One interface, its own output looped to its own input (case a) | One clock for both | The jitter the converter adds on its own path; the shared clock\'s jitter is suppressed at the J-test\'s offsets (Eq. 7) |\n'
     '| An external converter fed from the interface\'s digital output, measured by the same interface (case b) | The converter follows the interface through the link | The jitter the converter\'s receiver adds, which the J-test was made to provoke; the slow wander it follows is suppressed (Eq. 7) |\n'
     '| A converter on a clock of its own: a USB converter as the output device (case a), or the pattern from another source (case c), measured by any input | Independent | The converter\'s jitter and the input\'s together; nothing is suppressed |\n'
     '\n'
     '## 4. The steps\n'),
    ('1. **Connect the converter** as in Figure 1, case (a) or (b), with its analog output to an input of the interface the\n'
     '   program measures with. For case (b), note the link (coaxial, optical or AES3) and the cable\'s length.\n',
     '1. **Connect the converter** in case (a), (b) or (c) (Section 3, Table 3), with its analog output to an input the\n'
     '   program measures with, on the same interface or another one. For case (b), note the link (coaxial, optical or AES3)\n'
     '   and the cable\'s length.\n'),
    ('3. **Open the output.** In the header\'s Settings dialog (the gear), set Output mode to Exclusive and Output rate to\n',
     '3. **Open the output.** In the header\'s Settings dialog (the gear), choose as Output the converter in case (a) or the\n'
     '   interface whose digital output feeds it in case (b); in case (c) the output is not used, so go on to step 5. Set\n'
     '   the Input to the device the converter\'s analog output reaches. Set Output mode to Exclusive and Output rate to\n'),
])

edit(NOTES / "framework_plan.md", [
    ('Systems", AES 96th Convention, Amsterdam, February 1994, preprint 3868. [J2] Audio Precision, *System Two User\'s\n'
     'Manual for APWIN version 2*, 1999, Chapter 9, "Special J-Test", p. 9-14 (the 2700 Series manual, 2004, pp. 114-115,\n'
     'reads the same). [J3] J. Atkinson, "A Case of the Jitters", *Stereophile*, 1 January 2009, and its Figures 1 and 2.\n'
     '[J4] J. Atkinson, "Jitterbuggin\' 2020 Measurements", *Stereophile*, 2020, Figures 1 to 6.\n',
     f'Systems", AES 96th Convention, Amsterdam, February 1994, preprint 3868, [AES E-Library]({J1}).\n'
     '[J2] Audio Precision, *System Two User\'s Manual for APWIN version 2*, August 1999, Chapter 9, "Special\n'
     f'J-Test", p. 9-14, [PDF]({J2}) (the 2700 Series manual, 2004, pp. 114-115, reads the same). [J3] J. Atkinson, "A\n'
     f'Case of the Jitters", *Stereophile*, 1 January 2009, and its Figures 1 and 2, [web page]({J3}). [J4] J. Atkinson,\n'
     f'"Jitterbuggin\' 2020 Measurements", *Stereophile*, posted 5 January 2020, Figures 1 to 6, [web page]({J4}).\n'),
])

readme = NOTES / "scripts_archive" / "README.md"
raw = readme.read_bytes().decode("utf-8")
if "jtest_reading/notes_jtest_links.py" in raw:
    sys.exit("README.md already holds the row")
eol = "\r\n" if "\r\n" in raw else "\n"
anchor = "| `jtest_reading/notes_jtest_marks.py` |"
i = raw.index(anchor)
j = raw.index(eol, i) + len(eol)
row = ("| `jtest_reading/notes_jtest_links.py` | The J-test references [J1] to [J4] with their links (the AES E-Library "
       "permalink; Audio Precision's PDF; Stereophile's pages), each checked against the source, in "
       "`jtest_protocol.md` and plan Section 48.3; in `jtest_protocol.md` case (c), the paragraph on needing no loopback "
       "on one interface with Table 3, and steps 1 and 3. Argument: the repository root. | Historical |" + eol)
readme.write_bytes((raw[:j] + row + raw[j:]).encode("utf-8"))
print("README.md: 1 row")
