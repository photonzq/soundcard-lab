"""Uses the curve fit's model in a Python script that the FRA page saved (Save .py with a fit) as a linear system: its
poles and zeros with their natural frequencies and Q, a check that the file's variables fit together, and its step
response with the delay applied two ways. python-control is used too where it is installed.

    python fra_script_lti.py [FILE.py] [--pade N] [--duration S] [--save STEM] [--no-show]

Without FILE it takes fra_loopback_e2x2.py beside it: the E2x2's analog loop, line output 1 cabled to line input 1 at
192 kHz, measured by stepped sine and fitted by the program.

The model is H(s) = k prod(s - z) / prod(s - p) exp(-s T), with s = j w in rad/s, read from the file's z, p, k and T
(z_hz, p_hz and K_hz hold the same model with the roots in hertz). The check computes that model's response at the
file's frequencies with SciPy, multiplies it by exp(-j w T) and compares it with the file's H_model.

The step response of the rational part comes from its partial fractions, which serve any spread of time constants
(from microseconds to seconds here) on a logarithmic time axis: a term r / (s - p)^j for each pole p and each power j
up to its multiplicity, two poles within 1e-9 of each other counting as one (a fit can give a double real pole, where a
pair of poles meets the real axis). The delay is then applied exactly, as a shift by T in time, and as a Pade
approximant of order N (--pade, 4 by default): the rational function of exp(-s T) that control.pade gives, computed
here from its closed form, whose zeros and poles join the model's. A negative T is an advance, which the shift applies
and no Pade approximant can. A time response needs no more zeros than poles; a pole in the right half-plane makes it
grow, which the example says, as such a model holds in its band in the frequency domain only. --duration sets the end
of the time axis in seconds (by default some times the slowest pole's time constant); --save writes STEM.png (600 dpi)
and STEM.pdf; --no-show draws no window.

It needs Python 3.9 or later with NumPy, SciPy and Matplotlib; python-control (pip install control) is used where it is
installed."""
import argparse
import math
import runpy
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
DEFAULT = HERE / "fra_loopback_e2x2.py"


def count(n, word):
    """n and the word, plural where n is not 1: "1 zero", "3 poles"."""
    return f"{n} {word}{'' if n == 1 else 's'}"


def roots_table(name, hz, fixed):
    """The roots in hertz, each pair once, as lines: the root, its natural frequency and Q, its half-plane."""
    lines = []
    for r, fx in zip(hz, fixed):
        if r.imag < 0:
            continue  # the lower member of a pair, listed with the upper
        f0 = abs(r)
        kind = "pair" if r.imag > 0 else "real"
        q = f"Q {f0 / (2 * abs(r.real)):.4g}" if r.imag > 0 and r.real != 0 else ""
        root = f"{r.real:.6g} +- {r.imag:.6g}j Hz" if r.imag > 0 else f"{r.real:.6g} Hz"
        half = "right half-plane" if r.real > 0 else "left half-plane" if r.real < 0 else "on the axis"
        lines.append(f"  {name} {kind:<4} {root:<34} f0 {f0:<12.6g} {q:<10} {half}{', fixed' if fx else ''}")
    return lines


def pade(T, n):
    """The Pade approximant of order n of exp(-s T), T > 0, as zeros, poles and gain in rad/s: numerator
    sum c_j (-s T)^j and denominator sum c_j (s T)^j, c_j = (2n - j)! n! / ((2n)! j! (n - j)!)."""
    c = [math.factorial(2 * n - j) * math.factorial(n) / (math.factorial(2 * n) * math.factorial(j) *
                                                           math.factorial(n - j)) for j in range(n + 1)]
    num = [c[j] * (-T) ** j for j in range(n + 1)]  # ascending powers of s
    den = [c[j] * T ** j for j in range(n + 1)]
    return np.roots(num[::-1]), np.roots(den[::-1]), num[-1] / den[-1]


