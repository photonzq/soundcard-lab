import pathlib
p = pathlib.Path(r"frontend\checks\meters_page_check.js")
t = p.read_text(encoding="utf-8")
edits = [
    ('A.byId("mt-add-reading").value = "peak";\n', 'A.byId("mt-add-ch").value = "0";\nA.byId("mt-add-reading").value = "peak";\n'),
    ("ceq: -6.25,", "ceq: -6.24,"),
    ('check("Leq: the engine\'s C Leq (dB)", shown(level), -6.25, 0.05);', 'check("Leq: the engine\'s C Leq (dB, one digit)", shown(level), -6.2, 0.001);'),
]
for old, new in edits:
    assert t.count(old) == 1, old
    t = t.replace(old, new)
p.write_text(t, encoding="utf-8")
print("ok")
