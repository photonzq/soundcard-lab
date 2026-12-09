r"""genrows_genfilter_check.py, before it ran: the check of the converted row's place made plain (tone1, tone3, tone2).
Usage: python genrows_genfilter_check_revise.py <repository root>"""
import pathlib
import sys
p = pathlib.Path(sys.argv[1]) / "notes/framework/scripts_archive/frontend_edits/genrows_genfilter_check.py"
t = p.read_text(encoding="utf-8")
old = '''    check_true("  the row in source0's place, which is hidden now", rows() == ["tone0", "tone1", "tone2", "tone3", "fra"]
               and gw._gen_state()["added"] == ["tone1", "tone3", "source0"][:0] + ["tone1", "tone3", "tone2"]
               or rows() == ["tone0", "tone1", "tone3", "tone2", "fra"], str(rows()))
'''
new = '''    check_true("  the row in source0's place (added tone1, tone3, source0 before), source0 hidden now",
               rows() == ["tone0", "tone1", "tone3", "tone2", "fra"], str(rows()))
'''
assert t.count(old) == 1
t = t.replace(old, new)
p.write_text(t, encoding="utf-8", newline="\n")
print("ok")
