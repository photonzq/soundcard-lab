"""Insert the generator-filter command checks into command_checks.cpp, keeping its CRLF line endings."""
import sys

target, block_path = sys.argv[1], sys.argv[2]
with open(target, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
text = raw.decode("utf-8").replace("\r\n", "\n")
block = open(block_path, encoding="utf-8").read().replace("\r\n", "\n")


def once(s, old, new):
    if s.count(old) != 1:
        sys.exit(f"anchor found {s.count(old)} times: {old[:60]!r}")
    return s.replace(old, new)


text = once(text, "#include <atomic>\n", "#include <algorithm>\n#include <atomic>\n")
text = once(text, "static int g_failures = 0;\n", "static int g_failures = 0;\nstatic int g_checks = 0;\n")
text = once(text, "    double error = std::fabs(value - reference);\n    bool ok = error <= tolerance;\n    if (!ok) ++g_failures;\n",
            "    double error = std::fabs(value - reference);\n    bool ok = error <= tolerance;\n    ++g_checks;\n    if (!ok) ++g_failures;\n")
text = once(text, "int main() {\n", block + "int main() {\n")
text = once(text, "    check_coherence();\n    std::printf(\"%s\\n\", g_failures ? \"SOME CHECKS FAILED\" : \"all checks passed\");\n",
            "    check_coherence();\n    check_gen_filter_commands();\n"
            "    std::printf(\"%d checks, %d failed\\n\", g_checks, g_failures);\n"
            "    std::printf(\"%s\\n\", g_failures ? \"SOME CHECKS FAILED\" : \"all checks passed\");\n")
out = text.replace("\n", "\r\n") if crlf else text
with open(target, "wb") as fh:
    fh.write(out.encode("utf-8"))
print("inserted; CRLF" if crlf else "inserted; LF")
