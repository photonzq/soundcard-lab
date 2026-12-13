r"""The merge of main into the density view's branch: main had meanwhile taken Section 58 (Auto phase) and 59 of the plan,
Eqs. 233 to 235 and Table 115, so the density view becomes Section 60 with Eqs. 236 to 238 and Table 116 (Figure 158
stays). Resolves the two conflicts (app.js: main's legend lines kept with the density view's shifted offsets; the
plan: main's Sections 58 and 59, then Section 60) and renumbers this branch's own references to "Section 58" in the
files it changed, leaving main's. Run from the repository's root during the merge:

    python notes/framework/scripts_archive/spectrum_density/density_merge_renumber.py"""
import subprocess
from pathlib import Path

ROOT = Path.cwd()


def read(rel):
    return (ROOT / rel).read_bytes().decode("utf-8")


def write(rel, s):
    (ROOT / rel).write_bytes(s.encode("utf-8"))


# ---- app.js: the conflict -----------------------------------------------------------------------------------------------
s = read("frontend/web/app.js")
nl = "\r\n" if "\r\n" in s else "\n"
t = s.replace("\r\n", "\n")
a = t.index("<<<<<<< HEAD\n")
m = t.index("=======\n", a)
b = t.index(">>>>>>> origin/main\n", m)
theirs = t[m + len("=======\n"):b]
mine = t[a + len("<<<<<<< HEAD\n"):m]
legend = theirs[:theirs.index("        // Each row's levels in the units chosen")]
t = t[:a] + legend + mine + t[b + len(">>>>>>> origin/main\n"):]
write("frontend/web/app.js", t.replace("\n", nl))
print("app.js resolved")

# ---- the plan: the conflict, then the numbers ------------------------------------------------------------------------------
s = read("notes/framework/framework_plan.md")
nl = "\r\n" if "\r\n" in s else "\n"
t = s.replace("\r\n", "\n")
a = t.index("<<<<<<< HEAD\n")
m = t.index("=======\n", a)
b = t.index(">>>>>>> origin/main\n", m)
mine = t[a + len("<<<<<<< HEAD\n"):m]
theirs = t[m + len("=======\n"):b]
mine = mine.replace("## 58. The spectrum in density units", "## 60. The spectrum in density units")
mine = mine.replace("### 58.", "### 60.")
for old, new in (("233", "236"), ("234", "237"), ("235", "238")):
    mine = mine.replace(r"\tag{" + old + "}", r"\tag{" + new + "}")
    mine = mine.replace("Eq. " + old, "Eq. " + new).replace("Eq. (" + old + ")", "Eq. (" + new + ")")
mine = mine.replace("Table 115", "Table 116")
if not theirs.endswith("\n\n"):
    theirs = theirs.rstrip("\n") + "\n\n"
t = t[:a] + theirs + mine + t[b + len(">>>>>>> origin/main\n"):]
write("notes/framework/framework_plan.md", t.replace("\n", nl))
print("plan resolved")

# ---- "Section 58" in this branch's own changes -----------------------------------------------------------------------------
base = subprocess.run(["git", "merge-base", "HEAD", "origin/main"], capture_output=True, text=True).stdout.strip()
changed = subprocess.run(["git", "diff", "--name-only", base, "HEAD"], capture_output=True, text=True).stdout.split()
for rel in changed:
    if rel == "notes/framework/framework_plan.md" or not (ROOT / rel).is_file():
        continue
    s = read(rel)
    if "Section 58" not in s:
        continue
    main_has = subprocess.run(["git", "show", f"origin/main:{rel}"], capture_output=True, text=True,
                              encoding="utf-8", errors="replace").stdout.count("Section 58")
    if main_has:
        raise SystemExit(f"{rel}: main's own version mentions Section 58 {main_has} times; resolve by hand")
    write(rel, s.replace("Section 58", "Section 60"))
    print("renumbered", rel, s.count("Section 58"))
