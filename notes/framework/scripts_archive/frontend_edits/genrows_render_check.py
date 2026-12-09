r"""frontend/checks/generator_render_check.py: its stand-in gateway's state lists every row (state.generator.rows,
interfaces.md Section 25.5), so that the diagram still shows the 13 rows the check measures, and Settings of source 3
is found by its name, since the rows' heads now hold a remove button as well (the blocks it looks for overflowing
include the rows' filter boxes). Keeps line endings. Usage: python genrows_render_check.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/checks/generator_render_check.py"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
("""        "accent_source": "UISettings", "sources": sources,
""", """        "accent_source": "UISettings", "sources": sources,
        # every row shown (interfaces.md, Section 25.5), in the order of the rows' numbers the checks below use
        "generator": {"rows": ["tone0"] + [f"source{k}" for k in range(8)] + ["tone1", "tone2", "tone3", "fra"],
                      "added": [f"source{k}" for k in range(8)] + ["tone1", "tone2", "tone3"], "filters": {},
                      "filter_messages": {}, "engine_slots": []},
"""),
("""        await cdp.js("document.querySelectorAll('#diagram .block button')[3].click()")
""", """        await cdp.js("document.querySelector('#diagram button[aria-label=\\"Source 3 settings\\"]').click()")
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
