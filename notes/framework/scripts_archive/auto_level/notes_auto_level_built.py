r"""The automatic level as built: framework_plan.md Section 143.8 appended after 143.7 (no new numbers); interfaces.md
the results layout's version 13, the fra slot's two rows, Section 13.1's calibration sets holding auto_level, Section
13.11 inserted after Section 13.10, and Section 26.3's paragraph on the automatic level after the refinement's;
preset_file_format.md the auto_level rows of Sections 7.7 to 7.9. Runs after notes_auto_level_overflow_choice.py;
each file keeps its line endings.

Usage: python notes_auto_level_built.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402


def load(p):
    raw = p.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def save(p, s, crlf):
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def once(s, old, new, what):
    if s.count(old) != 1:
        raise SystemExit(f"{what}: found {s.count(old)} times")
    return s.replace(old, new)


def bullet(text):
    """A bullet wrapped at 120 columns, its continuation lines indented by two spaces."""
    lines = wrap_md(text, width=118).split("\n")
    return "\n".join(["- " + lines[0]] + ["  " + line for line in lines[1:]])


root = Path(sys.argv[1])
plan_p = root / "notes" / "framework" / "framework_plan.md"
iface_p = root / "notes" / "framework" / "interfaces.md"
preset_p = root / "notes" / "framework" / "preset_file_format.md"
plan, plan_crlf = load(plan_p)
iface, iface_crlf = load(iface_p)
preset, preset_crlf = load(preset_p)
if "### 143.7" not in plan or "### 143.8" in plan or "### 13.11" in iface:
    raise SystemExit("143.7 missing, or 143.8 or 13.11 there already")

# ---- framework_plan.md, Section 143.8 ---------------------------------------------------------------------------------
LAST = ("- **A point that still overflows at its last measurement is left out of the result**, with no value, noted as "
        "clipped,\n  and the run goes on to the next point.\n")
B = [
    "**The rule** (`engine/src/auto_level.h`, which the gateway compiles too). Each measurement of a point counts as a "
    "try. A window in which an input, held or not, reaches full scale ($|x| \\geq 0.99999$) is an overflow: the "
    "input's level is taken from its share at full scale (Eq. 525), the drive is lowered to the level of Eq. 523 from "
    "it, never raised, and the lowering sets no direction; at the point's last try the point is left out (mark 4). "
    "Otherwise the point is kept in the band when the level held lies within the target $\\pm$ the band and the other "
    "input at or under its ceiling (mark 0); kept at a ceiling when the level of Eq. 523 under both ceilings differs "
    "from the drive by less than 0.05 dB (mark 1); kept when the change would turn back from the point's last one "
    "(mark 2); kept at its last try (mark 3); and measured again at the level of Eq. 523 in every other case. The tries "
    "are at most the count set, or 200 where the count is 0, so that every point ends. The next point starts from the "
    "level of Eq. 523 that the last try gave, as HP's analysers carry the level from point to point.",
    "**The engine.** Code 22, `FRA_AUTO_LEVEL`, sets the next stepped run's automatic level as code 89 sets its "
    "refinement: the next FRA start takes it, whether or not that start runs. With it on, the run measures one point "
    "at a time, each a pass of one step at its own drive with no silence before it, posted only after the point before "
    "has been measured; the 1 kHz point of a normalized run and the points the refinement adds are measured so too, a "
    "point added starting from the drive of the nearest column. The stepped table has two rows more (results layout "
    "version 13): the drive each point was measured at, in dBFS, and its mark, NaN without the automatic level; a run "
    "without it writes its level into the drive row. A start is refused when the drive's ceiling lies above the "
    "output's level limit, when the reference input or the difference is held without a reference input, and for "
    "more than 16000 points.",
    "**The gateway.** The FRA start's `auto_level` and the Impedance page's settings send code 22 right before code "
    "70 (code 89 between them when the refinement is on); an engine without code 22 refuses the start by name. The "
    "kept FRA form, the Impedance page's settings and its fixture calibration sets, and the presets of the three pages "
    "hold the settings; the FRA CSV gains the columns `drive_dbfs` and `auto_level_mark`. The Sweeps runner, with the "
    "automatic level on, sweeps the frequencies at one level, the start, whatever levels were asked, and holds the "
    "response or the reference input; the rule of no overflow takes the place of the stop at clipping, a point left "
    "out keeps no values and is noted as clipped, each point carries its mark, the readings name no level, the end "
    "message counts the points left out, and the output limits are judged at the drive's ceiling.",
    "**The pages.** A gear beside the level field opens the popup (`frontend/web/auto_level_ui.js`): the tick box On, "
    "the input held, the target, the band, the two ceilings, the start and the measurements of a point, each with its "
    "information icon. Its four dBFS fields carry `data-negative-level` (Section 124). While it is on, the level field "
    "shows Auto, greyed, in its own place, its value kept; on the Sweeps page both level fields show Auto and the "
    "level step is greyed. The popup opens with the focus on its tick box, so that no information bubble opens with "
    "it. The FRA page draws each point's drive in a Drive level panel, with a ring in the warning colour on each point "
    "kept outside the band and a dot in the error colour on a point left out, names the mark at the cursor, gives the "
    "drives' range in the result bar, and writes the drive and the mark into its CSV. The Sweeps page draws the drive "
    "as the quantity Drive level, shown for a sweep made with the automatic level, rings the marked points there, "
    "names the inner sweep Automatic level, and writes the mark into its CSV after `stopped_by`.",
    "**Not built.** The Impedance page shows Auto and holds the settings, but it draws no drive: its result does not "
    "carry the drive and the marks of the FRA rows it is computed from.",
    "**Checks.** `dsp_checks` (the rule, and seven runs of the stepped sine through the worker's loop, 1050 checks in "
    "all) and `command_checks`; the gateway's `fra_check` (223), `impedance_check` (2160; its reference data with the "
    "new settings, `scripts_archive/auto_level/reference_impedance_auto_level.py`), `sweep_check` (269: a flat device, "
    "a peak of +20 dB that overflows the drive carried there twice before the point lies in the band, one try a "
    "point, the reference input held at the ceiling, the level off, the refusals) and `preset_check`; the page checks "
    "of the FRA, Sweeps and Impedance pages; and `frontend/checks/auto_level_render_check.py` in a headless Edge (the "
    "gear on the level field's line, the popup, the Auto fields in the level fields' places, the settings sent, the "
    "Drive level panel and its cursor).",
]
SECTION = ("\n### 143.8 The automatic level as built\n\n" +
           wrap_md("The automatic level runs as the user chose in Section 143.7, design A: in the engine's stepped "
                   "sine for the FRA and Impedance pages, and in the gateway's sweeper for the Sweeps page.") +
           "\n\n" + "\n".join(bullet(b) for b in B) + "\n")
plan = once(plan, LAST, LAST + SECTION, "the end of 143.7")
plan = once(plan, "sine, the settings as cases and the questions. Nothing is built.",
            "sine, the settings as cases and the questions; Sections 143.7 and 143.8 give the user's choices and what was "
            "built.", "the intro's last sentence")

# ---- interfaces.md ----------------------------------------------------------------------------------------------------
iface = once(iface, "version 12 added slot 12, `zoom`, after the others, Section 40.1). The current version is 12 |",
             "version 12 added slot 12, `zoom`, after the others, Section 40.1; version 13 gave the `fra` slot two rows "
             "more, the drive of each point and the automatic level's mark, Section 13.11). The current version is 13 |",
             "the layout's versions")
iface = once(iface, """The `fra` slot of kind 3 stores eleven float32 rows (`kFraRows`): frequency (Hz), gain (dB), wrapped phase
(degrees), H2 gain, H2 phase, coherence, THD (dB), the 2nd, 3rd and 4th harmonics (dBc), and the signal-to-noise
ratio of the point (dB; framework_plan.md, Section 45.2: the response over the variance of its own estimate, from
the scatter of the measuring window's segments, -30 dB where no response stands above the noise). In two-channel""",
             wrap_md(
    "The `fra` slot of kind 3 stores thirteen float32 rows (`kFraRows`): frequency (Hz), gain (dB), wrapped phase "
    "(degrees), H2 gain, H2 phase, coherence, THD (dB), the 2nd, 3rd and 4th harmonics (dBc), the signal-to-noise "
    "ratio of the point (dB; framework_plan.md, Section 45.2: the response over the variance of its own estimate, from "
    "the scatter of the measuring window's segments, -30 dB where no response stands above the noise), the drive the "
    "point was measured at (dBFS, the stimulus's peak), and how the automatic level ended the point (Section 13.11; NaN "
    "without it).") + " In two-channel", "the fra slot's rows")