def partial_fractions(z, p, k):
    """The direct term and the terms of k prod(s - z) / prod(s - p), no more zeros than poles, as a list of
    (pole, [r_1, ..., r_m]) for the terms r_j / (s - pole)^j, m the pole's multiplicity (poles within 1e-9 of each
    other's modulus counting as one). With G(s) = H(s) (s - pole)^m, r_(m-n) = G^(n)(pole) / n!; the derivatives of G
    are G times a_n, a_0 = 1 and a_n = sum_(i=1..n) C(n-1, i-1) L_i a_(n-i), from those of log G,
    L_i = (-1)^(i-1) (i-1)! [sum 1/(s - z)^i - sum 1/(s - q)^i] over the zeros and the other poles q. Everything is a
    sum over the roots, the products summed as logarithms, so that roots from millihertz to megahertz neither overflow
    nor pass through polynomial coefficients."""
    if len(z) > len(p):
        raise ValueError("more zeros than poles: the model has no time response")
    groups = []  # [pole, multiplicity]
    for pi in p:
        for g in groups:
            if abs(pi - g[0]) <= 1e-9 * max(abs(g[0]), 1e-300):
                g[1] += 1
                break
        else:
            groups.append([pi, 1])
    direct = k if len(z) == len(p) else 0.0
    terms = []
    for i, (pc, m) in enumerate(groups):
        q = np.array([g[0] for j, g in enumerate(groups) for _ in range(g[1]) if j != i], dtype=complex)
        g0 = k * np.exp(np.sum(np.log(pc - z + 0j)) - np.sum(np.log(pc - q + 0j)))
        lder = [None] + [(-1) ** (n - 1) * math.factorial(n - 1) *
                         (np.sum(1.0 / (pc - z) ** n) - np.sum(1.0 / (pc - q) ** n)) for n in range(1, m)]
        a = [1.0 + 0j]
        for n in range(1, m):
            a.append(sum(math.comb(n - 1, j - 1) * lder[j] * a[n - j] for j in range(1, n + 1)))
        r = [0j] * m  # r[j - 1] multiplies 1 / (s - pc)^j
        for n in range(m):
            r[m - n - 1] = g0 * a[n] / math.factorial(n)
        terms.append((pc, r))
    return direct, terms


