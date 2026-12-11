"""Hand edit of the frozen reference data gateway/checks/data/impedance_formulas.json and impedance_service.json for
the renamed impedance texts (ui_audit.md, IMP-25 and IMP-34): each old wording replaced by the gateway's new one,
nothing else touched. Prints the count of each replacement per file."""
import re
import sys

TYPE_NAMES = {"mic": "Mic", "line": "Line", "instrument": "Instrument"}

for path in sys.argv[1:]:
    text = open(path, "rb").read().decode("utf-8")
    print(path)

    def count_replace(old, new):
        global text
        n = text.count(old)
        text = text.replace(old, new)
        print(f"  {n:3d} x {old!r} -> {new!r}")

    # the swap check (impedance_calc.cpp, imp_swap_check)
    count_replace("Input 1 and input 2 are swapped", "U1 and U2 are swapped")
    # the open's check (impedance_calc.cpp, imp_step_checks)
    pat = re.compile(r"the open finds input 2's resistance at ([^\"]*?), not within a factor ([^ ]+) of the "
                     r"([^\"]*?) stated for the (mic|line|instrument) input: check the input type and the wiring")
    text, n = pat.subn(lambda m: f"the open finds the resistance of U2's input at {m.group(1)}, not within a factor "
                                 f"{m.group(2)} of the {m.group(3)} stated for the type {TYPE_NAMES[m.group(4)]}: "
                                 "check the input type and the wiring", text)
    print(f"  {n:3d} x the open's check reworded")
    # the settings a step was measured with (impedance.cpp, differs and device_differs)
    for key, name in TYPE_NAMES.items():
        count_replace(f"\"input 2's type was {key}\"", f"\"U2's type was {name}\"")
    pat = re.compile(r"\"the input used as (U[12]) was (\d+)\"")
    text, n = pat.subn(lambda m: f"\"{m.group(1)} was input {int(m.group(2)) + 1}\"", text)
    print(f"  {n:3d} x 'the input used as Un was k' -> 'Un was input k+1'")
    # the CSV's comment line (impedance.cpp, header_lines)
    count_replace("; input 2: line; U1 input", "; U2's type: line; U1 input")
    count_replace("; input 2: mic; U1 input", "; U2's type: mic; U1 input")
    count_replace("; input 2: instrument; U1 input", "; U2's type: instrument; U1 input")
    # the sets' refusals (impedance.cpp, apply_set and set_import)
    count_replace("not a calibration set of this program", "not a fixture calibration set of this program")
    open(path, "wb").write(text.encode("utf-8"))