iface = once(iface, "  when saved), `cfg` (the mode, the inputs, the input type, the outputs, the level, the sweep, `r`, `std`, `skip`,\n"
                    "  `interp`) and `steps`",
             "  when saved), `cfg` (the mode, the inputs, the input type, the outputs, the level, the sweep, `r`, `std`, `skip`,\n"
             "  `interp`, `auto_level`) and `steps`", "the sets' cfg")

H = "### 13.11 Automatic level of the stepped sine\n\n"
P = [
    "The stepped sine can set each point's drive from what the point measured, holding one input at a target, as "
    "HP's dynamic signal analysers set their source level; `framework_plan.md`, Section 143, designs it and Section "
    "143.8 says what was built.",
    "**The page's message.** The start message (`{type: \"fra\", action: \"start\", ...}`) carries `auto_level`, an "
    "object `{on, hold, target_dbfs, band_db, ceiling_dbfs, other_ceiling_dbfs, start_dbfs, tries}` whose fields are "
    "each optional, a missing one taking the default of `engine/src/auto_level.h` (off, `\"response\"`, -1, 2, -0.5, "
    "-0.5, -15.5, 4). `hold` is `\"response\"`, `\"reference\"` or `\"difference\"`, the reference input less the "
    "response input; the levels are in dBFS from -200 to 0, `band_db` lies above 0 and at most 40, `start_dbfs` at or "
    "under `ceiling_dbfs`, and `tries` is a whole number from 0 (no count) to 100. A stepped start with `on` true sends "
    "code 22, then code 89 when the refinement is on, then code 70, whose level is then `start_dbfs`. Settings of the "
    "wrong kind, or out of range while `on` is true, refuse the start with \"Invalid auto level settings.\" before "
    "anything is sent; settings that are off refuse nothing. An engine that does not know code 22 (result code 5) "
    "refuses the start with \"This engine has no auto level.\". A swept start ignores `auto_level`.",
    "**Code 22**, `FRA_AUTO_LEVEL`: `args[0]` the target (dBFS), `args[1]` the band ($\\pm$ dB), `args[2]` the drive's "
    "ceiling (dBFS), `args[3]` the other input's ceiling (dBFS), `args[4]` the first point's drive (dBFS); `iargs[0]` "
    "bit 0 on, `iargs[1]` what is held (0 the response input, 1 the reference input, 2 their difference), `iargs[2]` "
    "the measurements of a point at most (0: no count). It sets the automatic level for the next FRA start only (code "
    "70 or 73), which takes it whether or not that start is refused. Refused with result code 3, \"Auto level settings "
    "invalid.\", for a setting out of range while on. A start that takes it is refused with \"Auto level needs a "
    "reference.\" when the reference input or the difference is held without a reference input, \"Drive ceiling above "
    "the limit.\" when the ceiling lies above the output's level limit, and \"Too many points for auto level.\" for "
    "more than 16000 points.",
    "**The run.** One point at a time: each try of a point is a pass of one step at its own drive, posted after the "
    "try before has been measured, with the run's settle, dwell and ramps and no silence before it. The rule of "
    "`framework_plan.md`, Section 143.8, decides after each try whether the point is kept, measured again or left out. "
    "A window in which the response or the reference input reaches full scale ($|x| \\geq 0.99999$) never ends a run "
    "with the automatic level on; it lowers the drive instead. The next point starts from the drive the last try "
    "called for; a point the refinement adds starts from the drive of the nearest point measured. The status command's "
    "total grows by one at each try past a point's first.",
    "**The result.** Rows 11 and 12 of the stepped table (Section 13): the drive each point was measured at, and its "
    "mark, 0 kept in the band, 1 kept at a ceiling (the drive's, or the level that puts the other input at its own), 2 "
    "kept where the correction turned back, 3 kept at the count of measurements, 4 left out, its input still at full "
    "scale at its last try, the point's other rows then missing. A run without the automatic level writes its level "
    "into row 11 and leaves row 12 missing. The gateway's `fra_result` carries the rows; its CSV names them "
    "`drive_dbfs` and `auto_level_mark`.",
    "**The Impedance page.** Its settings (`{type: \"impedance\", action: \"settings\", auto_level}`) carry the same "
    "object, merged into the page's own and taken only when the whole is valid; its `hold` defaults to "
    "`\"difference\"`, $U_1 - U_2$, the voltage across the reference resistor, so that the device is measured at a "
    "constant current. Each Measure sends code 22 before code 70; a refusal of code 22 is named in the step's row "
    "(\"This engine has no auto level.\", or \"The auto level was refused: \" and the engine's reply). The state's "
    "`impedance.cfg.auto_level` and the fixture calibration sets' `cfg` hold it.",
    "**The kept forms and the presets.** The store's `fra_settings.auto_level` (defaults in "
    "`gateway/src/state_defaults.inc`), `impedance.cfg.auto_level` and `sweep_settings.auto_level` hold the pages' "
    "settings; a preset's FRA, Sweeps and Impedance sections carry `auto_level` (`preset_file_format.md`, Sections 7.7 "
    "to 7.9).",
    "**The pages.** A gear beside the level field opens the popup of the settings (`frontend/web/auto_level_ui.js`; not "
    "modal, Close and Escape shut it), the tick box On first; while it is on, the level field shows Auto, greyed, its "
    "value kept. The FRA page draws rows 11 and 12 in its Drive level panel (Section 143.8). Checks: `dsp_checks`, "
    "`gateway/checks/fra_check.cpp`, `impedance_check.cpp`, `sweep_check.cpp`, the pages' checks and "
    "`frontend/checks/auto_level_render_check.py`.",
]
SECTION_13_11 = H + "\n\n".join(wrap_md(p) for p in P) + "\n\n"
iface = once(iface, "## 14. Requests from the front end to the engine: averaging and the cross-spectrum",
             SECTION_13_11 + "## 14. Requests from the front end to the engine: averaging and the cross-spectrum",
             "Section 14's heading")

