"""Section 167.6's numbers: the companion matrix of (s + 1)^P, its largest row sum (the norm mat_expm scales by), its
largest column sum, its spectral radius and SciPy's eta_p = ||A^p||_1^(1/p) for p = 4, 6, 8, 10, and the squarings each
scaling rule takes for a step h. Prints value and reference where a closed form exists.
"""
import math

import numpy as np


def companion(P):
    c = [math.comb(P, k) for k in range(P)]  # (s + 1)^P = s^P + sum_k C(P, k) s^k
    A = np.zeros((P, P))
    A[np.arange(P - 1), np.arange(1, P)] = 1.0
    A[P - 1, :] = -np.array(c, float)
    return A


for P in (4, 8, 12):
    A = companion(P)
    row = np.abs(A).sum(1).max()
    col = np.abs(A).sum(0).max()
    eta = {p: np.abs(np.linalg.matrix_power(A, p)).sum(0).max() ** (1.0 / p) for p in (4, 6, 8, 10)}
    eta4 = min(max(eta[6], eta[8]), max(eta[8], eta[10]))  # SciPy's eta4 = min(eta2, eta3)
    print(f"P = {P}: largest row sum {row:.0f} (2^P - 1 = {2**P - 1}), largest column sum {col:.0f}, "
          f"spectral radius {max(abs(np.linalg.eigvals(A))):.3f} (exact 1; the defective eigenvalue is perturbed)")
    print("        eta_p " + ", ".join(f"p={p}: {v:.2f}" for p, v in eta.items()) + f"; SciPy's eta4 = {eta4:.2f}")
    for h in (1e-2, 1e-1, 1.0):
        s_taylor = max(0, math.ceil(math.log2(row * h / 0.25)))
        s_scipy = max(0, math.ceil(math.log2(eta4 * h / 4.25)))
        print(f"        h = {h:g}: squarings, ||hA||_inf to 1/4: {s_taylor}; SciPy's eta4 to 4.25 (before its ell "
              f"correction): {s_scipy}")
