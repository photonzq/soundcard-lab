"""One-off corrections to the first draft of calibration_file_format.md after a second reading of the gateway's code
(a factor imported from CSV keeps the old meter readings, the offset's inputs are not cleared by another method, the
Calibration page's Save name, the reader's handling of Infinity, and smaller wording). Each replacement must match once,
so the script stops on the corrected note; it is kept as the record of the change.

    python apply_wording_fixes.py <path of calibration_file_format.md>
"""
from pathlib import Path
import sys
p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
def rep(old, new):
    global s
    n = s.count(old)
    assert n == 1, (n, old[:70])
    s = s.replace(old, new)
rep("""between values, for example that `low_hz` lies below `high_hz` or that `u1` and `u2` exist on the interface; a sweep
started with such settings is refused then, by the engine.""",
"""between values, for example that `low_hz` lies below `high_hz` or that `u1` and `u2` exist on the interface.""")
rep("""| `sample_rate` | integer or real, Hz, or null | The stream's sample rate; null with no engine running |""",
"""| `sample_rate` | integer, Hz, or null | The stream's sample rate; null with no engine running |""")
rep("""The correction
divides by the thru, so a common factor cancels as long as the steps and the device are measured in the same state,
but a step's `settings` do not record that state (Section 5.4).""",
"""The correction
divides by the thru, so a common factor cancels as long as the thru is used and the steps and the device are measured
in the same state, but a step's `settings` do not record that state (Section 5.4).""")
rep("""| `f` | list of reals, Hz | The sweep's frequencies, rising as the FRA measured them |""",
"""| `f` | list of reals, Hz | The sweep's frequencies, from `low_hz` to `high_hz` as the FRA measured them |""")
rep("""With Keep the thru, the thru is skipped""", """With Keep the present thru ticked, the thru is skipped""")
rep("""A step that is missing, null, false, 0, an empty object or an empty list is cleared.""",
"""A step that is missing, null, false, 0, an empty string, an empty object or an empty list is cleared.""")
rep("""is a set as the gateway saves it, made by""", """is a set in the form the gateway saves, with LF line ends, made by""")
rep("""Save writes the
calibration in force under the name given, or under the name it was loaded with, and records it in `current.txt`.""",
"""Save writes the
calibration in force under the name given or, when none is given, under its `name` field (read on Load, normally the
file's own name), and records that name in `current.txt`.""")
rep("""The gateway writes the outputs and inputs sorted by channel, one entry per channel.""",
"""The gateway keeps one entry per channel and inserts a new entry in channel order; a loaded file keeps its own order.""")
rep("""which on Apply sets""", """which sets, when the curve is applied (`do_action` in `calibration.cpp`),""")
rep("""(`calibration.cpp`, the curve's import), 93.98 dB being""", """93.98 dB being""")
rep("""The file records $L_\\mathrm{FS}$ and whichever of
$L_\\mathrm{cal}$ and $S$ it came from, but not the level read in the calibrator, so the reader takes `fs_spl_db` as it
is and does not compute it again.""",
"""The file holds the offset in force, `fs_spl_db`, which a reader
takes as it is. The inputs it came from are kept less strictly: Eq. (7) sets `l_cal_db`, Eq. (8) sets `s_v_per_pa` and
Eq. (9) the curve's `sensitivity_dbfs`, and none of them clears the others, so after a change of method the file can
hold inputs of an earlier offset; the level read in the calibrator is not kept at all.""")
rep("""| `l_cal_db` | inputs | real, dB SPL | The calibrator's level $L_\\mathrm{cal}$ when Eq. (7) gave the offset |
| `s_v_per_pa` | inputs | real, V/Pa | The microphone's sensitivity $S$ when Eq. (8) gave the offset |
| `date` | both | string or null | When the factor or the offset was last measured or entered, local time `YYYY-MM-DD HH:MM:SS` |""",
"""| `l_cal_db` | inputs | real, dB SPL | The calibrator's level $L_\\mathrm{cal}$ of the latest offset by Eq. (7) |
| `s_v_per_pa` | inputs | real, V/Pa | The microphone's sensitivity $S$ of the latest offset by Eq. (8) |
| `date` | both | string or null | When the factor or the offset was last measured or imported, local time `YYYY-MM-DD HH:MM:SS`; a value imported from CSV carries the CSV's own date text when it has one |""")
rep("""A factor entered by hand has no `v_dmm`, `a_fs` or `x_rms_fs`. The reader takes a number only from a JSON number; a
number given as text reads as absent.""",
"""`k_v_per_fs` is the factor in force. A factor imported from CSV replaces `k_v_per_fs` and `date` and leaves `v_dmm`,
`a_fs` and `x_rms_fs` as they were, so those may belong to an earlier reading and need not agree with $K$ by Eq. (5) or
(6); a reader must not compute $K$ again from them. The reader takes a number only from a JSON number; a number given
as text reads as absent.""")
rep("""The phase, when given, is kept and shown but the equaliser follows the gain only.""",
"""The phase, when given, is kept, but the equaliser follows the gain only.""")
rep("""A number field that is missing,
  null, not a number or not finite reads as absent (written back as null), except `f_cal_hz` and `tolerance_db`, which
  take 1000 and 0.1.""",
"""A number field that is missing,
  null, not a JSON number or `NaN` reads as absent and is written back as null; `Infinity` is read as such and also
  written back as null. `f_cal_hz` and `tolerance_db` take 1000 and 0.1 instead of any value that is not finite.""")
p.write_text(s, encoding="utf-8")
print("ok")