def step(direct, terms, t):
    """The step response at the times t, real part: D plus, for each term r / (s - p)^j, r times
    I_j(t) = integral from 0 to t of tau^(j-1) exp(p tau) / (j-1)!, with I_1 = (exp(p t) - 1) / p and
    I_j = (t^(j-1) exp(p t) / (j-1)! - I_(j-1)) / p (t^j / j! for a pole at 0)."""
    y = np.full(t.shape, direct, dtype=complex)
    for pc, r in terms:
        integral = None
        for j, rj in enumerate(r, start=1):
            if pc == 0:
                integral = t ** j / math.factorial(j)
            elif j == 1:
                integral = np.expm1(pc * t) / pc
            else:
                integral = (t ** (j - 1) * np.exp(pc * t) / math.factorial(j - 1) - integral) / pc
            y += rj * integral
    return y.real


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("file", nargs="?", type=Path, default=DEFAULT)
    ap.add_argument("--pade", type=int, default=4, metavar="N", help="the order of the delay's Pade approximant")
    ap.add_argument("--duration", type=float, metavar="S", help="the end of the time axis (s)")
    ap.add_argument("--save", metavar="STEM", help="write STEM.png and STEM.pdf")
    ap.add_argument("--no-show", action="store_true", help="draw no window")
    args = ap.parse_args()

    g = runpy.run_path(str(args.file))
    if "z" not in g:
        raise SystemExit(f"{args.file}: no model in the file (save it with a curve fit)")
    z, p = np.asarray(g["z"], dtype=complex), np.asarray(g["p"], dtype=complex)
    k, T = float(g["k"]), float(g["T"])
    f_hz, h_model = np.asarray(g["f_hz"], dtype=float), np.asarray(g["H_model"], dtype=complex)

    print(f"{args.file.name}: {count(len(p), 'pole')} and {count(len(z), 'zero')}, each pair counted twice")
    print(f"  K_hz {float(g['K_hz']):.9g} (roots in Hz), k {k:.9g} (rad/s), T {T:.6g} s")
    print("\n".join(roots_table("pole", np.asarray(g["p_hz"], dtype=complex), g["p_fixed"])))
    print("\n".join(roots_table("zero", np.asarray(g["z_hz"], dtype=complex), g["z_fixed"])))

    # the file's variables fit together: SciPy's response of z, p, k, times exp(-j w T), is H_model
    w = 2 * np.pi * f_hz
    _, h = signal.freqresp(signal.ZerosPolesGain(z, p, k), w=w)
    h = h * np.exp(-1j * w * T)
    print(f"  SciPy's response of (z, p, k) times exp(-j w T) against H_model: largest relative difference "
          f"{np.max(np.abs(h / h_model - 1)):.2e}")

    try:
        import control
    except ImportError:
        control = None
    if control is not None:
        # python-control: the rational part, and the delay as its Pade approximant of order N
        zpk = getattr(control, "zpk", None)
        sys_c = zpk(z, p, k) if zpk else control.tf(k * np.real(np.poly(z)), np.real(np.poly(p)))
        if T > 0:
            num, den = control.pade(T, args.pade)
            sys_c = sys_c * control.tf(num, den)
        hc = np.array([complex(sys_c(1j * wi)) for wi in w])
        print(f"  python-control {control.__version__}: its model with the delay as a Pade approximant of order "
              f"{args.pade}, against H_model: largest relative difference {np.max(np.abs(hc / h_model - 1)):.2e}")
    else:
        print("  python-control is not installed (pip install control): the example goes on with SciPy alone")

    try:
        direct, terms = partial_fractions(z, p, k)
    except ValueError as e:
        print(f"  no step response: {e}")
        return
    for pc, r in terms:
        if len(r) > 1:
            print(f"  a pole of multiplicity {len(r)} at {pc.real / (2 * np.pi):.6g} Hz"
                  f"{f' {pc.imag / (2 * np.pi):+.6g}j' if pc.imag else ''}: its terms r / (s - p)^j up to j = {len(r)}")
    # the partial fractions summed again at the file's frequencies, against SciPy's response of (z, p, k)
    _, h_zpk = signal.freqs_zpk(z, p, k, worN=w)
    h_pf = np.full(w.shape, direct, dtype=complex)
    for pc, r in terms:
        for j, rj in enumerate(r, start=1):
            h_pf += rj / (1j * w - pc) ** j
    print(f"  the partial fractions against SciPy's response of (z, p, k): largest relative difference "
          f"{np.max(np.abs(h_pf / h_zpk - 1)):.2e}")
    unstable = p.real > 0
    stable = p[p.real < 0]
    if unstable.any():
        print(f"  {count(int(unstable.sum()), 'pole')} in the right half-plane: as a causal system the model is "
              "unstable and "
              "its time responses grow; it holds in its band in the frequency domain only")
    fast = np.max(np.abs(p)) if len(p) else 1.0
    slow = np.min(np.abs(stable.real)) if len(stable) else 1.0
    t_end = args.duration or (8.0 / slow if len(stable) else 1.0)
    if unstable.any():
        t_end = min(t_end, 3.0 / np.max(p.real[unstable]))
    t = np.geomspace(0.02 / fast, t_end, 4000)
    y = step(direct, terms, t)

    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"],
                         "font.size": 8, "axes.linewidth": 0.8, "xtick.direction": "in", "ytick.direction": "in",
                         "xtick.top": True, "ytick.right": True, "legend.frameon": False,
                         "savefig.bbox": "tight", "pdf.fonttype": 42, "axes.formatter.use_mathtext": True})
    fig, (ax, notes) = plt.subplots(1, 2, figsize=(6.4, 3.24), width_ratios=[4.2, 2.2], constrained_layout=True)
    notes.axis("off")
    ax.semilogx(t, y, color="#6F6F6F", linewidth=1.5, label="Without the delay")
    # the delay exactly: the response shifted by T in time
    shifted = t - T
    y_exact = np.where(shifted > 0, np.interp(shifted, t, y, left=0.0), 0.0)
    ax.semilogx(t, y_exact, color="#385C9E", linewidth=1.5, label=f"Delay T = {T:.3g} s, exact")
    if T > 0:
        pz, pp, pk = pade(T, args.pade)
        try:
            d2, terms2 = partial_fractions(np.concatenate([z, pz]), np.concatenate([p, pp]), k * pk)
            ax.semilogx(t, step(d2, terms2, t), color="#9E403D", linewidth=1.5,
                        linestyle=(0, (5, 2)), label=f"Delay as a Pade approximant, order {args.pade}")
        except ValueError as e:
            print(f"  no Pade response: {e}")
    else:
        print("  T is not above 0: no Pade approximant (an advance is not causal)")
    ax.set_xlabel("Time, t (s)")
    ax.set_ylabel("Step response")
    notes.legend(*ax.get_legend_handles_labels(), loc="upper left", borderaxespad=0.0)
    notes.text(0.0, 0.55, f"{args.file.name}\n{count(len(p), 'pole')}, {count(len(z), 'zero')}", va="top",
               linespacing=1.5,
               transform=notes.transAxes)
    print(f"  step response from {t[0]:.3g} s to {t[-1]:.3g} s: final value {y[-1]:.6g}, extremes {y.min():.6g} "
          f"and {y.max():.6g}")
    if args.save:
        fig.savefig(args.save + ".png", dpi=600)
        fig.savefig(args.save + ".pdf")
    if not args.no_show:
        plt.show()


if __name__ == "__main__":
    main()
