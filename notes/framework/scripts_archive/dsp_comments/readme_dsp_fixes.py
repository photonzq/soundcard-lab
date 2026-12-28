"""The rows of the fixes' scripts, after zoom_template_comments.py's row, in the scripts index. Refuses unless the
anchor occurs once; keeps the index's line ends. Argument: the index's path.
"""
import sys

p = sys.argv[1]
t = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in t else "\n"
key = "| `dsp_comments/zoom_template_comments.py` |"
if t.count(key) != 1 or "dsp_comments/fix_int16_rail.py" in t:
    sys.exit("refused: the anchor row is not there once, or the rows are already there")
start = t.index(key)
end = t.index(nl, start) + len(nl)
rows = [
    "| `dsp_comments/fix_int16_rail.py` | The record of the fix that gives the clip test of a measured window and the "
    "automatic level's share of clipped samples the input's sample format (`sample_at_full_scale` in `sample.h`): the "
    "FRA run's `input_format` set by `engine_main.cpp`, the gateway's sweep reading the capture's format; with the 16-bit "
    "checks in `dsp_checks.cpp`. Run from the repository root. | Historical |",
    "| `dsp_comments/fix_phase_casts.py` | The out-of-range conversions to 64-bit phases fixed: `phase_of_rad` (lock-in, "
    "feedback), `phase_of` (generator) and the PLL's start phase take a fraction outside [0, 1) as 0; the PLL's "
    "correction is clamped into (-1/2, 1/2) cycle per frame (a NaN gives none); the PLL's start frequency must lie below "
    "fs / 2. Run from the repository root. | Historical |",
    "| `dsp_comments/fix_nan_codes.py` | A NaN sample written to an integer device format gives the code 0 (`sample.cpp`), "
    "where it reached an undefined conversion. Run from the repository root. | Historical |",
    "| `dsp_comments/fix_trigger_step.py` | The generator trigger's next search starts at frame floor(tt) + 1, where "
    "tt + 1e-6 rounded back to tt after 2^34 frames and repeated triggers. Run from the repository root. | Historical |",
    "| `dsp_comments/fix_pass_ramp.py` | `pass_set_ramp_max`: the pass-through's ramp cap set to the generator queue's "
    "ramp whenever the output opens, where it stayed at 240 frames until a code 44. Run from the repository root. "
    "| Historical |",
    "| `dsp_comments/fix_live_lockin_buffer.py` | The lock-in stream's frames go into a buffer allocated once with the "
    "lock-in's outputs, where `lockin_run` allocated a vector at every batch; a doubled `scope_on` assignment removed. "
    "Run from the repository root. | Historical |",
    "| `dsp_comments/build_engine_checks.ps1` | Builds the engine and its diagnostics in the msvc-release preset with "
    "Visual Studio's tools, counts the compiler's warnings, and runs the eleven diagnostics that `build.ps1 -RunChecks` "
    "runs. Argument: `-Root`, the repository root. | Check |",
    "| `dsp_comments/readme_dsp_fixes.py` | These rows. Argument: this index's path. | Historical |",
]
t = t[:end] + nl.join(rows) + nl + t[end:]
with open(p, "w", encoding="utf-8", newline="") as f:
    f.write(t)
print("rows added")
