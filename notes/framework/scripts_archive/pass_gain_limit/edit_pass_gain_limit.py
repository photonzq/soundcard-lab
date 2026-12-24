r"""The pass-through's gain limit, as the user asked: it takes any value and a row's gain can exceed 1, and its
explanation no longer says that 0 dB keeps a loop through the air from howling, which is not correct. With the bug
found on the way: the Generator page's source dialog cleared the pass-through box's marks of being edited whenever
another field sent the source, so a limit typed and not yet set was refilled from the state (framework_plan.md,
Section 30.8).

Edits: frontend/web/generator.js (sentDialog leaves the box's fields marked; the dialog opened afresh clears all),
frontend/web/generator.html (the limit's step any; its bubble and the row Gain's sentence), frontend/checks/
generator_page_check.js (the check), notes/framework/interfaces.md Section 23.6 (the box's fields kept until Set; the
limit unbounded; the paragraph rewrapped) and notes/framework/framework_plan.md (Section 30.8; Table 60's row on the
protection). Idempotent: an insertion checks for its new text first, a replacement for its old text first. Files keep
their line endings.

Usage: python edit_pass_gain_limit.py <repository root>"""
import re
import sys
import textwrap
from pathlib import Path

root = Path(sys.argv[1])


def wrap(par, width=120):
    """A paragraph wrapped at width, each $...$ kept on one line."""
    parts = re.split(r"(\$[^$]+\$)", par)
    prot = "".join(p.replace(" ", "\x00") if p.startswith("$") else p for p in parts)
    lines = textwrap.wrap(prot, width, break_on_hyphens=False, break_long_words=False)
    return "\n".join(line.replace("\x00", " ") for line in lines)


class Doc:
    def __init__(self, rel):
        self.path = root / rel
        raw = self.path.read_bytes().decode("utf-8")
        self.crlf = "\r\n" in raw
        self.text = raw.replace("\r\n", "\n")
        self.rel = rel

    def replace(self, old, new, what):
        if self.text.count(old) == 1:
            self.text = self.text.replace(old, new)
            print(f"{self.rel}: {what}")
        elif new in self.text:
            print(f"{self.rel}: {what}: made already")
        else:
            raise SystemExit(f"{self.rel}: {what}: the old text is there {self.text.count(old)} times")

    def insert_before(self, anchor, new, what):
        if new in self.text:
            print(f"{self.rel}: {what}: made already")
            return
        if self.text.count(anchor) != 1:
            raise SystemExit(f"{self.rel}: {what}: the anchor is there {self.text.count(anchor)} times")
        self.text = self.text.replace(anchor, new + anchor)
        print(f"{self.rel}: {what}")

    def save(self):
        self.path.write_bytes((self.text.replace("\n", "\r\n") if self.crlf else self.text).encode("utf-8"))


# ---- generator.js: the box's fields stay marked when a source is sent ------------------------------------------------
js = Doc("frontend/web/generator.js")
js.replace(
    "function sentDialog() {\n    for (const id of DIALOG_FIELDS) if ($(id)) delete $(id).dataset.edited;\n}\n",
    "// What is typed in the dialog's fields is kept, not refilled from the state, until it is sent. The pass-through box's\n"
    "// fields go to the gateway only with Set the pass-through, which clears their marks itself, so a source sent from the\n"
    "// dialog leaves them marked: a gain limit typed and not yet set is not put back to the gateway's (framework_plan.md,\n"
    "// Section 30.8). all: the dialog opened afresh, every mark cleared.\n"
    "const PASS_BOX = [\"d-pmargin\", \"d-platency\", \"d-plimit\"];\n"
    "function sentDialog(all) {\n"
    "    for (const id of DIALOG_FIELDS) if ($(id) && (all || !PASS_BOX.includes(id))) delete $(id).dataset.edited;\n"
    "}\n",
    "sentDialog leaves the pass-through box's fields marked")
js.replace("    if (fresh) sentDialog();\n", "    if (fresh) sentDialog(true);\n", "a source's dialog opened afresh clears all")
js.replace("        sentDialog();\n        followTone();\n", "        sentDialog(true);\n        followTone();\n",
           "the tone dialog opened clears all")
js.save()

# ---- generator.html: the limit's step and the explanations ----------------------------------------------------------
html = Doc("frontend/web/generator.html")
html.replace('<input id="d-plimit" type="number" step="1" value="0">',
             '<input id="d-plimit" type="number" step="any" value="0">', "the limit takes any number")
