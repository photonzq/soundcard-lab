"""One-off edit of engine/diagnostics/core_checks.cpp after the review of the cross-spectrum (framework_plan.md,
Section 101): the live spectrum's equivalent count, 19 segments of Hann at 50 % overlap, counts the overlap now. For a
periodic Hann window, OC(N/2) = sum_n w[n] w[n + N/2] / sum_n w[n]^2 = (N/16) / (3N/8) = 1/6, so rho_1 = 1/36, and the
mean of m segments is worth m / (1 + 2 (1 - 1/m) rho_1) = 19 / (1 + 1/19) = 361/20 = 18.05. Argument: the path of
core_checks.cpp.
"""
import sys

p = sys.argv[1]
t = open(p, encoding="utf-8", newline="").read()
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")
old = '''    check("spectrum: equivalent segments of the linear average", hdr.equivalent_segments, 19, 0);
'''
new = '''    // 19 segments of Hann at 50 % overlap: OC(N/2) = (N/16) / (3N/8) = 1/6 for a periodic Hann window, rho_1 = 1/36,
    // and the mean is worth 19 / (1 + 2 (1 - 1/19) / 36) = 19 / (1 + 1/19) = 361/20 independent segments
    // (framework_plan.md, Section 101)
    check("spectrum: equivalent segments of the linear average, overlap counted", hdr.equivalent_segments, 18.05, 1e-9);
'''
if t.count(old) != 1:
    sys.exit("expected one check of the equivalent segments")
t = t.replace(old, new)
if crlf:
    t = t.replace("\n", "\r\n")
open(p, "w", encoding="utf-8", newline="").write(t)
print("core_checks.cpp edited")
