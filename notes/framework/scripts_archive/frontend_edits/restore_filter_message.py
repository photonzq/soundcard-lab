"""Restores the gateway's Filters-page handlers (_filter_message, _send_filter_view, _build_filter_view) that
edit_gateway_calibration.py removed with the old _filter_reapply: the block is taken unchanged from the main branch's
gateway.py and put back after the new _filter_reapply. Run from the repository root:

    git show main:frontend/gateway.py > main_gateway.py
    python restore_filter_message.py main_gateway.py frontend/gateway.py"""
import sys
from pathlib import Path

main_text = Path(sys.argv[1]).read_text(encoding="utf-8")
target = Path(sys.argv[2])
t = target.read_text(encoding="utf-8")

start = main_text.index("    async def _filter_message(self, m):\n")
end = main_text.index("    def _read_filter_slot(self):\n")
block = main_text[start:end]
for name in ("_filter_message", "_send_filter_view", "_build_filter_view"):
    if f"def {name}(" in t:
        raise SystemExit(f"{name} is already in the target")
    if f"def {name}(" not in block:
        raise SystemExit(f"{name} is not in the block taken from main")
anchor = "    def _read_filter_slot(self):\n"
if t.count(anchor) != 1:
    raise SystemExit("anchor")
target.write_text(t.replace(anchor, block + anchor), encoding="utf-8", newline="\n")
print(f"restored {block.count('def ')} methods, {block.count(chr(10))} lines")
