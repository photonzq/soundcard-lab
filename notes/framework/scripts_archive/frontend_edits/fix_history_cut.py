"""Replace the broken source-cut lines of lockin_history_check.js."""
import sys

path = sys.argv[1]
s = open(path, encoding="utf-8", newline="").read()
a = s.index("const history = src.slice(hStart")
b = s.index("const addFrames =")
new = ('const hEnd = /\\r?\\n}/.exec(src.slice(hFirst));\n'
       'const history = src.slice(hStart, hFirst + hEnd.index + hEnd[0].length);\n')
s = s[:a] + new + s[b:]
open(path, "w", encoding="utf-8", newline="").write(s)
print("fixed")
