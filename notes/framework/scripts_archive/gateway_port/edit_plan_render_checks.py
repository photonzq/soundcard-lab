"""framework_plan.md after the render checks were fixed (frontend_edits/edge_cleanup.py and the usability check's
Generator steps): the refused WebSocket connections of Section 36.8 explained and gone, and Section 36.9's account of
the checks after the retirement corrected. Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")


def replace(old, new):
    global s
    n = s.count(old)
    if n != 1:
        sys.exit(f"expected one match, found {n}: {old[:70]!r}")
    s = s.replace(old, new)


replace("""2. The existing render checks' refused WebSocket connections are not yet explained.
3. The impedance check""",
        """2. The impedance check""")

replace("""**Checks after the retirement.** The 15 check programs, the 13 page checks in Node and the Python checks without an
engine pass on the branch, except `generator_render_check.py`, which already failed on `main` before it: it looks for
the Generator diagram's routing boxes, which the diagram's newer layout no longer draws as it expects. The live checks
ran on `main` after the merge, against the presets built from it, with the tones at $-16$ dBFS: the 18 of
`live_suite.py` and `passthrough_live_check`, `pages_header_check` and `meters_page_render_check` pass, but for the
render checks' refused WebSocket connections of Section 36.8. `sweeper_live_check` first stopped because it found the
engine only through `SCM_ENGINE_BIN`; it now searches the engine's preset builds as the other checks do, and passes.
`usability_interactions_check` fails on the Generator page (its script's `openDialog(1)` throws), as
`generator_render_check` does, on the diagram's newer layout; the pages did not change in the retirement. `start.ps1`
started both programs, served the pages of its checkout, and stopped the engine when the gateway ended.""",
        """**Checks after the retirement.** The 15 check programs, the 13 page checks in Node and the Python checks without an
engine pass, and so do the live checks, run on `main` against the presets built from it with the tones at $-16$ dBFS
(the 18 of `live_suite.py`, `passthrough_live_check`, `pages_header_check`, `meters_page_render_check`,
`usability_interactions_check`). `sweeper_live_check` first stopped because it found the engine only through
`SCM_ENGINE_BIN`; it now searches the engine's preset builds as the other checks do. `start.ps1` started both
programs, served the pages of its checkout, and stopped the engine when the gateway ended.

**The render checks' refused connections, explained.** The "WebSocket connection refused" entries that every render
check reported on both gateways (Section 36.8) came from the checks themselves. Edge's launcher hands over to a
browser process of its own, so ending the process a check started left the browser running with its debugging port
(43 such headless browsers had piled up). A later check asking for the same port reached an old browser, read its
log, whose page still called a gateway long gone, and in `generator_render_check` worked on a page that the old browser
had loaded, so the diagram was never drawn. The checks that start Edge now take a free debugging port
(`page_render_check.free_port`) and end every Edge process of their own temporary profile (`stop_edge`); the old
browsers were ended. `generator_render_check` then passes as it stands. `usability_interactions_check` opened the
dialog of source 1, a row that exists only once added since the Generator page's Add and remove buttons (interfaces.md,
Section 25.4); it now adds a row, converts it to a source, checks the dialog and removes the row again.""")

p.write_text(s, encoding="utf-8", newline="")
print("framework_plan.md updated")
