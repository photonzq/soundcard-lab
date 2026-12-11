"""Hand edit of the frozen gateway/checks/data/files_snapshots.json for FIL-5: the snapshot reply
"Took NAME (k1, k2, ...)[, saved to DIR]." becomes "Took NAME (N results)[, saved].". Only those strings change; the
file's other bytes are kept. Prints each replacement."""
import re
import sys

path = sys.argv[1]
raw = open(path, encoding="utf-8", newline="").read()
pat = re.compile(r"Took (snap-[0-9-]+) \(([a-z_, ]+)\)(, saved to [^.\"]*)?\.")


def repl(m):
    n = len([k for k in m.group(2).split(", ") if k])
    new = f"Took {m.group(1)} ({n} result{'s' if n != 1 else ''})" + (", saved" if m.group(3) else "") + "."
    print(f"{m.group(0)[:70]}...  ->  {new}")
    return new


out, count = pat.subn(repl, raw)
print("replacements:", count)
open(path, "w", encoding="utf-8", newline="").write(out)
