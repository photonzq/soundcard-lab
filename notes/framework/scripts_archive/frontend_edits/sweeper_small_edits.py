"""Small edits to existing files for the general sweeper and the meters' harmonic readings (interfaces.md, Sections 26.3
to 26.6), made with one-off scripts while the work went on and gathered here as their record; each is skipped when its
result is already in place. frontend/scm_client/results.py reads kind 9 (harmonics) as 64-bit values;
calibrationweb.py takes measure_point from scm_client/sweeper.py and refuses the calibration tone while a sweep plays
tone 0; checks/pages_header_check.py expects the ten links with Sweeps; checks/meters_page_check.js reads a table
cell's text with the boxes inside it; web/meters.html gives the harmonics table its own width.
Usage: python sweeper_small_edits.py <repository root>"""
import sys
from pathlib import Path

FRONTEND = Path(sys.argv[1]) / "frontend"

EDITS = [
    ("scm_client/results.py",
     "            # A lock-in result (kind 4) and a filter result (kind 7) hold 64-bit values; max_points counts 32-bit\n"
     "            # units (Sections 16.3 and 20.3). A persistence picture (kind 8) holds bytes, four per 32-bit unit\n"
     "            # (Section 24): its values come as channels x (4 points) bytes.\n"
     "            kind = int(hdr[\"kind\"])\n"
     "            wide = kind in (4, 7)",
     "            # A lock-in result (kind 4), a filter result (kind 7) and a harmonics result (kind 9) hold 64-bit values;\n"
     "            # max_points counts 32-bit units (Sections 16.3, 20.3 and 26.2). A persistence picture (kind 8) holds\n"
     "            # bytes, four per 32-bit unit (Section 24): its values come as channels x (4 points) bytes.\n"
     "            kind = int(hdr[\"kind\"])\n"
     "            wide = kind in (4, 7, 9)"),
    ("scm_client/calibrationweb.py", "from . import levelsweep as LS\n", "from . import sweeper as SW\n"),
    ("scm_client/calibrationweb.py",
     "            if getattr(gw, \"level_task\", None) is not None:\n"
     "                return \"the level sweep is using the tone\"\n",
     "            if gw.sweeps.uses_tone0():\n"
     "                return \"the sweep on the Sweeps page is using the tone\"\n"),
    ("scm_client/calibrationweb.py", "m = await asyncio.to_thread(LS.measure_point,",
     "m = await asyncio.to_thread(SW.measure_point,"),
    ("scm_client/calibrationweb.py", "(the level sweep's band is the whole audio band).",
     "(a sweep's band is the whole audio band)."),
    ("checks/pages_header_check.py",
     '"""The shared header on the six pages (notes/framework/interfaces.md, Section 8.3): loads /, /generator, /lockin, /fra,\n'
     '/meters and /files in a headless Microsoft Edge against the engine and the gateway (page_render_check.py\'s start-up,\n'
     'with its run() replaced), and checks on each page that the nine links are there with the page\'s own marked, that Stop\n'
     'output sits to their right, that the header\'s indicators exist, and that no JavaScript error occurs; saves a\n'
     'screenshot of each page.',
     '"""The shared header on the pages (notes/framework/interfaces.md, Section 8.3): loads /, /generator, /lockin, /fra,\n'
     '/sweeps, /impedance, /meters, /files, /filters and /calibration in a headless Microsoft Edge against the engine and the\n'
     'gateway (page_render_check.py\'s start-up, with its run() replaced), and checks on each page that the ten links are\n'
     'there with the page\'s own marked, that Stop output sits to their right, that the header\'s indicators exist, and that\n'
     'no JavaScript error occurs; saves a screenshot of each page.'),
    ("checks/pages_header_check.py",
     'PAGES = [("/", "Scope and spectrum"), ("/generator", "Generator"), ("/lockin", "Lock-in"), ("/fra", "FRA"), ("/impedance", "Impedance"),\n'
     '         ("/meters", "Meters"),\n'
     '         ("/files", "Files"), ("/filters", "Filters"), ("/calibration", "Calibration")]',
     'PAGES = [("/", "Scope and spectrum"), ("/generator", "Generator"), ("/lockin", "Lock-in"), ("/fra", "FRA"),\n'
     '         ("/sweeps", "Sweeps"), ("/impedance", "Impedance"), ("/meters", "Meters"), ("/files", "Files"),\n'
     '         ("/filters", "Filters"), ("/calibration", "Calibration")]'),
    ("checks/pages_header_check.py", 'f"{path}: nine links, ', 'f"{path}: ten links, '),
    ("checks/pages_header_check.py", 'len(h["links"]) == 9 and', 'len(h["links"]) == 10 and'),
    ("checks/meters_page_check.js",
     'const rowsOf = () => H.byId("mt-harm-table").querySelectorAll("tr").map(r => r.querySelectorAll("td").map(d => d.textContent));\n',
     '// a cell\'s text with that of the boxes inside it (the stand-in keeps each element\'s own text apart, trimmed)\n'
     'const deep = e => [...e.children.map(deep), e.textContent].filter(Boolean).join(" ");\n'
     'const rowsOf = () => H.byId("mt-harm-table").querySelectorAll("tr").map(r => r.querySelectorAll("td").map(deep));\n'),
    ("web/meters.html", "#mt-harm { flex: none; overflow-x: auto; }\n",
     "#mt-harm { flex: none; overflow-x: auto; }\n"
     "#mt-harm-table { width: auto; }\n"
     "#mt-harm-table td, #mt-harm-table th { padding-right: 16px; }\n"),
]

for name, old, new in EDITS:
    p = FRONTEND / name
    t = p.read_text(encoding="utf-8")
    if new in t:
        print(f"{name}: in place already")
        continue
    if t.count(old) != 1:
        raise SystemExit(f"{name}: expected one match: {old[:80]!r}")
    p.write_text(t.replace(old, new), encoding="utf-8", newline="\n")
    print(f"{name}: edited")
