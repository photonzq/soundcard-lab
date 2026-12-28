"""Plan Section 167.6: the repeated-pole sentence replaced by the numbers of companion_eta.py, in the plan and in the
archived copy section167.md alike, keeping each file's line ends; refuses when the anchor is not found exactly once.
Arguments: the plan's path, then section167.md's path.
"""
import sys

OLD = ("below $\\lVert A\\rVert$. The gap is widest for the repeated poles that send the step response down this path: the\n"
       "companion matrix of $(s+1)^P$ has a largest row sum of $2^P$ but a spectral radius of 1. The extra matrix products cost\n"
       "nothing that matters for the few poles of a fit.")
NEW = ("below $\\lVert A\\rVert$. The gap is widest for the repeated poles that send the step response down this path. The\n"
       "companion matrix of $(s+1)^8$ has a largest row sum of $2^8 - 1 = 255$ and a spectral radius of 1, while SciPy's\n"
       "$\\eta_8$ and $\\eta_{10}$ are 4.9 and 4.0. At a step of 0.1 in its time unit the routine therefore squares 7 times where\n"
       "SciPy squares none, and at a step of 1, 10 times against 1 (before SciPy's correction;\n"
       "`scripts_archive/citation_check/companion_eta.py`, which also gives $P = 4$ and 12). The extra matrix products cost\n"
       "nothing that matters for the few poles of a fit.")


def main():
    for path in sys.argv[1:3]:
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        crlf = "\r\n" in text
        body = text.replace("\r\n", "\n")
        if body.count(OLD) != 1:
            sys.exit(f"refused: anchor found {body.count(OLD)} times in {path}")
        body = body.replace(OLD, NEW)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(body.replace("\n", "\r\n") if crlf else body)
        print(f"edited {path}")


if __name__ == "__main__":
    main()
