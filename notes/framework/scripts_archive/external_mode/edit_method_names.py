"""One-off edit of fig_external_designs.py, already applied (run once from this folder as a heredoc; kept here as run).

The FRA page's list of measurements is its Method list (Stepped sine, Impulse response), and the External trigger is a
Stimulus of the Impulse response method; the page has one dwell field, Minimum dwell. The edit renames the last
diagram's block from "Excitation" to "Method list", names the Minimum dwell and the impulse method's fields in the
unticking diagram, and adds the count of records to the free-running diagram's SNR block (plan Section 176.2).
A second run stops at the first edit, whose old text is gone.
Run:  python edit_method_names.py
"""
from pathlib import Path

p = Path("fig_external_designs.py")
s = p.read_text(encoding="utf-8")
edits = [
    ("""  framework_external_untick: the mode entered by unticking every output (limited: a different measurement behind the
      tick boxes, refused today by page, gateway and engine, and the methods' fields do not all map).
  framework_external_method: the mode as an Excitation of its own with its own fields (good: named, its fields shown
      as the other methods' are).""",
     """  framework_external_untick: the mode entered by unticking every output (limited: a different measurement behind the
      tick boxes, refused today by page, gateway and engine, and the impulse method's fields do not map).
  framework_external_method: the mode as a third entry of the Method list with its own fields (good: named, its fields
      shown as the other methods' are)."""),
    ('d.block("snr", 3, 1, "SNR", ["from the", "coherence"], role="new")',
     'd.block("snr", 3, 1, "SNR", ["from the", "coherence and", "the count N"], role="new")'),
    ('d.block("fields", 2, 0, "Fields", ["the dwell", "fields set the", "segments"], role="page")',
     'd.block("fields", 2, 0, "Fields", ["Minimum dwell", "sets the", "segments"], role="page")'),
    ('d.block("lim", 1, 1, "Hidden choice", ["the sweeps\' fields", "do not map; two", "ways to play nothing"],',
     'd.block("lim", 1, 1, "Hidden choice", ["impulse fields do", "not map; two ways", "to play nothing"],'),
    ('d.block("list", 0, 0, "Excitation", ["External,", "averaged"], role="new")',
     'd.block("list", 0, 0, "Method list", ["a third entry:", "External,", "averaged"], role="new")'),
]
for old, new in edits:
    if s.count(old) != 1:
        raise SystemExit(f"old text not found once: {old[:60]!r}")
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("edited")
