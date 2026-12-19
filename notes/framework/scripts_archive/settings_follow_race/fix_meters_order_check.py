"""meters_page_check.js: the check of the scripts' order on the Meters page with follow.js after replies.js (RACE-14's
fix loads it there). Does nothing when the check already names follow.js. Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend" / "checks" / "meters_page_check.js"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
a = ('check("plot.js, replies.js, units.js, csvtime.js, then meters.js (1 = yes)",\n'
     '      /<script src="\\/static\\/plot\\.js"><\\/script>\\s*<script src="\\/static\\/replies\\.js"><\\/script>'
     '\\s*<script src="\\/static\\/units\\.js">')
b = ('check("plot.js, replies.js, follow.js, units.js, csvtime.js, then meters.js (1 = yes)",\n'
     '      /<script src="\\/static\\/plot\\.js"><\\/script>\\s*<script src="\\/static\\/replies\\.js"><\\/script>'
     '\\s*<script src="\\/static\\/follow\\.js"><\\/script>\\s*<script src="\\/static\\/units\\.js">')
if b in s:
    print("already so")
    sys.exit(0)
if s.count(a) != 1:
    sys.exit("the order check was not found once")
p.write_bytes(s.replace(a, b).replace("\n", eol).encode("utf-8"))
print("edited")
