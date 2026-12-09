"""The scope's persistence in the documentation: the Scope bullet and the checks of frontend/README.md, and the rows of
this archive's README for the scripts that built it.

    python persist_docs.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if old is None:
            s = s.rstrip("\n") + "\n" + new
            continue
        assert s.count(old) == 1, (rel, old[:60])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


edit("frontend/README.md", [
    ("""  first trace) and stops. Spans longer than two frames per pixel come as minimum-maximum pairs per pixel. The settings
  are shared by every page of one gateway.
""", """  first trace) and stops. Spans longer than two frames per pixel come as minimum-maximum pairs per pixel. The settings
  are shared by every page of one gateway. **Persistence** draws, instead of the newest trace, a picture of every trace
  the engine takes, as a digital-phosphor oscilloscope does: each pixel as bright as the traces pass through it often,
  so that a rare glitch or a jittering edge stays visible. Its length is 8, 32 or 128 traces, 0.5, 2 or 10 s, or
  infinite; it counts each pixel once per trace or the time the waveform spends there (per sample); it is coloured in
  the channel's colour or with the spectrogram's colour map; Clear persistence starts it again, as does any change of
  the scope's settings, of the vertical range or of the plot's size (`notes/framework/interfaces.md`, Section 24).
"""),
    (None, """
```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\persistence_render_check.py
```

starts the engine (shared input and output) and the gateway, plays a 1 kHz tone at -20 dBFS, sets the generator
trigger with a span of 2 ms and drives the scope's persistence in a headless Edge with a fresh profile: 32 traces once
per trace, per sample with the colour map, 0.5 s with the scope stopped so that the picture fades, and off. It checks
that the pictures have the plot's size and carry the page's settings, that 500 traces are counted a second (every
other trigger, since traces do not overlap), that the picture fades below one step two seconds after the scope
stopped, and that no JavaScript error occurs, and saves a screenshot after each step (`--out DIR`).
"""),
    ("""`impedance_page_render_check.py`, `input_filter_design_check.py`, `input_filter_end_to_end_check.py`, `calibration_check.py`, `calibration_gateway_check.py`, `calibration_export_check.py`, `calibration_page_check.js`, `lockin_units_check.js`, `volume_live_check.py`, `calibration_end_to_end_check.py` |""",
     """`impedance_page_render_check.py`, `input_filter_design_check.py`, `input_filter_end_to_end_check.py`, `calibration_check.py`, `calibration_gateway_check.py`, `calibration_export_check.py`, `calibration_page_check.js`, `lockin_units_check.js`, `volume_live_check.py`, `calibration_end_to_end_check.py`, `persistence_render_check.py` |"""),
])

ROWS = [
    ("persist_results_layout.py", "`engine/src/results_layout.h`: kind 8 (`RES_PERSIST`), slot 7 and `PersistResultInfo` at byte 152."),
    ("persist_live_h.py", "`engine/src/live.h`: the persistence's state in `Live`, `live_persist_init`, `live_set_persist`, the eighth slot request."),
    ("persist_live_cpp.py", "`engine/src/live.cpp`: every trace taken in each poll and counted, only the newest published, the picture published at its rate, the picture cleared by another span or trigger position."),
    ("persist_engine_main.py", "`engine/src/command_ring.h` and `engine/apps/engine_main.cpp`: code 39, its checks and refusals, the settings kept and set again after a reopen of the input."),
    ("persist_dsp_checks.py", "`engine_diagnostics/dsp_checks.cpp`: `check_persistence` and the scope modes' count by the rule of non-overlapping traces."),
    ("persist_dsp_dwell.py", "`engine_diagnostics/dsp_checks.cpp`: the per-sample checks for the exact dwell law (each pixel the share of the interval's time)."),
    ("persist_small_edits.py", "Two small edits made inline: `<algorithm>` in `persistence.cpp` with the header's description of the per-sample rule, and the single-precision reference of the step's height in `dsp_checks.cpp`."),
    ("persist_core_checks.py", "`engine_diagnostics/core_checks.cpp`: `check_live_persist`, the picture through the live processor and the results mapping."),
    ("persist_layout_dump.py", "`engine_diagnostics/layout_dump.cpp` and `frontend/scm_client/layout.py`: `PersistResultInfo` compared like the other structures."),
    ("persist_gateway.py", "`frontend/scm_client/layout.py`, `results.py` and `frontend/gateway.py`: code 39 per level range with a tag, the picture forwarded as binary kind 7 to the view `persist`, the settings sent again with every scope setting."),
    ("persist_gateway_seq.py", "`frontend/gateway.py`: the page's number for its settings carried back with each picture, and the persistence sent to every new engine, off as well."),
    ("persist_page.py", "`frontend/web/index.html` and `app.js`: the controls behind an information icon, the settings sent with the plot's size and range, the picture painted in the channel's colour or with the colour map in place of the newest trace."),
    ("persist_tonebench_33.py", "`../../tonebench_analysis.md`, Section 3.3: what the engine does now that its intensity grading is built."),
    ("insert_persistence_section.py", "Inserts Section 24 of `../interfaces.md` (the scope's persistence) before the References from a drafted file, with code 39 in Section 11.3 and kinds 7 and 8 in the slot directory."),
    ("persist_docs.py", "This documentation: the Scope bullet and the checks of `frontend/README.md`, and these rows."),
    ("persist_build.cmd", "Configures once and builds the engine of the repository given as its argument with Ninja, the further arguments going to `cmake --build` (for example `--target dsp_checks`)."),
]
edit("notes/framework/scripts_archive/README.md", [
    (None, "".join(f"| `frontend_edits/{name}` | {text} Argument: the repository root. | Historical |\n"
                   if name not in ("persist_build.cmd",) else f"| `frontend_edits/{name}` | {text} | Reusable |\n"
                   for name, text in ROWS)),
])
print("ok")
