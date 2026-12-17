import sys
p = sys.argv[1]
t = open(p, encoding="utf-8", newline="").read()
reps = [
("""                this.owned = (this.owned || []).concat(parse(text));
                this.inserted""", """                this.owned = (this.owned || []).concat(parse(text));
                this.markup = (this.markup || "") + text;
                this.inserted"""),
("""                this.html = v;
                this.owned""", """                this.html = v;
                this.markup = v;
                this.owned"""),
("""          yes(boxes.every(k => F["pre-sec-" + k] && F["pre-sec-" + k].checked) && !F["pre-sec-bad key"] &&
              /Audio interface[\\s\\S]*Generator[\\s\\S]*Lock-in[\\s\\S]*zzz/.test(F["pre-sections"].html || "") ||
              boxes.every(k => F["pre-sec-" + k] && F["pre-sec-" + k].checked)), 1, 0);""",
 """          yes(boxes.every(k => F["pre-sec-" + k] && F["pre-sec-" + k].checked) && !/bad key/.test(sectionsText(F)) &&
              /Audio interface[\\s\\S]*Generator[\\s\\S]*Lock-in[\\s\\S]*zzz/.test(sectionsText(F))), 1, 0);"""),
("""          yes([...logged, ""].length > 0 && /E2x2""", """          yes(/E2x2"""),
("""    const F = R.elements;
""", """    const F = R.elements;
    const sectionsText = E => E["pre-sections"].markup || "";
"""),
]
for a, b in reps:
    a2, b2 = a.replace("\n", "\r\n"), b.replace("\n", "\r\n")
    if t.count(a2) == 1: t = t.replace(a2, b2)
    elif t.count(a) == 1: t = t.replace(a, b)
    else: sys.exit("not found once: " + a[:60])
open(p, "w", encoding="utf-8", newline="").write(t)
print("ok")
