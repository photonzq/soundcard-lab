"""A one-off edit first typed inline: in ch25_numbers.py, the references of the factor sqrt(g^2 + (g - 1)^2) at
D = 3 dB and of the STI's bounds set to the digits the chapter now writes (2.0048, 2.2425; 0.0061, 0.0011, 0.0192,
0.0069 and 0.0035), after the first run found the design log's text rounding 2.2425 to 2.243 and 0.0035 to 0.004.

Usage, from the folder that holds ch25_numbers.py: python ch25_numbers_rounding.py
"""
p = "ch25_numbers.py"
t = open(p, encoding="utf-8").read()
edits = [
    ('check("g at D = 3 dB", g3, 2.005, 0.0005)', 'check("g at D = 3 dB", g3, 2.0048, 0.00005)'),
    ('check("the factor at D = 3 dB", fac3, 2.243, 0.0005)', 'check("the factor at D = 3 dB", fac3, 2.2425, 0.00005)'),
    ('check("bound, D = 1 dB, 10 s", bound(1, 10), 0.006, 0.0005)',
     'check("bound, D = 1 dB, 10 s", bound(1, 10), 0.0061, 0.00005)'),
    ('check("bound, D = 10 dB, 10 s", bound(10, 10), 0.001, 0.0005)',
     'check("bound, D = 10 dB, 10 s", bound(10, 10), 0.0011, 0.00005)'),
    ('check("bound, D = 1 dB, 1 s", bound(1, 1), 0.019, 0.0005)',
     'check("bound, D = 1 dB, 1 s", bound(1, 1), 0.0192, 0.00005)'),
    ('check("bound, D = 3 dB, 1 s", bound(3, 1), 0.007, 0.0005)',
     'check("bound, D = 3 dB, 1 s", bound(3, 1), 0.0069, 0.00005)'),
    ('check("bound, D = 10 dB, 1 s", bound(10, 1), 0.004, 0.0005)',
     'check("bound, D = 10 dB, 1 s", bound(10, 1), 0.0035, 0.00005)'),
]
for old, new in edits:
    if t.count(old) == 1:
        t = t.replace(old, new)
open(p, "w", encoding="utf-8").write(t)
print("updated")
