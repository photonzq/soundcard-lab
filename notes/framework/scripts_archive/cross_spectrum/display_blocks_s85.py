"""section85.md: every display equation as a block with $$ on its own lines, the wide ones split with aligned
(display equations narrower than about 500 px in a 600 px preview). Run before notes_cross_gain.py.

Run:  python display_blocks_s85.py
"""
from pathlib import Path

P = Path(__file__).resolve().parent / "section85.md"

WIDE = {
    "320": r"""\begin{aligned}
10\log_{10}|\hat G_{ab}| + \frac{o_a + o_b}{2} &= 10\log_{10}|\hat G_{ab}| + 10\log_{10}(v_a v_b) \\
&= 10\log_{10}\frac{|\hat G_{ab}|}{|K_a K_b|} \;\to\; 10\log_{10} G_{cc}.
\end{aligned} \tag{320}""",
    "321": r"""\begin{gathered}
\frac{\mathrm{E}\,|\hat G_{ab}|}{|K_a K_b|} = \sqrt{\frac{\pi}{4m}}\,\sqrt{N_a N_b}, \\
N_a = \frac{G_{e_a e_a}}{|K_a|^2}, \qquad N_b = \frac{G_{e_b e_b}}{|K_b|^2},
\end{gathered} \tag{321}""",
    "residue": r"""\begin{aligned}
10\log_{10}\sqrt{\frac{\pi}{4 \times 4000}} + 11\ \mathrm{dB} &= \frac{1}{2}\,10\log_{10}(1.963 \times 10^{-4}) + 11\ \mathrm{dB} \\
&= -18.53\ \mathrm{dB} + 11\ \mathrm{dB} = -7.53\ \mathrm{dB}
\end{aligned}""",
    "322": r"""\begin{aligned}
\rho &= \frac{K_a K_b\,\sigma_c^2}{\sqrt{(K_a^2\sigma_c^2 + \sigma_e^2)(K_b^2\sigma_c^2 + \sigma_e^2)}} \\
&= \frac{0.3162}{\sqrt{(1 + 3.981)(0.1 + 3.981)}} = \frac{0.3162}{\sqrt{20.33}} = 0.0701,
\end{aligned} \tag{322}""",
}


def key(body):
    if r"\tag{320}" in body:
        return "320"
    if r"\tag{321}" in body:
        return "321"
    if r"\tag{322}" in body:
        return "322"
    if r"4 \times 4000" in body:
        return "residue"
    return None


def main():
    lines = P.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    out, done = [], 0
    for ln in lines:
        s = ln.strip()
        if s.startswith("$$") and s.endswith("$$") and len(s) > 4:
            body = s[2:-2]
            k = key(body)
            out += ["$$", WIDE[k] if k else body, "$$"]
            done += 1
        else:
            out.append(ln)
    if done != 6:
        raise SystemExit(f"expected 6 single-line displays, found {done}")
    P.write_text("\n".join(out), encoding="utf-8")
    print(f"{done} displays rewritten")


if __name__ == "__main__":
    main()
