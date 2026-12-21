r"""framework_plan.md Section 124 (a positive entry in a level field that takes only values at or under 0 dBFS is taken as
its negative: the user's request, the fields of Table 310 and those left out, how, the checks) appended at the plan's
end, and interfaces.md Section 9.11 (the rule as a contract of the pages) inserted after Section 9.10. Each file keeps
its line endings.

Usage: python notes_negative_levels.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402


def load(p):
    raw = p.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def save(p, s, crlf):
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


root = Path(sys.argv[1])
plan_p = root / "notes" / "framework" / "framework_plan.md"
iface_p = root / "notes" / "framework" / "interfaces.md"
plan, plan_crlf = load(plan_p)
iface, iface_crlf = load(iface_p)
if "\n## 124." in plan or "### 9.11" in iface:
    raise SystemExit("Section 124 or 9.11 there already")

S124 = r"""
## 124. A positive entry in a level field that takes only values at or under 0 dBFS is taken as its negative

The user asked that the level fields in dBFS, which take only values under 0, turn a positive entry into its negative before it is set, without a word, to save the keystroke of the minus sign, and that the field then show the negative value. Before, such a field kept a positive entry as typed: the browser marked it as out of range against the field's top of 0, and each page read it its own way. The FRA page, for one, held 20 at its top, 0 dBFS, the full-scale level (`levelDbfs` in `fra.js` clamps to the field's range), where the user had meant $-20$ dBFS.

### 124.1 The fields: a level in dBFS whose largest allowed value is 0 or less

A field counts when it sets a level in dBFS and its largest allowed value, the input's `max`, is 0 or less. Table 310 lists the ten. On the Generator page and the FRA page a level field can show dBV or dBu instead, by the Units list; its top is then 0 dBFS plus the output's offset (`levelConv` in `generator.js`, `syncLevelFields` in `fra.js`), and where that top lies above 0, a positive level is a valid one and stays as typed. The rule follows the top the field has at the moment of the entry, so that it holds in both cases.

*Table 310. The level fields that take a positive entry as its negative, each marked `data-negative-level`: the page, the field, its label, its largest allowed value, and whether the Units list can move that top.*

| Page | Field | Label | Largest value | Top moved by the units |
|---|---|---|---|---|
| Main page | `level` | Peak level (dBFS), tone 1 | 0 | No |
| Main page | `src-level` | Peak level (dBFS), a source | 0 | No |
| Generator | `t-level` | Peak level (dBFS), the tone dialog | 0 | Yes, dBV or dBu: 0 dBFS plus the offset |
| Generator | `d-level` | Peak level (dBFS), the source dialog | 0 | Yes, dBV or dBu: 0 dBFS plus the offset |
| FRA | `fra-level` | Stimulus peak (dBFS), or Stimulus RMS (dBFS) | 0 | Yes, dBV or dBu: 0 dBFS plus the offset |
| Impedance | `imp-level` | Stimulus peak (dBFS) | 0 | No |
| Sweeps | `sw-lstart` | Start level, peak (dBFS) | 0 | No |
| Sweeps | `sw-lstop` | Stop level, peak (dBFS) | 0 | No |
| Lock-in | `li-d-level` | Burst level (dBFS) | $-6$ (from $-60$) | No |
| Calibration | `cal-out-lvl-N`, one per output | Tone (dBFS peak) | 0 (from $-60$) | No |

Left out, each for its reason: the input controls' gains (`inputcontrols.js`), in dB of the device's own control rather than dBFS, their range the device's; the meters' Gate (dBFS), which has no top, since a fundamental can read above 0 dBFS (a full-scale square's reads $20 \log_{10}(4/\pi) = 2.10$ dB); the 3D waterfall's Y range, a range drawn, not a level set; the trigger levels, in FS and of either sign; and the lock-in controller's actuator limits, which are not levels. A field joins the rule by the attribute alone.

### 124.2 The sign is turned when the entry is committed, before the page reads it

The shared `units.js`, which every page with such a field loads, listens at the document in the capture phase, which runs before the field's own listeners, for two events. One is `change`, which the browser sends when the entry is committed: on Tab, on leaving the field, or on pressing a button, whose press takes the focus first. The other is a key press of Enter, which some panels take as their Set before `change` comes. For a number field marked `data-negative-level` whose `max` parses to 0 or less and whose value is above 0, it puts a minus sign before the text typed ("20.5" becomes "-20.5") and then sends an `input` event, so that the page's listeners that follow the text as it is typed (the FRA page's level kept in dBFS, the marks of fields edited) hear of the new value. The page's own `change` listeners then read the negative value. An empty field, 0 and a negative value stay as they are. Values the pages write themselves, from the gateway's state or a preset, raise no such event and are not touched; the knob dialogs (±) write a signed value within the field's range and need nothing more.

### 124.3 The checks

`frontend/checks/negative_levels_render_check.py` opens the seven pages in a headless Edge against a stand-in gateway (nothing is played) and checks each of the ten fields: it carries the attribute; 20 committed reads $-20$, with one `input` event; and where the field can take the focus as the page is loaded, 20 typed with Tab pressed reads $-20$, and 15 typed with Enter pressed reads $-15$ at once. That held for the five that can, on four pages (FRA, Impedance, Sweeps, Calibration); the main page's two fields, the Generator's two dialogs and the lock-in's burst level take no focus as the pages load (their dialogs closed, their panels folded) and are checked by the committed entry. On the Generator page the tone dialog's level committed as 20 sends a tone message with `dbfs` $-20$. Kept as typed: 0, $-20$, 5 in a field whose top lies above 0 (as in dBV or dBu), and 5 in a field with a top of 0 but without the attribute. All 43 checks pass, with no script error from `units.js`. The Node page checks, which run `units.js` with stand-in documents, pass on HEAD with this change.
"""

S911 = r"""### 9.11 A positive entry in a level field that takes only values at or under 0 dBFS is taken as its negative

A number field that sets a level in dBFS and takes only values at or under 0 carries the attribute `data-negative-level` (framework_plan.md, Section 124, Table 310). While the field's `max` is 0 or less, an entry above 0 is taken as its negative when it is committed: `units.js` listens at the document, in the capture phase, for `change` and for a key press of Enter, puts a minus sign before the text, and sends an `input` event, so that the field shows the negative value and the page's listeners read it. An empty field, 0 and a negative value stay as typed, and so does any value while the field's top lies above 0, as a level in dBV or dBu can have. Values a page writes itself are not touched. A new level field of this kind takes the attribute; a field without it keeps every entry as typed. Checks: `frontend/checks/negative_levels_render_check.py`.

"""

plan = plan.rstrip("\n") + "\n" + wrap_md(S124).rstrip("\n") + "\n"
anchor = "\n## 10. Results computed by the engine: the results mapping"
if iface.count(anchor) != 1:
    raise SystemExit("interfaces.md: Section 10's heading not found once")
iface = iface.replace(anchor, "\n" + wrap_md(S911).rstrip("\n") + "\n" + anchor)
save(plan_p, plan, plan_crlf)
save(iface_p, iface, iface_crlf)
print("framework_plan.md and interfaces.md written")
