"""Append this folder's section to the scripts archive's index (README.md), keeping its CRLF line ends.

Refuses when the section is already there. Argument: the index's path.
"""
import sys

SECTION = """## The citations in the DSP code's comments, checked against their sources (`citation_check/`, plan Section 167)

| Script | What it did | Status |
|---|---|---|
| `citation_check/fetch_sources.py` | Fetches the thirteen open-source files the comments cite (pyroomacoustics, pyfar, pyrato, QD, GSL, Reference-LAPACK, SciPy and EISPACK) into a fresh folder. Argument: the download folder. | Historical |
| `citation_check/fetch_more.py` | Fetches Vigna's `splitmix64.c`, the scan of Abramowitz and Stegun's p. 887 and an Internet Archive search for Bode's book. Argument: the download folder. | Historical |
| `citation_check/fetch_meta.py` | Tries the AES e-library and Ingenta records (both refuse automated reading) and fetches the preview of IEC 61672-1:2013 and Ogita, Rump and Oishi's preprint. Argument: the download folder. | Historical |
| `citation_check/archive_text.py` | Searches the Internet Archive's texts of Abramowitz and Stegun (the start of Table 25.4) and of Bode 1945 (Chapter XIV, Section 14.5, Eq. (14-11)) and prints the matching lines. Argument: the download folder. | Historical |
| `citation_check/crossref_check.py` | Prints Crossref's metadata for the fifteen cited DOIs and three title searches, with no personal data in the requests. | Check |
| `citation_check/constants_check.py` | Section 167.2's numbers: the constants a39b2600 computes against the literals they replaced and against SciPy (square roots, Gauss-Legendre, Erlang quantiles, ENBW), Annex E's poles, 3.0103 dB, the exceptional shift's quadratic, the matrix exponential's remainder, and SplitMix64's increment and salts; prints value, reference, error and tolerance. | Check |
| `citation_check/section167.md` | Plan Section 167 as committed. | Note |
| `citation_check/append_section167.py` | Appends `section167.md` after Section 166, refusing unless Section 166 is the plan's last section and Section 167 is absent. Argument: the plan's path. | Historical |
| `citation_check/readme_citation_check.py` | This section of the index, appended at its end. Argument: this index's path. | Historical |
"""


def main():
    path = sys.argv[1]
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    if "(`citation_check/`, plan Section 167)" in text:
        sys.exit("refused: the section is already in the index")
    crlf = "\r\n" in text
    body = text.replace("\r\n", "\n").rstrip("\n") + "\n\n" + SECTION
    if crlf:
        body = body.replace("\n", "\r\n")
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(body)
    print("appended the citation_check section")


if __name__ == "__main__":
    main()
