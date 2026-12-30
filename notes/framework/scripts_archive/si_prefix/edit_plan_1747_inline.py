"""Turns Section 174.7's unnumbered display equation into inline math and drops the sentence about its number."""
p = "framework_plan.md"
t = open(p, encoding="utf-8", newline="").read()
old = r"""and the prefix is taken relative to it: the number $x$ typed then a prefix of power $p$ in a field whose unit is
$10^{u}$ of the base unit reads

$$
x' = x \cdot 10^{\,p - u},
$$

formed, as before, from the decimal text with its exponent shifted by $p - u$. So"""
new = r"""and the prefix is taken relative to it: the number $x$ typed then a prefix of power $p$ in a field whose unit is
$10^{u}$ of the base unit reads $x' = x \cdot 10^{p - u}$, formed, as before, from the decimal text with its exponent
shifted by $p - u$. So"""
old2 = """The equation above carries no number of its own: Section 174 was written without equations, and this late subsection
adds no numbered item.

"""
for a, b in ((old, new), (old2, "")):
    assert t.count(a) == 1, a[:60]
    t = t.replace(a, b)
open(p, "w", encoding="utf-8", newline="").write(t)
print("ok")
