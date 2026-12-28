"""Recompute the constants that a39b2600 replaced, and the closed forms its comments state.

Plain checks: each line prints the value, the reference, the error and the tolerance (no asserts).
"""
import math
import struct

import numpy as np
from scipy import special, stats


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def ulps(a, b):
    return abs(bits(a) - bits(b))


def row(name, value, ref, tol):
    err = abs(value - ref)
    print(f"{name:44s} value {value!r:24s} ref {ref!r:24s} err {err:.3e} ({ulps(value, ref)} ulp) tol {tol:.1e} "
          f"{'ok' if err <= tol else 'OFF'}")


print("--- feedback.cpp / generator.cpp: square roots replacing literals")
row("sqrt(2) vs literal 1.41421356237309504880", math.sqrt(2.0), 1.41421356237309504880, 0.0)
row("1/sqrt(17) vs literal 0.24253562503633297", 1.0 / math.sqrt(17.0), 0.24253562503633297, 0.0)

print("--- generator.cpp: 4-point Gauss-Legendre, closed form vs the old literals and SciPy")
r30 = math.sqrt(30.0)
x_in = math.sqrt((15.0 - 2.0 * r30) / 35.0)
x_out = math.sqrt((15.0 + 2.0 * r30) / 35.0)
w_in = (18.0 + r30) / 36.0
w_out = (18.0 - r30) / 36.0
old_x = [-0.8611363115940526, -0.3399810435848563, 0.3399810435848563, 0.8611363115940526]
old_w = [0.3478548451374538, 0.6521451548625461, 0.6521451548625461, 0.3478548451374538]
new_x = [-x_out, -x_in, x_in, x_out]
new_w = [w_out, w_in, w_in, w_out]
sx, sw = special.roots_legendre(4)
for i in range(4):
    row(f"node {i} closed form vs old literal", new_x[i], old_x[i], 2.3e-16)
    row(f"node {i} closed form vs SciPy roots_legendre", new_x[i], float(sx[i]), 2.3e-16)
for i in range(4):
    row(f"weight {i} closed form vs old literal", new_w[i], old_w[i], 2.3e-16)
    row(f"weight {i} closed form vs SciPy roots_legendre", new_w[i], float(sw[i]), 2.3e-16)
# P4'(x) = (140 x^3 - 60 x)/8; w = 2 / ((1 - x^2) P4'(x)^2)
for x, w in ((x_in, w_in), (x_out, w_out)):
    dp = (140 * x**3 - 60 * x) / 8
    row("weight from 2/((1-x^2) P4'^2)", 2 / ((1 - x * x) * dp * dp), w, 1e-15)

print("--- generator.cpp: SplitMix64 golden-ratio increment")
phi = (1 + math.sqrt(5)) / 2
from decimal import Decimal, getcontext
getcontext().prec = 60
phi_d = (1 + Decimal(5).sqrt()) / 2
gamma = int((Decimal(2) ** 64) / phi_d)
print(f"floor(2^64/phi) = {gamma:#018x}, code 0x9e3779b97f4a7c15, equal {gamma == 0x9E3779B97F4A7C15}")
print(f"0x9E3779B97F4A7C15 odd: {0x9E3779B97F4A7C15 & 1 == 1}")
salt = 0xD6E8FEB86659FD93
print("pink-row salts (k+1)*0xD6E8FEB86659FD93 mod 2^64 odd for k = 0..15:",
      [((k + 1) * salt) % 2**64 & 1 == 1 for k in range(16)])
print(f"0xA0761D6478BD642F odd {0xA0761D6478BD642F & 1 == 1}; 0xD1B54A32D192ED03 odd {0xD1B54A32D192ED03 & 1 == 1}")

print("--- generator.cpp: speech-shaped band-pass peak")
f = np.linspace(10, 5000, 2_000_001)
a = (f / np.hypot(f, 150.0)) / np.hypot(1.0, f / 500.0)
print(f"peak of |HP150 * LP500| at {f[np.argmax(a)]:.3f} Hz; sqrt(150*500) = {math.sqrt(75000):.3f} Hz")

print("--- lockin.cpp: Erlang(n,1) 0.99 quantiles: old literals, the commit's comments, SciPy, a Newton copy")
old = {1: 4.605170186, 2: 6.638352067, 3: 8.405947762, 4: 10.04512069}
cmt = {1: 4.605170186, 2: 6.638352068, 3: 8.405946915, 4: 10.04511751}


def erlang_newton(n, p):
    tail = 1.0 - p
    if n == 1:
        return -math.log(tail)
    x = -math.log(tail) + 1.8 * (n - 1)
    for _ in range(32):
        term, s = 1.0, 1.0
        for q in range(1, n):
            term *= x / q
            s += term
        ex = math.exp(-x)
        fval = ex * s - tail
        df = -ex * term
        if not abs(df) > 0.0:
            break
        step = fval / df
        x -= step
        if abs(step) <= 1e-14 * x:
            break
    return x


