"""The one-off edit of engine/src/asio_core.cpp made while design C was built (framework_plan.md, Sections 110.19 and
110.20), here as a script: asio_core_restart starts the delay-locked loop again (dll_on = false), so that a driver's
reset does not carry the old prediction of the callback times into the new sessions. The edit was first made through
the shell's standard input; this file repeats it, refusing if the function does not look as it did.

    python asio_core_restart_dll.py <repository root>
"""
import sys
from pathlib import Path

path = Path(sys.argv[1]) / "engine" / "src" / "asio_core.cpp"
text = path.read_text(encoding="utf-8")
old = "void asio_core_restart(AsioCore* c) {\n    c->have_pos = false;\n"
new = "void asio_core_restart(AsioCore* c) {\n    c->have_pos = false;\n    c->dll_on = false;\n"
if new in text:
    print("already there")
elif text.count(old) != 1:
    sys.exit("asio_core_restart does not begin as expected: nothing changed")
else:
    path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")
    print("asio_core_restart: dll_on = false added")
