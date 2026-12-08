import sys
import site; sys.path.append(site.getusersitepackages())  # PyMuPDF is installed in the user site
import re, pymupdf
path = sys.argv[1]
terms = sys.argv[2:]
d = pymupdf.open(path)
print("pages", d.page_count)
for i in range(d.page_count):
    t = d[i].get_text()
    hits = [k for k in terms if re.search(k, t, re.I)]
    if hits:
        first = t.strip().split("\n")[:2]
        print(i, hits, "|", " / ".join(first)[:90])
