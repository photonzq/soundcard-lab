r"""frontend/checks/generator_page_check.js: the check that the dialogs have no filter lines reads the page's markup the
check loaded at its start (html), instead of declaring it a second time. Keeps line endings.
Usage: python genrows_generator_check_html.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/checks/generator_page_check.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
old = """const html = fs.readFileSync(path.join(WEB, "generator.html"), "utf8");
check("the dialogs have no filter lines (1 = no t-filter, d-filter in the page)",
"""
new = """check("the dialogs have no filter lines (1 = no t-filter, d-filter in the page)",
"""
assert t.count(old) == 1
t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
