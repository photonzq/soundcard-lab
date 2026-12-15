"""Checks and reference data for Albrecht's minimum-sidelobe 7-term window, code 8 (framework_plan.md, Section 63):
engine/diagnostics/dsp_checks.cpp (its noise bandwidth against Albrecht's Table 2), frontend/checks/processing_checks.py
(Table 2's noise bandwidth, coherent gain, scallop loss and highest sidelobe from Table 1's coefficients; the tables
equal across engine, gateway, client and page), frontend/checks/page_logic_check.js (the lists), and
gateway/checks/data/main_processing.json (its noise bandwidth, lobe half width and 16-point values from
scm_client/processing.py, encoded as windows_reference.py encodes them). Run from the repository root; each anchor must
occur exactly once, and the files keep their CRLF line ends."""
import json
import sys
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(Path(__file__).resolve().parent))
import windows_reference  # noqa: E402  (f64, P)

PY_BLOCK = '''    # Albrecht's minimum-sidelobe window, 7 terms: Table 2 of H.-H. Albrecht, ICASSP 2001 (p. 3084, row "7-term", the
    # dB values printed without their minus signs) against its Table 1 coefficients, through the noise bandwidth and
    # the response of framework_plan.md, Section 63; to half a unit of the last printed digit.
    a7 = WINDOWS["albrecht7"]
    p7 = np.arange(len(a7))

    def r7(q):
        q = np.atleast_1d(np.asarray(q, dtype=float))
        terms = ((-1.0) ** p7 * np.asarray(a7))[None, :] * q[:, None] / (q[:, None] ** 2 - p7[None, :] ** 2)
        return np.abs(np.sin(np.pi * q) / np.pi * np.sum(terms, axis=1)) / a7[0]

    check("albrecht7: NENBW against Albrecht's Table 2 (bins)", window_enbw_bins("albrecht7"), 2.63025, 5e-6)
    check("albrecht7: coherent gain, 20 log10 A_0, against Table 2 (dB)", 20 * math.log10(a7[0]), -11.33355, 5e-6)
    check("albrecht7: scallop loss at half a bin against Table 2 (dB)", float(-20 * np.log10(r7(0.5)[0])), 0.48523,
          5e-6)
    check("albrecht7: highest sidelobe from 7 to 60 bins against Table 2 (dB)",
          float(20 * np.log10(r7(np.arange(7.0005, 60.0, 1e-3)).max())), -180.468, 5e-4)
'''

EDITS = [
    ("engine/diagnostics/dsp_checks.cpp",
     "        {WIN_HFT144D, \"HFT144D (Heinzel Eq. 179)\", 4.5386, 5e-5},\n",
     "        {WIN_HFT144D, \"HFT144D (Heinzel Eq. 179)\", 4.5386, 5e-5},\n"
     "        // Albrecht, ICASSP 2001, Table 2, p. 3084, row \"7-term\", printed to five decimals\n"
     "        {WIN_ALBRECHT7, \"Albrecht's minimum-sidelobe window, 7 terms (Albrecht, Table 2)\", 2.63025, 5e-6},\n"),
    ("frontend/checks/processing_checks.py",
     "    # The first zero: the window's response over one period (the limit of a long transform),\n",
     PY_BLOCK + "    # The first zero: the window's response over one period (the limit of a long transform),\n"),
    ("frontend/checks/processing_checks.py",
     "             \"hft144d\": (\"hft144d\", \"kHFT144D\")}\n",
     "             \"hft144d\": (\"hft144d\", \"kHFT144D\"), \"albrecht7\": (\"albrecht7\", \"kAlbrecht7\")}\n"),
    ("frontend/checks/page_logic_check.js",
     "specWindows === \"hft144d, hft116d, hft90d, flattop, blackmanharris7, blackmanharris, hann, rect\"",
     "specWindows === \"hft144d, hft116d, hft90d, flattop, blackmanharris7, albrecht7, blackmanharris, hann, rect\""),
    ("frontend/checks/page_logic_check.js",
     "sgWindows === \"hann, blackmanharris, hft144d, hft116d, hft90d, flattop, rect\"",
     "sgWindows === \"hann, blackmanharris, albrecht7, hft144d, hft116d, hft90d, flattop, rect\""),
]


def main():
    texts = {}
    for path, old, new in EDITS:
        p = ROOT / path
        if path not in texts:
            raw = p.read_bytes().decode("utf-8")
            if "\r\n" not in raw:
                sys.exit(f"{path}: expected CRLF line ends")
            texts[path] = raw
        crlf_old, crlf_new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
        n = texts[path].count(crlf_old)
        if n != 1:
            sys.exit(f"{path}: anchor found {n} times: {old[:100]!r}")
        texts[path] = texts[path].replace(crlf_old, crlf_new)
    for path, text in texts.items():
        (ROOT / path).write_bytes(text.encode("utf-8"))
        print("edited", path)
    ref = ROOT / "gateway" / "checks" / "data" / "main_processing.json"
    d = json.loads(ref.read_text(encoding="utf-8"))
    if "albrecht7" in d["enbw"]:
        sys.exit("main_processing.json already has albrecht7")
    P = windows_reference.P
    d["enbw"]["albrecht7"] = P.window_enbw_bins("albrecht7")
    d["lobe"]["albrecht7"] = P.LOBE_HALF_WIDTH["albrecht7"]
    d["windows16"]["albrecht7"] = windows_reference.f64(P.window("albrecht7", 16))
    ref.write_text(json.dumps(d), encoding="utf-8")
    print("main_processing.json: enbw, lobe and windows16 for albrecht7")


if __name__ == "__main__":
    main()
