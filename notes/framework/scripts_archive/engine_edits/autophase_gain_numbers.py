"""The phase error of Auto phase's mean over T relative to the immediate output's, Eq. (233) of framework_plan.md,
Section 58: rho_n(T) = sqrt( int |H_n|^2 sinc^2(f T) df / int |H_n|^2 df ) for n first-order sections of time constant
tau, |H_n|^2 = (1 + (2 pi f tau)^2)^-n, and for the synchronous mean of length L, |H|^2 = sinc^2(f L); with the
asymptote 1 / sqrt(2 T B) of Eq. (234). Prints the rows of Table 115 (T = 5, 10, 20 and 50 tau, or lengths L).
No arguments."""
from math import gamma, pi, sqrt

import numpy as np
from scipy.integrate import quad

TAU = 1.0
print("n  B_n*tau (integral, Eq. 234)  rho at 5, 10, 20, 50 tau (Eq. 233; asymptote)")
for n in (1, 2, 3, 4):
    H2 = lambda f, n=n: (1 + (2 * pi * f * TAU) ** 2) ** (-n)
    B = quad(H2, 0, np.inf, limit=500)[0]
    B_formula = gamma(n - 0.5) / (4 * sqrt(pi) * gamma(n) * TAU)
    cells = []
    for m in (5, 10, 20, 50):
        T = m * TAU
        num = quad(lambda f: H2(f) * np.sinc(f * T) ** 2, 0, 50, limit=2000,
                   points=[k / T for k in range(1, 200)])[0]
        cells.append(f"{sqrt(num / B):.3f} ({1 / sqrt(2 * T * B):.3f})")
    print(f"{n}  {B * TAU:.6f} ({B_formula * TAU:.6f})  " + ", ".join(cells))

L = 1.0
H2s = lambda f: np.sinc(f * L) ** 2
B = 1 / (2 * L)  # int_0^inf sinc^2(f L) df
cells = []
for m in (5, 10, 20, 50):
    T = m * L
    num = quad(lambda f: H2s(f) * np.sinc(f * T) ** 2, 0, 60, limit=20000, points=list(np.arange(1, 60 * T) / T))[0]
    cells.append(f"{sqrt(num / B):.3f} ({1 / sqrt(2 * T * B):.3f})")
print("synchronous mean, at 5, 10, 20, 50 lengths: " + ", ".join(cells))
