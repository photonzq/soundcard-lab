r"""frontend/checks/genfilter_check.py: the gateway's own output slot again after the disconnect.
Usage: python genfilter_check_disconnect.py <repository root>"""
import pathlib
import sys
p = pathlib.Path(sys.argv[1]) / "frontend/checks/genfilter_check.py"
t = p.read_text(encoding="utf-8")
old = '    gw2._disconnect("engine gone")\n'
new = ('    gw2._disconnect("engine gone")\n'
       '    del gw2._output_slot  # the gateway\'s own again: without the engine\'s state record, no output\n')
assert t.count(old) == 1
t = t.replace(old, new)
p.write_text(t, encoding="utf-8", newline="\n")
print("ok")
