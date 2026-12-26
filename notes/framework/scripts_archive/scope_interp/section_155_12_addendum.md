The user then asked for those three checks to be fixed (`scope_interp/edit_stale_checks.py`).
`all_pages_render_check.py` already listed the eleven pages and checked their order, and now holds the count of header
links to the length of that list; `page_render_check.py` holds it to eleven. `preset_live_check.py` matched the patterns
against every input listed, ASIO drivers included, while the gateway looks for a preset's device among the ASIO drivers
only for the mode `asio` and among the system's endpoints only for the others (`load_audio` in
`gateway/src/preset.cpp`). With one endpoint and an ASIO driver listed, the check loaded `*` and expected a note naming
a second input that the gateway rightly never considered. It now matches the patterns against the inputs of the mode's
kind and says so when there is only one. Run again against the same package, `all_pages_render_check.py` (111 checks),
`page_render_check.py` (21) and `preset_live_check.py` pass.
