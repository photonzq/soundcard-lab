"""After note_stipa_set_aside.py: Section 106.10's paragraph "What is left" rewrapped at 120 characters (the edit had
joined two lines into one of 159), in the staged text and in the working file alike, without breaking inside $...$ or
`...`. Argument: the repository root.
"""
import re
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
REL = "notes/framework/framework_plan.md"
START = "**What is left.** The speech level and the noise derived from the impulse response"
HOLD = "\u0007"


def rewrap(s):
    lines = s.split("\n")
    idx = [i for i, l in enumerate(lines) if l.startswith(START)]
    if len(idx) != 1:
        sys.exit("the paragraph not found once")
    i = e = idx[0]
    while e + 1 < len(lines) and lines[e + 1].strip():
        e += 1
    text = re.sub(r"(\$[^$]+\$|`[^`]+`)", lambda m: m.group(0).replace(" ", HOLD), " ".join(lines[i:e + 1]))
    lines[i:e + 1] = [l.replace(HOLD, " ") for l in
                      textwrap.wrap(text, width=120, break_long_words=False, break_on_hyphens=False)]
    return "\n".join(lines)


def git(*args, data=None):
    r = subprocess.run(["git", "-C", str(ROOT), *args], input=data, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {args[0]}: {r.stderr.decode(errors='replace')}")
    return r.stdout


staged = git("show", f":{REL}").decode("utf-8").replace("\r\n", "\n")
sha = git("hash-object", "-w", "--stdin", data=rewrap(staged).encode("utf-8")).decode().strip()
git("update-index", "--cacheinfo", f"100644,{sha},{REL}")
work = ROOT / REL
work.write_text(rewrap(work.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
print("rewrapped, staged", sha[:8])
