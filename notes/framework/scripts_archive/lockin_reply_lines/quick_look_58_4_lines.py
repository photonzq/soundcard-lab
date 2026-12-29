"""A quick look first typed inline after ca873f44 and kept here (the archive keeps every script): the longest line of
plan Section 58.4 in characters (119 then) and whether it holds the live run ("Tried live").

Run from the repository's root:
    python notes/framework/scripts_archive/lockin_reply_lines/quick_look_58_4_lines.py
"""
text = open("notes/framework/framework_plan.md", encoding="utf-8").read()
segment = text[text.index("### 58.4 "):text.index("## 59. ")]
print(max(len(line) for line in segment.splitlines()), "chars max;", "Tried live" in segment)
