"""The probe behind Table 325 and Figure 394 of plan Section 130.3: a print added to a SCRATCH COPY of
gateway/checks/calibration_check.cpp (old_code_check.ps1's -Work\\src, never the repository's file), in the loop over the
two tilts of section 6g (c), right after Gain only's design. It prints the gain sections' response on 41 frequencies
from 1 kHz to 5 kHz, log-spaced, one line each:

    PHASEPROBE|<which tilt>|<f in Hz>|<|H_M| in dB>|<arg H_M in degrees>

Gain only's sections are the same before and after the fix, so the copy may be built on either code. Rebuild the
check in -Work\\build, run it, and keep the PHASEPROBE lines as research_records/calibration_fixes/local/phase_probe.txt
for fig_lone_reference_target.py. Argument: the scratch copy of calibration_check.cpp.
"""
import sys

ANCHOR = ("                gain_only_h.push_back(cal_eq_response_c(0, 20.0 * std::pow(1000.0, i / 40.0)));\n")
PROBE = """            for (int i = 0; i <= 40; ++i) {
                const double fq = 1000.0 * std::pow(5.0, i / 40.0);
                const auto hq = cal_eq_response_c(0, fq);
                std::printf("PHASEPROBE|%s|%.3f|%.5f|%.5f\\n", which.c_str(), fq, 20.0 * std::log10(std::abs(hq)),
                            std::arg(hq) * 180.0 / 3.141592653589793);
            }
"""


def main(path):
    text = open(path, encoding="utf-8").read()
    if "PHASEPROBE" in text:
        print("already patched")
        return
    if text.count(ANCHOR) != 1:
        raise SystemExit("the loop over the tilts was not found once")
    open(path, "w", encoding="utf-8", newline="\n").write(text.replace(ANCHOR, ANCHOR + PROBE))
    print("patched", path)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
