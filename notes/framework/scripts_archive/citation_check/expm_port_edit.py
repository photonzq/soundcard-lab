"""Replace pz_fit.cpp's Taylor mat_expm by pz_expm, the port of SciPy's expm (Al-Mohy & Higham 2009), as the user asked
(framework_plan.md, Section 167.7). The code comes from expm_port_code.cpp.txt beside this script: the helpers before
its //@@PUBLIC@@ line take the place of mat_mul_sq and mat_expm in the anonymous namespace, the public pz_expm goes
before pz_time_response, whose two calls of mat_expm become calls of pz_expm; <cfloat> is included, and pz_fit.h
declares pz_expm. Keeps the files' CRLF line ends; refuses when an anchor is not found exactly once.
Argument: the repository root.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

OLD_START = "// Square matrix multiply C = A * B (n x n, row-major).\n"
OLD_END = "    for (int k = 0; k < s; ++k) sum = mat_mul_sq(sum, sum, n);\n    return sum;\n}\n"
PUBLIC_ANCHOR = "PzTimeResult pz_time_response(double gain, double delay, const std::vector<std::complex<double>>& zeros,\n"
ERR12 = ('            out.error = "The matrix exponential of the model\'s state-space form failed: its Pade denominator "\n'
         '                        "is singular.";\n')
ERR16 = ('                out.error = "The matrix exponential of the model\'s state-space form failed: its Pade "\n'
         '                            "denominator is singular.";\n')
CALL1_OLD = "        const std::vector<double> phi_dt = mat_expm(a_dt, dim);\n"
CALL1_NEW = ("        std::vector<double> phi_dt;\n"
             "        if (!pz_expm(a_dt, dim, &phi_dt, nullptr, nullptr)) {\n"
             + ERR12 +
             "            return out;\n"
             "        }\n")
CALL2_OLD = ("            const std::vector<double> phi0 = u0 > 0.0 ? mat_expm(a_u0, dim) : [&]() {\n"
             "                std::vector<double> id(dim * dim, 0.0);\n"
             "                for (size_t k = 0; k < dim; ++k) id[k * dim + k] = 1.0;\n"
             "                return id;\n"
             "            }();\n")
CALL2_NEW = ("            std::vector<double> phi0(dim * dim, 0.0);\n"
             "            for (size_t k = 0; k < dim; ++k) phi0[k * dim + k] = 1.0;\n"
             "            if (u0 > 0.0 && !pz_expm(a_u0, dim, &phi0, nullptr, nullptr)) {\n"
             + ERR16 +
             "                return out;\n"
             "            }\n")
INCLUDE_OLD = "#include <array>\n#include <cmath>\n"
INCLUDE_NEW = "#include <array>\n#include <cfloat>\n#include <cmath>\n"

HEADER_ANCHOR = "bool pz_eigenvalues(std::vector<double> a, size_t n, std::vector<std::complex<double>>* ev);\n"
HEADER_ADD = """
// The matrix exponential exp(A) of the real n x n matrix a (row-major) into *out, by A. H. Al-Mohy & N. J. Higham's
// scaling and squaring algorithm as SciPy's scipy.linalg.expm implements it (pz_fit.cpp; framework_plan.md, Section
// 167.7). If given, *m receives the degree of the Pade approximant (3, 5, 7, 9 or 13; 0 for a diagonal matrix, whose
// entries are exponentiated directly) and *s the number of squarings. False if n is 0, a has not n * n entries, or the
// Pade denominator is singular (only when a is not finite).
bool pz_expm(const std::vector<double>& a, size_t n, std::vector<double>* out, int* m = nullptr, int* s = nullptr);
"""


def load(path):
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    return "\r\n" in text, text.replace("\r\n", "\n")


def save(path, crlf, body):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(body.replace("\n", "\r\n") if crlf else body)


def once(body, old, what):
    if body.count(old) != 1:
        sys.exit(f"refused: {what} found {body.count(old)} times")


def main():
    root = sys.argv[1]
    code = open(os.path.join(HERE, "expm_port_code.cpp.txt"), encoding="utf-8").read().replace("\r\n", "\n")
    helpers, public = code.split("//@@PUBLIC@@\n")
    if any(ord(ch) > 127 for ch in code):
        sys.exit("refused: the code holds a character outside ASCII")
    cpp = os.path.join(root, "gateway", "src", "pz_fit.cpp")
    crlf, body = load(cpp)
    once(body, OLD_START, "the start of mat_mul_sq")
    once(body, OLD_END, "the end of mat_expm")
    i0 = body.index(OLD_START)
    i1 = body.index(OLD_END) + len(OLD_END)
    if i1 <= i0:
        sys.exit("refused: the end of mat_expm comes before the start of mat_mul_sq")
    body = body[:i0] + helpers.rstrip("\n") + "\n" + body[i1:]
    for old, new, what in ((CALL1_OLD, CALL1_NEW, "the call for phi_dt"), (CALL2_OLD, CALL2_NEW, "the call for phi0"),
                           (INCLUDE_OLD, INCLUDE_NEW, "the includes")):
        once(body, old, what)
        body = body.replace(old, new)
    once(body, PUBLIC_ANCHOR, "the definition of pz_time_response")
    body = body.replace(PUBLIC_ANCHOR, public.rstrip("\n") + "\n\n" + PUBLIC_ANCHOR)
    if "mat_expm" in body:
        sys.exit("refused: mat_expm is still named in pz_fit.cpp")
    save(cpp, crlf, body)
    hdr = os.path.join(root, "gateway", "src", "pz_fit.h")
    crlf_h, hbody = load(hdr)
    once(hbody, HEADER_ANCHOR, "the declaration of pz_eigenvalues")
    hbody = hbody.replace(HEADER_ANCHOR, HEADER_ANCHOR + HEADER_ADD)
    save(hdr, crlf_h, hbody)
    print("pz_fit.cpp and pz_fit.h edited")


if __name__ == "__main__":
    main()