html.replace(
    "The highest Gain (dB) a pass-through row may be set to, 0 dB unless raised, so that a loop through the air from a "
    "loudspeaker to a microphone, whose coupling is below 0 dB, cannot howl; a higher gain is refused. It takes any "
    "value in dB, comes into force with Set the pass-through, and holds for every start or change of a row's gain after "
    "it is set.",
    "The highest Gain (dB) a pass-through row may be set to; a higher gain is refused. It takes any value in dB, above "
    "or below 0 dB, with no bound of its own, and is 0 dB until changed; it comes into force with Set the pass-through "
    "and holds for every start or change of a row's gain after it is set. It does not keep a loop through the air from "
    "howling: a loudspeaker that the microphone hears howls wherever the row's gain, with the input filter's and the "
    "row's filter's response, times the coupling from the output back to the input reaches 1, and that coupling can be "
    "above 0 dB with a loud amplifier or a sensitive microphone close by. The level limit caps a howl's level but does "
    "not stop it.",
    "the limit's bubble")
html.replace(
    "A Gain above the Gain limit (dB), 0 dB unless raised there, is refused, so the row amplifies only once the limit "
    "is raised.",
    "A Gain above the Gain limit (dB), 0 dB until changed there, is refused, so a gain above 0 dB needs the limit set "
    "at least as high.",
    "the row Gain's sentence on the limit")
html.save()

# ---- generator_page_check.js: the check ------------------------------------------------------------------------------
chk = Doc("frontend/checks/generator_page_check.js")
chk.insert_before(
    'fire(settingsOf("Source 1"), "click");\ncheck("Source 1\'s settings: Kind shown',
    "// framework_plan.md, Section 30.8: a gain limit typed in the pass-through's box is kept, not refilled from the state,\n"
    "// when another field of the dialog sends the source, and Set the pass-through sends it\n"
    'elements["d-plimit"].value = "6.5";\n'
    'fire(elements["d-plimit"], "input");\n'
    'elements["d-gain"].value = "6";\n'
    'fire(elements["d-gain"], "change");\n'
    "const passState = Object.assign(inState(ROWS_IN, false), {passthrough: {margin_ms: 2, latency_ms: 0,\n"
    '    gain_limit_db: 0, message: "", state: "off", L: null, D: null, latency_now_ms: null, missing: 0, least: null,\n'
    "    headroom_ms: null, headroom_min_ms: null, drift: null, delta_measured: false, acoustic: false}});\n"
    "deliver(JSON.stringify(passState));\n"
    'check(`a limit of 6.5 dB typed, the gain sent, a state with 0 dB: the field keeps "${elements["d-plimit"].value}"` +\n'
    '      " (1 = 6.5)", elements["d-plimit"].value === "6.5" ? 1 : 0, 1, 0);\n'
    'fire(elements["d-pset"], "click");\n'
    'const mPass = last("passthrough");\n'
    'check("Set the pass-through sends the typed limit (dB)", mPass ? mPass.gain_limit_db : NaN, 6.5, 0);\n'
    "passState.passthrough.gain_limit_db = 6.5;\n"
    "deliver(JSON.stringify(passState));\n",
    "the check of a typed limit kept")
chk.save()

# ---- interfaces.md, Section 23.6 -------------------------------------------------------------------------------------
itf = Doc("notes/framework/interfaces.md")
ADD = ("The box's three fields go to the gateway only with Set the pass-through: what is typed in them is kept, not "
       "refilled from the state, until Set or until the dialog is opened afresh, also when another field of the dialog "
       "sends the source. Gain limit takes any number in dB, fractions included, above or below 0 dB, with no bound; it "
       "bounds the rows' gain and does not by itself keep a loop through the air from howling. ")
if "fractions included, above or below 0 dB" in itf.text:
    print("notes/framework/interfaces.md: Section 23.6's sentences: made already")
else:
    start = itf.text.index("The pass-through plays from the inputs' rows of the block diagram (Section 25.5)")
    end_mark = "The explanations sit behind information icons.\n"
    end = itf.text.index(end_mark, start) + len(end_mark)
    par = " ".join(itf.text[start:end].split())
    par = par.replace("The explanations sit behind information icons.",
                      ADD + "The explanations sit behind information icons.")
    itf.text = itf.text[:start] + wrap(par) + "\n" + itf.text[end:]
    print("notes/framework/interfaces.md: Section 23.6's sentences, the paragraph rewrapped")
