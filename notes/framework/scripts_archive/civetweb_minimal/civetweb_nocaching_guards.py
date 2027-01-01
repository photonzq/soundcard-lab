"""One-off: for every line of civetweb.c that tests NO_CACHING, the enclosing preprocessor conditions, so as to see
which of NO_CACHING's effects remain once NO_FILES and NO_FILESYSTEMS are defined. Argument: civetweb.c's path."""
import re
import sys

src = open(sys.argv[1], encoding="utf-8", errors="replace").read().split("\n")
stack = []  # (line number, condition text, branch: "if" or "else")
for n, line in enumerate(src, 1):
    s = line.strip()
    m = re.match(r"#\s*(if|ifdef|ifndef|elif|else|endif)\b(.*)", s)
    if not m:
        continue
    kind, rest = m.group(1), m.group(2).strip()
    if kind in ("if", "ifdef", "ifndef"):
        cond = {"ifdef": f"defined({rest})", "ifndef": f"!defined({rest})"}.get(kind, rest)
        stack.append([n, cond, "if"])
        if "NO_CACHING" in cond:
            outer = [f"{c[0]}:{'NOT ' if c[2] == 'else' else ''}{c[1]}" for c in stack[:-1]]
            print(f"{n}: {cond}\n    inside: {outer if outer else 'top level'}")
    elif kind in ("elif", "else"):
        if stack:
            stack[-1][2] = "else" if kind == "else" else "elif " + rest
            if "NO_CACHING" in stack[-1][1]:
                outer = [f"{c[0]}:{c[1]}" for c in stack[:-1]]
                print(f"{n}: #{kind} of {stack[-1][1]}\n    inside: {outer if outer else 'top level'}")
    elif kind == "endif":
        if stack:
            stack.pop()
