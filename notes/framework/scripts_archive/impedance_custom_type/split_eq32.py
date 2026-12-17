"""Eq. 32 of impedance_plan.md Section 9.4 split over two lines with aligned, in section9_4.md and in the plan, so that
it stays narrower than a preview pane. Run once from the repository root, after notes_raw_clear_settle.py."""
from pathlib import Path
old = ("$$\n"
       "e^{-t/\\tau}\\sum_{k=0}^{3}\\frac{(t/\\tau)^k}{k!}\\bigg|_{t = 5\\tau} = e^{-5}\\left(1 + 5 + 12.5 + 20.83\\right) = 0.006738 \\times 39.33 = 0.265\n"
       "\\tag{32}\n"
       "$$\n")
new = ("$$\n"
       "\\begin{aligned}\n"
       "e^{-t/\\tau}\\sum_{k=0}^{3}\\frac{(t/\\tau)^k}{k!}\\bigg|_{t = 5\\tau} &= e^{-5}\\left(1 + 5 + 12.5 + 20.83\\right) \\\\\n"
       "&= 0.006738 \\times 39.33 = 0.265\n"
       "\\end{aligned} \\tag{32}\n"
       "$$\n")
for path in ["notes/framework/scripts_archive/impedance_custom_type/section9_4.md", "notes/framework/impedance_plan.md"]:
    p = Path(path)
    raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"; t = raw.replace("\r\n", "\n")
    assert t.count(old) == 1, path
    p.write_bytes(t.replace(old, new).replace("\n", nl).encode("utf-8"))
    print(path, "split")