SWEEP_REFINE_END = ("page's settings, and the presets carry them (`preset_file_format.md`, Section 7.8). The page has the tick box and the\n"
                    "gear below Dwell.\n")
SWEEP_AUTO = wrap_md(
    "**The automatic level** (framework_plan.md, Sections 143.7 and 143.8). The start message's `auto_level`, with the "
    "fields and defaults of Section 13.11 and `hold` `\"response\"` or `\"reference\"` (`\"difference\"` is refused, "
    "and so is `\"reference\"` without a reference input): with `on` true the sweep is one of frequency at one level, "
    "the start's, whatever `levels` asks. Each step is measured until the rule of `engine/src/auto_level.h` ends it, "
    "the stimulus set again at each try; the next step starts from the drive the last try called for, a step the "
    "refinement inserts from the drive of its nearest measured neighbour on $\\ln f$. A window in which the response or "
    "the reference input reaches full scale ($|x| \\geq 0.99999$) is never kept, the stop at clipping does not apply, "
    "and a step still overflowing at its last try is kept with no values and `clipped` true. Each point's `level_dbfs` "
    "is the drive it was measured at, and it carries `auto_level_mark` (0 to 4, as row 12 of Section 13.11), which "
    "the points of a sweep without the automatic level lack; the readings' `level_dbfs` is null; the end message "
    "counts the steps left out; the output limits are judged at the drive's ceiling; the result's `settings` repeat "
    "`auto_level`. The store's `sweep_settings.auto_level` keeps the page's settings, and the presets carry them. The "
    "page has the gear beside Start level; while it is on, both level fields show Auto and the step is greyed; it "
    "draws the drive as the quantity Drive level, and its CSV has the column `auto_level_mark` after `stopped_by`.") + "\n"
