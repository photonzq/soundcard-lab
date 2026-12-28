"""Writes arb_table.cpp with only the recording-file fix (arb_decode_recording), for its own commit before the DIM
presets' fix in the same file: the working file with its DIM block (from the 15 kHz sine's include_sine line to the
J-test's branch) put back as HEAD has it. Refuses unless each marker occurs once in both texts. Prints the line count
of the result's difference from HEAD's text as a check.
Arguments: the repository root, the output file.
"""
import difflib
import subprocess
import sys
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
rel = "gateway/src/arb_table.cpp"
head = subprocess.run(["git", "--no-optional-locks", "show", f"HEAD:{rel}"], cwd=root, capture_output=True,
                      check=True).stdout.decode("utf-8").replace("\r\n", "\n")
work = (root / rel).read_bytes().decode("utf-8").replace("\r\n", "\n")
start = "        const bool include_sine = static_cast<size_t>(ks) <= (N - 1) / 2 && 15000.0 < f_max;\n"
end = '    if (name == "jtest16" || name == "jtest24") {\n'
for name, t in (("HEAD", head), ("working file", work)):
    if t.count(start) != 1 or t.count(end) != 1:
        sys.exit(f"refused: the DIM block's markers are not there once in the {name}")
h0, h1 = head.index(start), head.index(end)
w0, w1 = work.index(start), work.index(end)
mid = work[:w0] + head[h0:h1] + work[w1:]
out.write_bytes(mid.encode("utf-8"))
changed = [l for l in difflib.unified_diff(head.split("\n"), mid.split("\n"), lineterm="", n=0)
           if l[:1] in "+-" and not l.startswith(("+++", "---"))]
print(f"{out}: {len(changed)} changed lines against HEAD")
