"""One-off edit of section_155.md (beside this script): the three display equations wider than 120 characters, Eqs.
(545), (546) and (550), split over two lines with aligned, so that each tag stays clear of its equation in a narrow
preview. Each old block must occur exactly once.

Run:  python split_equations_155.py
"""
from pathlib import Path

P = Path(__file__).resolve().parent / "section_155.md"

EDITS = [
    (r"""y(t) = \sum_{k=-H+1}^{H} x\bigl[\lfloor t \rfloor + k\bigr]\, h(k - \mu) , \qquad \mu = t - \lfloor t \rfloor , \tag{545}""",
     r"""\begin{aligned}
y(t) &= \sum_{k=-H+1}^{H} x\bigl[\lfloor t \rfloor + k\bigr]\, h(k - \mu) , \\
\mu &= t - \lfloor t \rfloor ,
\end{aligned} \tag{545}"""),
    (r"""x[n] = A\cos\Bigl(2\pi \frac{f}{f_\mathrm{s}}\, n + \varphi\Bigr) = (-1)^n A\cos\Bigl(2\pi \frac{\delta}{f_\mathrm{s}}\, n - \varphi\Bigr) , \tag{546}""",
     r"""\begin{aligned}
x[n] &= A\cos\Bigl(2\pi \frac{f}{f_\mathrm{s}}\, n + \varphi\Bigr) \\
&= (-1)^n A\cos\Bigl(2\pi \frac{\delta}{f_\mathrm{s}}\, n - \varphi\Bigr) ,
\end{aligned} \tag{546}"""),
    (r"""\frac{\hat{y}}{A} = \cos\frac{h}{2}\left(1 + \frac{1}{2}\sin^2\frac{h}{2}\right) , \qquad h = \frac{2\pi f}{L f_\mathrm{s}} . \tag{550}""",
     r"""\begin{aligned}
\frac{\hat{y}}{A} &= \cos\frac{h}{2}\left(1 + \frac{1}{2}\sin^2\frac{h}{2}\right) , \\
h &= \frac{2\pi f}{L f_\mathrm{s}} .
\end{aligned} \tag{550}"""),
]


def main():
    t = P.read_text(encoding="utf-8")
    for a, b in EDITS:
        if t.count(a) != 1:
            raise SystemExit(f"not once ({t.count(a)}): {a[:60]}")
        t = t.replace(a, b)
    P.write_text(t, encoding="utf-8", newline="\n")
    print("split")


if __name__ == "__main__":
    main()
