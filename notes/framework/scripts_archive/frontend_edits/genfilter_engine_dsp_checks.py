"""Insert the generator-filter checks into dsp_checks.cpp, keeping the file's CRLF line endings."""
import sys

target, block_path, coef_path = sys.argv[1], sys.argv[2], sys.argv[3]
with open(target, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
text = raw.decode("utf-8").replace("\r\n", "\n")
block = open(block_path, encoding="utf-8").read().replace("\r\n", "\n")
coefs = open(coef_path, encoding="utf-8").read().replace("\r\n", "\n").rstrip("\n")
block = block.replace("@@COEFFICIENTS@@", coefs)

def once(s, old, new):
    if s.count(old) != 1:
        sys.exit(f"anchor found {s.count(old)} times: {old[:60]!r}")
    return s.replace(old, new)

text = once(text, '#include "fft.h"\n#include "gen_commands.h"\n', '#include "fft.h"\n#include "gen_commands.h"\n#include "gen_filter.h"\n')
text = once(text, "static int g_failures = 0;\n", "static int g_failures = 0;\nstatic int g_checks = 0;\n")
text = once(text, "    double err = std::fabs(value - reference);\n    bool ok = err <= tolerance;\n    if (!ok) ++g_failures;\n",
            "    double err = std::fabs(value - reference);\n    bool ok = err <= tolerance;\n    ++g_checks;\n    if (!ok) ++g_failures;\n")
text = once(text, "int main() {\n", block + "int main() {\n")
text = once(text, "    check_named_refusals();\n    std::printf(\"%s\\n\", g_failures ? \"SOME CHECKS FAILED\" : \"all checks passed\");\n",
            "    check_named_refusals();\n    check_gen_filter_response();\n    check_gen_filter_exact();\n"
            "    check_gen_filter_streaming();\n    check_gen_filter_changes();\n"
            "    std::printf(\"%d checks, %d failed\\n\", g_checks, g_failures);\n"
            "    std::printf(\"%s\\n\", g_failures ? \"SOME CHECKS FAILED\" : \"all checks passed\");\n")
out = text.replace("\n", "\r\n") if crlf else text
with open(target, "wb") as fh:
    fh.write(out.encode("utf-8"))
print("inserted; CRLF" if crlf else "inserted; LF")
