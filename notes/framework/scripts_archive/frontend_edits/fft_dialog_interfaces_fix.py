# Corrects interfaces.md Section 8.7 (the FFT length and window dialog) after it was first written: the spectrogram's
# heading example at its real defaults (2048 points, Hann, 75 % overlap), the windows' names as the pages show them,
# the preview summary at the preview's default window, and the checks paragraph stating only what the two page checks
# test. Run from the repository's root.
import sys

p = "notes/framework/interfaces.md"
s = open(p, encoding="utf-8", newline="").read()
reps = [
    ("rectangular\n1.000, Hann 1.500, Blackman-Harris (4 terms) 2.004, Blackman-Harris (7 terms) 2.632, flat top 3.770",
     "Rectangular\n1.000, Hann 1.500, Blackman-Harris, 4 terms 2.004, Blackman-Harris, 7 terms 2.632, Flat top 3.770"),
    ("the spectrogram's\n(`sgram-info`) \"channel 1, 4096 points · bin 11.72 Hz · ENBW 23.44 Hz, a row every 42.7 ms, 10.0 s shown\";",
     "the spectrogram's\n(`sgram-info`), at its defaults of 2048 points, Hann and 75 % overlap, \"channel 1, 2048 points · bin 23.44 Hz · ENBW\n35.16 Hz, a row every 10.7 ms, 10.0 s shown\";"),
    ("preview summary (\"FFT 8192 points, Flat top, ENBW 22.09 Hz\")",
     "preview summary (\"FFT 8192 points, Blackman-Harris, 7 terms, ENBW 15.42 Hz\", at the preview's default window)"),
]
nl = "\r\n" if "\r\n" in s else "\n"  # the note keeps Windows line ends
reps = [(a.replace("\n", nl), b.replace("\n", nl)) for a, b in reps]
for a, b in reps:
    if s.count(a) != 1:
        sys.exit(f"not found once: {a[:70]!r}")
    s = s.replace(a, b)

start = s.index("**Checks.** `frontend/checks/page_logic_check.js`")
end = s.index(nl + nl + "## 9. Colours")
new_checks = """**Checks.** `frontend/checks/page_logic_check.js`, part "FFT length and window", at 48000 Hz: the buttons read the
length and the window, and the lines under them, the spectrum's heading and the folded box's summary give the bin and
the ENBW (5.859 Hz and 22.09 Hz for 8192 points with the flat top; 23.44 Hz and 35.16 Hz for the spectrogram's 2048
points with Hann); a length button opens the dialog, not as a modal one; the spectrum's table has nine rows, 1024 to
262144 points, and its 262144 row reads bin 0.1831 Hz, ENBW 0.6904 Hz, segment 5.46 s and a new frame every 2.73 s;
the basis line names the input's rate and the overlap; a clicked row sends the spectrum's settings with its length and
the button follows; the dialog's window list sends the window (65536 points with Hann: bin 0.7324 Hz, ENBW 1.099 Hz);
the spectrogram's button retargets the open dialog (seven rows, 256 to 16384, "New row every", the 2048 row current with
a row every 10.7 ms at 75 % overlap), and a clicked row sends the spectrogram's settings; Escape shuts the dialog. The
expected values are computed in the check from the formulas of Table 8.7, not taken from the page.
`frontend/checks/generator_page_check.js` does the same for the preview: the buttons and the line under them, the
preview's summary with the ENBW ("FFT 8192 points, Blackman-Harris, 7 terms, ENBW 15.42 Hz") and the spectrum's heading
with points, bin and ENBW; seven rows, 1024 to 65536, the 8192 row marked, the 65536 row at bin 0.7324 Hz, ENBW
1.928 Hz, segment 1.37 s and a new frame every 683 ms; the basis line with the output's rate and the fixed overlap; a
clicked row sends the preview's settings with 16384 points and the dialog stays open with the new row marked; the window
list sends Hann (bin 2.930 Hz, ENBW 4.395 Hz); Close shuts the dialog."""
s = s[:start] + new_checks.replace("\n", nl) + s[end:]
open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")