iface = once(iface, SWEEP_REFINE_END, SWEEP_REFINE_END + "\n" + SWEEP_AUTO, "Section 26.3's refinement paragraph")

# ---- preset_file_format.md --------------------------------------------------------------------------------------------
ROW = ("| `auto_level` | The automatic level (framework_plan.md, Section 143.7; interfaces.md, Section {sec}): `{{on, hold, "
       "target_dbfs, band_db, ceiling_dbfs, other_ceiling_dbfs, start_dbfs, tries}}`, `hold` {holds} |\n")
FRA_REFINE = ("| `refine` | The automatic refinement (framework_plan.md, Section 108.10; interfaces.md, Section 13.7): `{on, "
              "threshold_db, finest, k, cap, phase, phase_deg, trend}` |\n")
preset = once(preset, FRA_REFINE, FRA_REFINE + ROW.format(sec="13.11", holds='`"response"` or `"reference"`'),
              "the FRA section's refine row")
i = preset.index("### 7.8 Sweeps")
j = preset.index("### 7.9 Impedance")
sweeps = preset[i:j]
line_start = sweeps.index("| `refine` |")
line_end = sweeps.index("\n", line_start) + 1
sweeps = sweeps[:line_end] + ROW.format(sec="26.3", holds='`"response"` or `"reference"`') + sweeps[line_end:]
preset = preset[:i] + sweeps + preset[j:]
TS = ("| `ts` | `{method, fit_mode, re_ohm, diameter_mm, sd_cm2, added_mass_g, box_volume_l}`: `method` `\"free\"`, "
      "`\"mass\"` or `\"box\"`; `fit_mode` `\"model\"` or `\"three_point\"` |\n")
