"""Adds the impedance page to frontend/README.md: the tool that writes its equations, its three checks in the table,
a section on the page, and the commands of the checks.

    python edit_frontend_readme_impedance.py <path to frontend/README.md>"""
import sys
from pathlib import Path

p = Path(sys.argv[1])
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {old[:80]!r}")
    s = s.replace(old, new)


rep("| Tools | `frontend/tools/` | `make_colormaps.py`, which writes `colormaps.js` from matplotlib's colour-map tables |",
    "| Tools | `frontend/tools/` | `make_colormaps.py`, which writes `colormaps.js` from matplotlib's colour-map tables; "
    "`make_impedance_equations.js`, which writes `impedance_equations.js`, the impedance page's equations as MathML, "
    "with KaTeX (`node frontend\\tools\\make_impedance_equations.js <path to katex.min.js>`) |")
rep("`counters_reset_check.py`, `gateway_actions_check.py` |",
    "`counters_reset_check.py`, `gateway_actions_check.py`, `impedance_check.py`, `impedance_service_check.py`, "
    "`impedance_page_render_check.py` |")

section = """## The impedance page

Open [Impedance](http://127.0.0.1:8765/impedance) from any page's header. It measures a two-terminal device behind a
reference resistor $R$: input $U_1$ on the driven end, input $U_2$ on the node between $R$ and the device, the device to
ground for low impedances (the series mode) or $R$ to ground for high ones (the shunt mode). The plan is
[impedance_plan.md](../notes/framework/impedance_plan.md); the messages and routes are in `interfaces.md`, Section 13.1.

- **Fixture:** the mode with its connection drawn, the inputs, input 2's type (marked unused while the step that measures
  input 2 is used), the outputs, the drive level and $R$ (a resistance alone, with a capacitance in parallel or an
  inductance in series).
- **Calibration:** the load standard's value, then the thru, the open, the short and the load, each a stepped sweep
  with the same settings as the device's, with its age, the parameter it found and a warning when it looks wrong or
  was measured with other settings. Any step may be skipped; the correction's equation below greys the skipped terms,
  defines every symbol with its value at the cursor, and a warning names what the result then leaves out.
- **Sweep:** Measure device, then $|Z|$ and phase (the uncorrected result dashed), the representation chosen, the
  complex plane and every quantity at the cursor; flagged points are open circles. Save CSV, Save ZMA and Snapshot.
- **Spot frequency:** a tone and lock-in demodulators 7 and 8 give a live corrected reading with its mean and spread,
  a strip chart of one quantity over 30 s to 1 h, and the readings as CSV.
- **Calibration sets:** saved in the data folder's `impedance_sets`, loaded (optionally keeping the present thru),
  exported and imported as JSON files.

"""
rep("## The page\n", section + "## The page\n")

s = s.rstrip("\n") + """

```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\impedance_check.py
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\impedance_service_check.py
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\impedance_page_render_check.py
```

check the impedance page without the engine and without sound. The first recovers simulated devices through the
corrections of both modes, for every combination of skipped steps, and checks the interpolation, the representations,
the swap check, the flags and the files. The second runs the gateway's side with a stand-in for the engine's commands:
the sweeps of each step, a swapped step refused, calibration sets saved, loaded and imported, the files and the spot
mode. The third renders the page in a headless Edge with a fresh profile against a simulated fixture, operates its
controls and saves screenshots (`--out DIR`).
"""

out = s.replace("\n", "\r\n") if crlf else s
p.write_bytes(out.encode("utf-8"))
print(f"{p}: {len(raw)} -> {len(out)} characters")