itf.save()

# ---- framework_plan.md: Section 30.8 and Table 60 --------------------------------------------------------------------
plan = Doc("notes/framework/framework_plan.md")
plan.replace(
    "| Protection against howling | A gain limit, 0 dB unless the user raises it. Decided, with the warning below | "
    "Cannot howl where the coupling is below 0 dB; limits the uses that need gain |",
    "| Protection against howling | A gain limit, 0 dB unless the user raises it. Decided, with the warning below | "
    "Bounds the rows' gain where the user sets it; stops a howl only where the coupling and the filters stay below "
    "0 dB at every frequency, which the program cannot know (Section 30.8); limits the uses that need gain until "
    "raised |",
    "Table 60's row on the protection")
PARS = [
    "The user pointed out that the Generator page's explanation of the Gain limit (dB), which said that its 0 dB keeps "
    "a loop through the air from a loudspeaker to a microphone from howling, is not correct, and that a pass-through "
    "row's gain must certainly be able to exceed 1; a limit the user can set is useful, but not as a protection said "
    "to hold at 0 dB. By Eq. (85) the loop oscillates wherever $|G\\,H_\\mathrm{room}(f)| \\ge 1$, and the limit bounds "
    "neither factor. $H_\\mathrm{room}(f)$ runs from the output's samples to the input's samples, so it holds the power "
    "amplifier's volume, the loudspeaker's sensitivity, the distance, the room's resonances, the microphone's "
    "sensitivity and its preamplifier's gain. The $-23$ dB measured at 1 kHz on this computer's built-in pair "
    "(Section 30.4) is one case of it, and a loud amplifier with a sensitive microphone close by takes it above 0 dB. "
    "$G$ is the row's gain times the response of the input filter and of the row's own filter (Section 31), and "
    "either can rise above 0 dB at some frequency. A limit of 0 dB therefore stops a howl only where the coupling and "
    "the filters stay below 0 dB at every frequency, which the program cannot know. The limit is a bound the user "
    "puts on the rows' gain and nothing more. Table 60's row on the protection now says so, and the information "
    "bubble now says that the limit takes any value in dB, above or below 0 dB, with no bound of its own, that it "
    "does not keep a loop from howling, and that the level limit caps a howl's level without stopping it.",
    "A limit above 0 dB could also be lost before it was set. The box's three fields, Margin, Latency and Gain limit, "
    "go to the gateway only with Set the pass-through, but the page cleared their marks of being edited whenever "
    "another field of the dialog sent the source (generator.js, `sentDialog`), so the next state message refilled "
    "them with the gateway's settings. Typing a limit of 6 dB and then a Gain of 6 dB on the row therefore sent the "
    "gain, which the engine refused as above the gain limit, and put 0 dB back into the limit's field before Set was "
    "pressed. A source sent from the dialog now leaves the box's marks alone; Set the pass-through clears them, and "
    "so does opening the dialog afresh. The field also took only whole decibels (`step=\"1\"`), so that 2.5 dB was "
    "refused as not valid; it now takes any number. The gateway and the engine already took any finite limit "
    "(Section 57), and the default stays 0 dB.",
    "The default of 0 dB means that a gain above 1 needs the limit raised first. Whether to keep it is the user's "
    "choice, and the cases are these. Keeping 0 dB leaves a second step before any gain above 1, as now. No limit "
    "until the user sets one would leave the field empty at start and have the gateway and the engine take an absent "
    "limit as none, so that a gain above 1 plays at once and a bound exists only when the user wants one. A default "
    "above 0 dB, such as +40 dB, the old top of the rows' gain, would let gains up to it play at once while the field "
    "still shows a bound.",
    "`frontend/checks/generator_page_check.js` now types a limit of 6.5 dB, changes the row's Gain so that the dialog "
    "sends the source, delivers a state whose limit is still 0 dB, and checks that the field keeps 6.5 and that Set "
    "the pass-through sends 6.5.",
]
SECTION = ("### 30.8 The gain limit bounds the gain the user allows, and does not keep a loop from howling\n\n"
           + "\n\n".join(wrap(p) for p in PARS) + "\n\n")
if "### 30.8 The gain limit" in plan.text:
    print("notes/framework/framework_plan.md: Section 30.8: made already")
else:
    plan.insert_before("## 31. A filter on each generator source\n", SECTION, "Section 30.8")
plan.save()