for n in (1, 2, 3, 4):
    ref = float(stats.gamma.ppf(0.99, n))
    newt = erlang_newton(n, 0.99)
    print(f"n={n}: SciPy {ref:.12f}  Newton copy {newt:.12f}  old literal {old[n]:.9f} (err {old[n]-ref:+.2e})  "
          f"comment {cmt[n]:.9f} (err {cmt[n]-ref:+.2e})  Newton-SciPy {newt-ref:+.1e}")
    # survival check at each value
    print(f"      Q(n, x) at old literal {special.gammaincc(n, old[n]):.12f}, at Newton value "
          f"{special.gammaincc(n, newt):.12f} (target 0.01)")

print("--- lockin.cpp: ENBW factors Gamma(n-1/2)/(4 sqrt(pi) Gamma(n))")
for n, g in ((1, 0.25), (2, 0.125), (3, 0.09375), (4, 0.078125)):
    v = math.gamma(n - 0.5) / (4 * math.sqrt(math.pi) * math.gamma(n))
    row(f"g[{n}]", v, g, 1e-16)

print("--- meters.cpp / measure.cpp: IEC 61672-1 Annex E pole frequencies from the stated formulas")
fr, fL, fH, fA = 1000.0, 10**1.5, 10**3.9, 10**2.45
D = math.sqrt(0.5)
b = (1 / (1 - D)) * (fr**2 + fL**2 * fH**2 / fr**2 - D * (fL**2 + fH**2))
c = fL**2 * fH**2
f1 = math.sqrt((-b - math.sqrt(b * b - 4 * c)) / 2)
f4 = math.sqrt((-b + math.sqrt(b * b - 4 * c)) / 2)
print(f"b = {b:.6e} (sign {'negative' if b < 0 else 'positive'}), b^2-4c = {b*b-4*c:.6e}")
f2 = (3 - math.sqrt(5)) / 2 * fA
f3 = (3 + math.sqrt(5)) / 2 * fA
for name, v, ref in (("f1", f1, 20.598997), ("f2", f2, 107.65265), ("f3", f3, 737.86223), ("f4", f4, 12194.217)):
    print(f"{name}: formula {v:.8f}  code {ref}  diff {v-ref:+.2e}  rel {(v-ref)/ref:+.1e}")


def a_db(fq, p):
    f1_, f2_, f3_, f4_ = p
    s = fq * fq
    return 20 * math.log10((f4_**2 * s * s) / ((s + f1_**2) * math.sqrt((s + f2_**2) * (s + f3_**2)) * (s + f4_**2)))


pc = (20.598997, 107.65265, 737.86223, 12194.217)
pf = (f1, f2, f3, f4)
A1000c, A1000f = a_db(1000, pc), a_db(1000, pf)
worst = max(abs((a_db(fq, pc) - A1000c) - (a_db(fq, pf) - A1000f)) for fq in np.geomspace(10, 20000, 2000))
print(f"A-weighting normalised at 1 kHz, code constants vs formula constants: max difference {worst:.2e} dB "
      f"over 10 Hz..20 kHz; A(1 kHz) before normalising {A1000c:+.6f} dB (code) {A1000f:+.6f} dB (formula)")

print("--- -3.0103 dB vs 10 log10(2)")
print(f"10*log10(2) = {10*math.log10(2):.10f}; 10^(-3.0103/20) = {10**(-3.0103/20):.12f}; 1/sqrt(2) = {1/math.sqrt(2):.12f}; "
      f"rel diff {(10**(-3.0103/20) - 1/math.sqrt(2))*math.sqrt(2):+.2e}")

print("--- pz_fit.cpp: hqr exceptional shift roots of l^2 - (3/2) s l + s^2")
r = np.roots([1, -1.5, 1.0])
print(f"roots {r}, |roots| {abs(r)}, (3 +/- j sqrt(7))/4 = {(3+1j*math.sqrt(7))/4}")
print(f"x*y - w with x=y=0.75 s, w=-0.4375 s^2: {0.75*0.75 + 0.4375} s^2")

print("--- pz_fit.cpp: expm Taylor remainder at ||A|| <= 1/4, degree 14 kept")
lead = 0.25**15 / math.factorial(15)
tail = sum(0.25**k / math.factorial(k) for k in range(15, 40))
print(f"(1/4)^15/15! = {lead:.3e}; full tail sum_k>=15 = {tail:.3e}; degree-13 truncation would leave {0.25**14/math.factorial(14):.3e}")
