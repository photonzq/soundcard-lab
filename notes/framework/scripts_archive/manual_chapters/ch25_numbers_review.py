"""A one-off edit first typed inline: ch25_numbers.py given the numbers that Chapter 25 gained from the review against
the notes and sources: the filters' attenuation at the next base-10 centre (Omega 2.1205; 19.6, 45.7 and 52.2 dB for
orders 3, 7 and 8), the factor (4 alpha_k / (beta_{k-1} + beta_k))^2 by which an octave's MTI must lie below its
neighbours' before the STI's derivative passes -alpha_k (9.7 at 250 Hz, 16 at 125 Hz, 454 at 2 kHz), and 20 pi / ln 10
to three decimals, 27.288.

Usage, from the folder that holds ch25_numbers.py: python ch25_numbers_review.py
"""
p = "ch25_numbers.py"
t = open(p, encoding="utf-8").read()
old = 'check("order 7 at the next centre (dB)", 10 * math.log10(1 + omega ** 14), 45.9, 0.05)\n'
new = old + (
    'omega_b10 = (10 ** 0.3 - 10 ** -0.3) / ratio  # the next base-10 centre, 10^0.3 f_m\n'
    'check("Omega at the next base-10 centre", omega_b10, 2.1205, 0.00005)\n'
    'check("order 3 there (dB)", 10 * math.log10(1 + omega_b10 ** 6), 19.6, 0.05)\n'
    'check("order 7 there (dB)", 10 * math.log10(1 + omega_b10 ** 14), 45.7, 0.05)\n'
    'check("order 8 there (dB)", 10 * math.log10(1 + omega_b10 ** 16), 52.2, 0.05)\n')
if t.count(old) == 1 and "omega_b10" not in t:
    t = t.replace(old, new)
old2 = ('check("the largest sum, MTI 1 but 0 at 250 Hz", sum(alpha) - 0.127 - (sum(beta) - 0.085 - 0.078), 1.036, '
        '1e-9)\n')
new2 = old2 + (
    '# the factor by which an octave\'s MTI must lie below both neighbours\' for |dSTI/dMTI_k| to exceed alpha_k\n'
    'beta_side = [beta[0]] + [beta[k - 1] + beta[k] for k in range(1, 6)] + [beta[5]]\n'
    'ratios = [(4 * a / b) ** 2 for a, b in zip(alpha, beta_side)]\n'
    'check("that factor at 250 Hz, the least", ratios[1], 9.7, 0.05)\n'
    'check("  the least of the seven", min(ratios), 9.7, 0.05)\n'
    'check("  the least of the others (125 Hz)", ratios[0], 16, 0.5)\n'
    'check("  the largest (2 kHz)", max(ratios), 454, 0.5)\n')
if t.count(old2) == 1 and "beta_side" not in t:
    t = t.replace(old2, new2)
old3 = 'check("27.29 / 20 (dB per period)", k / 20, 1.3644, 0.00005)\n'
new3 = ('check("20 pi / ln 10 to three decimals", k, 27.288, 0.0005)\n'
        'check("27.288 / 20 (dB per period)", k / 20, 1.3644, 0.00005)\n')
if t.count(old3) == 1:
    t = t.replace(old3, new3)
open(p, "w", encoding="utf-8").write(t)
print("updated")
