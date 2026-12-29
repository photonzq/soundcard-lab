"""Two quick looks taken while plan Section 58.1 was prepared, first typed inline and kept here (the archive keeps
every script):
1. the statistics bubble's text (#li-stats-help in frontend/web/lockin.html) with its MathML collapsed to "[math]",
   which showed the sentence "The outputs taken while the filter settles count.";
2. what the gateway's message check (gateway/checks/data/lockin_messages.json) expects after its autophase step: the
   offset 14.32394487827058 degrees (0.25 rad, the generic stand-in's answer, whose state 100 is neither waiting nor
   none) and "demodulator 2: ok", which Section 58.2's change leaves as they are. As first typed, the loop read
   step["msg"] and stopped with a KeyError at a step without one, after printing this; here it reads step.get("msg").

Run from the repository's root:
    python notes/framework/scripts_archive/lockin_reply_lines/quick_looks.py
"""
import json
import re

text = open("frontend/web/lockin.html", encoding="utf-8").read()
i = text.index('id="li-stats-help"')
bubble = text[i:text.index("</span>", i)]
print(re.sub(r"<math.*?</math>", "[math]", bubble, flags=re.S)[:3000])

data = json.load(open("gateway/checks/data/lockin_messages.json", encoding="utf-8"))
for step in data["steps"]:
    if step.get("msg", {}).get("action") == "autophase":
        print("demod 1 phase_deg after:", step["lockin"]["demods"][1]["phase_deg"], "| messages:",
              step["lockin"].get("messages"))