preset = once(preset, TS, ROW.format(sec="13.11", holds='`"difference"` (the default: the current, $U_1 - U_2$), '
                                                       '`"response"` ($U_2$) or `"reference"` ($U_1$)') + TS,
              "the Impedance section's ts row")

# ---- calibration_file_format.md: the sets' cfg (Table 3 and the example) ---------------------------------------------
cal_p = root / "notes" / "framework" / "calibration_file_format.md"
cal, cal_crlf = load(cal_p)
INTERP_ROW = ("| `interp` | string | How a step is interpolated onto the device's frequencies: `linear` or `pchip`, in $\\ln f$, "
              "real and imaginary parts apart | `linear` or `pchip`; else unchanged |\n")
cal = once(cal, INTERP_ROW, INTERP_ROW +
           "| `auto_level` | object | The automatic level of each sweep (framework_plan.md, Section 143.7; interfaces.md, "
           "Section 13.11): `on`, `hold` (`difference`, `response` or `reference`), `target_dbfs`, `band_db`, "
           "`ceiling_dbfs`, `other_ceiling_dbfs`, `start_dbfs`, `tries`; absent in a set saved before the automatic "
           "level | Each field given over the page's present one, all taken together only when valid (the ranges of "
           "interfaces.md, Section 13.11, while `on` is true); else unchanged |\n", "Table 3's interp row")
cal = once(cal, '  "skip": {"thru": false, "open": false, "short": false, "load": false},\n  "interp": "linear"\n },',
           '  "skip": {"thru": false, "open": false, "short": false, "load": false},\n  "interp": "linear",\n'
           '  "auto_level": {"on": false, "hold": "difference", "target_dbfs": -1.0, "band_db": 2.0, "ceiling_dbfs": -0.5,\n'
           '                 "other_ceiling_dbfs": -0.5, "start_dbfs": -15.5, "tries": 4}\n },', "the example's cfg")

save(plan_p, plan, plan_crlf)
save(iface_p, iface, iface_crlf)
save(preset_p, preset, preset_crlf)
save(cal_p, cal, cal_crlf)
print("plan 143.8, interfaces 10 / 13 / 13.1 / 13.11 / 26.3, presets 7.7 to 7.9, calibration format Table 3 written")
