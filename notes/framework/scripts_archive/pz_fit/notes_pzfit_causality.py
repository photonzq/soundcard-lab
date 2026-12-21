"""Plan Section 118.6, the user's question how causality is enforced in the curve fit: what the fit holds the model to
(a real impulse response) and what it leaves free (the roots' half-plane, the delay's sign, more zeros than poles), as
pz_fit.cpp and fra_fit.js have it; a pole in the right half-plane read on the imaginary axis as an anticausal term
(Eq. 475); and what enforcing causality would take. Each edit of a shared file is a function of its text, so that
commit_pzfit_causality.py applies the same edits to the committed versions; the working files get them right before
the commit.

Run:  python notes_pzfit_causality.py            (writes the plan and the README)
      python notes_pzfit_causality.py --preview OUT.md
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from notes_pzfit_auto import WIDTH, bullets, edited, wrap  # noqa: E402

FW = HERE.parents[1]
PLAN = FW / "framework_plan.md"
README = FW / "scripts_archive" / "README.md"

HEAD = "### 118.6 The fit holds the model to a real impulse response, and to neither causality nor stability"

S_A = (
    "The user asked how causality is enforced in the fit. It is not. The fit works on the measured points, on the "
    "imaginary axis, and holds the model to one property of the time domain alone, a real impulse response; the rest "
    "is left free, as `gateway/src/pz_fit.cpp` and `frontend/web/fra_fit.js` have it:"
)

S_ITEMS = [
    "The impulse response is held real: the points mirrored to $-f$ make the polynomials real (Section 111.15), the gain is the real value of "
    "least weighted squares, and `clean_conj` makes each complex root one of an exact conjugate pair.",
    "The half-plane is free: the refinement bounds each root's real part to $\\pm 10^{4} f_s$, both signs alike "
    "(`kBound`, with $f_s$ the geometric mean of the region's ends), and the reweighted fit takes the "
    "roots of its polynomials wherever they fall.",
    "The delay's sign is free: a fitted delay is bounded to $\\pm 10^{4}/f_s$ and an entered one to $\\pm 10$ s.",
    "More zeros than poles are allowed: Max Order climbs with as many zeros as poles and then removes zeros, but Fixed "
    "Order, or bounds that allow more zeros than poles, may end with more, which the table's pole-residue form takes "
    "as a polynomial part (Eq. 461, `residues` in `fra_fit.js`).",
    "A root in the right half-plane is not flagged: it shows only by its sign in the table and its place on the map. "
    "Section 34.4 planned a flag for such a pole; none was built.",
]

S_B = (
    "On the imaginary axis a pole in the right half-plane is not a growing term but an anticausal one. A simple pole "
    "$p$ with its residue $r$, both in rad/s, contributes the term $r/(j\\omega - p)$, and"
)

EQ475 = "\n".join([
    "$$",
    "\\mathcal{F}^{-1}\\left\\{\\frac{r}{j\\omega - p}\\right\\} =",
    "\\begin{cases}",
    "r\\,e^{pt}\\,u(t), & \\mathrm{Re}\\,p < 0, \\\\",
    "-r\\,e^{pt}\\,u(-t), & \\mathrm{Re}\\,p > 0,",
    "\\end{cases} \\tag{475}",
    "$$",
])

S_C = (
    "with $u$ the unit step, since $\\int_0^\\infty r e^{(p - j\\omega)t}\\,\\mathrm{d}t = r/(j\\omega - p)$ for "
    "$\\mathrm{Re}\\,p < 0$ and $-\\int_{-\\infty}^0 r e^{(p - j\\omega)t}\\,\\mathrm{d}t = r/(j\\omega - p)$ for "
    "$\\mathrm{Re}\\,p > 0$, each integral converging on its own side only. Of the impulse responses that share the "
    "model as their Laplace transform, only the one that decays on both sides has the fitted curve as its Fourier "
    "transform, and it takes each pole on the right as a response before $t = 0$. A fit with poles on the right thus "
    "describes a stable system that is not causal, and Section 118.4's poles describe the measured advance as such. "
    "Causality enters only where the model is read as a causal system: MATLAB's `zpk` and `step`, python-control's "
    "and SciPy's models, and the step response of the time-domain example take every term as $r e^{pt} u(t)$, so that "
    "a pole on the right grows without bound there, while their frequency responses remain the fitted curve."
)

S_D = (
    "For a rational model, causal and stable together mean every pole in the left half-plane, a bounded response no "
    "more zeros than poles, and a delay $T \\ge 0$. Causal is relative to the time origin, which for the FRA is the "
    "alignment (Section 89.2); a response that starts before the aligned $t = 0$ fits no such model. Enforcing it "
    "therefore has two parts, which Section 118.5's options take: O3 holds the poles in the left half-plane, as vector "
    "fitting does, and O2 lets the delay carry what starts before $t = 0$, an explicit advance $T < 0$ beside a "
    "causal and stable rational part. O3 without O2 forces a causal model onto points that are not causal in their "
    "frame, and the fit then fails instead (Section 118.3)."
)


def subsection():
    return "\n\n".join([HEAD, wrap(S_A), bullets(S_ITEMS), wrap(S_B), EQ475, wrap(S_C), wrap(S_D)])


def edit_plan(text):
    for item in ("### 118.6", "\\tag{475}"):
        assert item not in text, item
    start = text.index("\n## 118.")
    nxt = text.find("\n## ", start + 1)
    if nxt < 0:
        return text.rstrip("\n") + "\n\n" + subsection() + "\n"
    head, tail = text[:nxt].rstrip("\n"), text[nxt:]
    return head + "\n\n" + subsection() + "\n" + tail


ROWS = [
    ("`pz_fit/notes_pzfit_causality.py`",
     "Plan Section 118.6 (Eq. 475), what the curve fit holds the model to and what it leaves free, and these rows; "
     "each edit a function of the text, which the commit applies to the committed versions.", "Historical"),
    ("`pz_fit/commit_pzfit_causality.py`",
     "The commit of Section 118.6 through a temporary index; the plan and this README as their committed versions "
     "with these edits alone.", "Historical"),
]


def edit_readme(text):
    lines = text.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `pz_fit/commit_pzfit_auto.py` |")]
    assert len(at) == 1 and not any(ln.startswith("| " + ROWS[0][0]) for ln in lines)
    lines[at[0] + 1:at[0] + 1] = [f"| {a} | {b} | {c} |" for a, b, c in ROWS]
    return "\n".join(lines)


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--preview":
        Path(sys.argv[2]).write_text(subsection() + "\n", encoding="utf-8", newline="\n")
        over = [ln for ln in subsection().split("\n") if len(ln) > WIDTH and not ln.startswith("|")]
        print(f"Section 118.6 previewed; lines over {WIDTH} outside tables: {len(over)}")
        for ln in over:
            print("  " + ln)
        return
    out = {path: edited(path, fn) for path, fn in ((PLAN, edit_plan), (README, edit_readme))}
    for path, data in out.items():
        path.write_bytes(data)
    print("Section 118.6 placed and the README rows written")


if __name__ == "__main__":
    main()
