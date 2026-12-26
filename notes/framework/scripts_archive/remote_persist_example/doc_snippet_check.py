"""Runs the decoding snippet of interfaces.md, Section 39.5 ("A persistence picture"), as commit_example.py writes it,
on frames that standin_check.py's coder makes (zero runs and deflate as the gateway codes them), with four
combinations of the flag bits 16 to 19, and prints whether the pictures come back byte for byte.

    python doc_snippet_check.py <repository root>
"""
import importlib.util
import re
import sys
import tempfile
from pathlib import Path

import numpy as np

root = Path(sys.argv[1])
here = root / "notes" / "framework" / "scripts_archive" / "remote_persist_example"
spec = importlib.util.spec_from_file_location("commit_example", here / "commit_example.py")
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)
new = [b for a, b in c.EDITS["notes/framework/interfaces.md"] if "```python" in b][0]
code = re.search(r"```python\n(.*?)```", new, re.S).group(1)

# standin_check.py's coder and frames, without its runs (it reads its root and output folder from the command line)
sys.argv = ["standin_check.py", str(root), tempfile.mkdtemp(prefix="persist-doc-")]
src = (here / "standin_check.py").read_text(encoding="utf-8").split("# ---- decode_picture alone")[0]
ns = {}
exec(compile(src, "standin_check.py", "exec"), ns)
failed = 0
for bits in (0, 1 << 16, (1 << 16) | (1 << 17) | (1 << 18) | (1 << 19), (1 << 18) | (1 << 19)):
    g = {"frame": ns["picture_frame"](99.0, bits)}
    exec(code, g)
    ok = np.array_equal(g["pictures"], ns["PICS"]) and g["seq"] == 99.0
    failed += not ok
    print(f"  {'ok  ' if ok else 'FAIL'} flag bits {bits >> 16:04b} (19 to 16): the pictures byte for byte, "
          f"seq {g['seq']:g}, {g['width']} x {g['height']}")
print(f"{failed} failed" if failed else "all checks passed")
sys.exit(1 if failed else 0)
