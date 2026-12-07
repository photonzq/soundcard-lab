"""Noise shape factors of a trapezoidal weighting function (rise tau, flat top rho*tau, fall tau).

Bilateral-density convention (as in Gatti/Bertuccio-style papers):
  ENC^2 = a C^2 A1/tau + 2 pi a_f C^2 A2 + b A3 tau
  A1 = tau * int w'(t)^2 dt          (= 2 for any rho)
  A3 = (1/tau) * int w(t)^2 dt       (= 2/3 + rho)
  A2 = (1/pi) * int_0^inf omega |W(omega)|^2 d omega   (1/f term)
Closed form derived here:
  pi*A2 = (2+rho)^2 ln(2+rho) + rho^2 ln(rho) - 2 (1+rho)^2 ln(1+rho)
Check: rho=0 -> 4 ln2 / pi = 0.883 ; rho=1 -> 1.382.
The numerical check integrates |FT(w')|^2/omega with tau = 1.
"""
import math
import numpy as np


def a2_closed(rho):
    t = (2 + rho) ** 2 * math.log(2 + rho) - 2 * (1 + rho) ** 2 * math.log(1 + rho)
    if rho > 0:
        t += rho ** 2 * math.log(rho)
    return t / math.pi


def a2_numeric(rho, wmax=4000.0, n=4_000_001):
    tau = 1.0
    w = np.linspace(1e-6, wmax, n)
    # |FT(w')|^2 = (16/tau^2) sin^2(w tau/2) sin^2(w (tau+tau_f)/2) / w^2
    ft2 = 16.0 / tau**2 * np.sin(w * tau / 2) ** 2 * np.sin(w * (tau + rho * tau) / 2) ** 2 / w**2
    integrand = ft2 / w
    return np.trapezoid(integrand, w) / math.pi


for rho in [0.0, 0.1, 0.25, 0.5, 1.0, 2.0]:
    print(f"rho={rho:4.2f}  A1=2.000  A3={2/3+rho:6.3f}  A2_closed={a2_closed(rho):6.4f}  A2_numeric={a2_numeric(rho):6.4f}")
