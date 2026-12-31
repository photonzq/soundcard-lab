"""The notes that describe the 3D drawing brought in step with the shared module wf3dview.js (framework_plan.md,
Sections 181.5 and 181.6): interfaces.md's Settings list (Section 9.14, now 3D drawing), the decay views' plot
(Section 13.10: the drawing, Projection, the gimbal and Reset view, the checks), the 3D waterfall window's drawing
(Section 35.4) and the zoom window's list of checks; the manual's Chapter 9 (the decay pop-up's Projection) and its source
map; the frontend README's line on the waterfall page check. Each replacement is exact text with the count it must
have; a file is written only when every count matches, with its own line endings, and new lines outside tables are at
most 120 characters.

Usage:  python edit_wf3dview_notes.py <repository root>
"""
import sys
from pathlib import Path

EDITS = {
    "notes/framework/interfaces.md": [
        ("The 3D waterfall window has a list of its own beside this one, 3D waterfall drawing (`hdr-wfgl`, kept as `wf`), with\n"
         "the same three choices and Automatic as the default, so that the two drawings can be set apart; Section 35.4 says what\n"
         "it draws (framework_plan.md, Sections 156.11 to 156.13).",
         "The 3D views have a list of their own beside this one, 3D drawing (`hdr-wfgl`, kept as `wf`), with the same three\n"
         "choices and Automatic as the default, so that the two drawings can be set apart; it chooses for the 3D waterfall\n"
         "window and the FRA page's decay views alike (framework_plan.md, Section 181.5, the user's S1; until then it was\n"
         "named 3D waterfall drawing and held for the 3D waterfall window alone). Sections 35.4 and 13.10 say what each draws\n"
         "(framework_plan.md, Sections 156.11 to 156.13 and 181.6).", 1),
        ("The plot draws the slices one behind another in 3D with `wf3d.js` at 45 degrees, each slice $0.55$ of the plot's height,",
         "The plot draws the slices one behind another in 3D through the shared 3D view (`wf3dview.js`, as the 3D waterfall\n"
         "window does, Section 35.4) at 45 degrees, each slice $0.55$ of the plot's height,", 1),
        ("frequency, the delay and the level of the slice drawn nearest the pointer, and is emptied by new slices.\n",
         "frequency, the delay and the level of the slice drawn nearest the pointer, and is emptied by new slices.\n"
         "\n"
         "**Drawn by WebGL or in 2D, oblique or in perspective** (framework_plan.md, Sections 181.5 and 181.6). The Settings\n"
         "dialog's 3D drawing (`wf`, Section 9.14) chooses as for the 3D waterfall window: Automatic takes WebGL2 where the\n"
         "browser draws it on a graphics processor, WebGL wherever WebGL2 exists, 2D canvas never. The plot's WebGL area is\n"
         "made when the pop-up opens and given back when it closes, so that a closed pop-up holds no WebGL context. Where\n"
         "WebGL draws, the labels inside the plot area are page text (spans of the class `wf-label`), and the slices drawn are\n"
         "put into the renderer's ring again only when the reply or the thinning changes. **Projection**\n"
         "(`fra-decay-projection`, Oblique or Perspective, kept by the browser) draws the stack in the oblique view above or,\n"
         "where WebGL draws, as a box seen through a camera, its depth the drawn slices' delays from the peak at the back,\n"
         "its labels at their projected places as page text. **Reset view** (`fra-decay-reset-view`) and the gimbal button\n"
         "(`fra-decay-gimbal`) above the plot's right end work in the perspective view as drawn: while the gimbal is on, a\n"
         "drag turns the camera (0.4° a pixel across, 0.3° up and down), the wheel moves it nearer or further, a double click\n"
         "or Reset view brings back its start, 30° to the left of the front and 25° above the floor, and the browser keeps it\n"
         "as `scm-decay-camera`, apart from the 3D waterfall window's. Where the 2D canvas draws, Perspective is drawn oblique\n"
         "and the message line adds \"Perspective needs the WebGL drawing, which this page does not have here (Settings, 3D\n"
         "drawing): drawn oblique.\" The cursor reads through the oblique view's geometry, so the perspective view leaves its\n"
         "line empty.\n", 1),
        ("requests, the form's pairs, the band line, the drawing, the cursor, the slices drawn, Save CSV, a refusal);\n"
         "`fra_page_check.js` loads `wf3d.js` and `fra_decay.js` with the page.",
         "requests, the form's pairs, the band line, the drawing, the cursor, the slices drawn, Save CSV, the 2D drawing's\n"
         "Perspective note, WebGL by the software renderer with its labels as page text, the perspective view, the camera\n"
         "and Reset view, the WebGL area given back on closing, a refusal); `fra_page_check.js` loads `wf3d.js`, `sgramgl.js`,\n"
         "`wf3dgl.js`, `wf3dview.js` and `fra_decay.js` with the page.", 1),
        ("drawing is design B of the plan's Section 80.3 (its functions in `frontend/web/wf3d.js`, shared with the zoom\n"
         "spectrum window, Section 40.5): the picture is",
         "drawing is design B of the plan's Section 80.3 (its functions in `frontend/web/wf3d.js`, shared with the zoom\n"
         "spectrum window, Section 40.5; the picture kept and drawn by the shared 3D view, `frontend/web/wf3dview.js`, which\n"
         "the FRA page's decay views take too, Section 13.10, framework_plan.md, Section 181.6): the picture is", 1),
        ("**Drawn by WebGL2** (framework_plan.md, Sections 156.11 to 156.13). The Settings dialog's 3D waterfall drawing (Section\n"
         "9.14) decides whether the window's slices are drawn by WebGL2:",
         "**Drawn by WebGL2** (framework_plan.md, Sections 156.11 to 156.13). The Settings dialog's 3D drawing (Section 9.14)\n"
         "decides whether the window's slices are drawn by WebGL2:", 1),
        ("slices in front hiding those behind them by a depth test (`frontend/web/wf3dgl.js`). The times inside the plot area are\n"
         "page text (spans of the class `wf-label`), so that no 2D canvas lies over the picture.",
         "slices in front hiding those behind them by a depth test (`frontend/web/wf3dgl.js`; the choice, the renderer's ring,\n"
         "the labels and the perspective view kept by the shared 3D view, `frontend/web/wf3dview.js`, framework_plan.md,\n"
         "Section 181.6). The times inside the plot area are page text (spans of the class `wf-label`), so that no 2D canvas\n"
         "lies over the picture.", 1),
        ("`waterfall_page_check.js` (with `wf3d.js`)", "`waterfall_page_check.js` (with `wf3d.js` and `wf3dview.js`)", 1),
    ],
    "notes/manual/ch09_fra_page.md": [
        ("Room, for a room's modes, or Speaker, for a loudspeaker's drive units ([@sec:decay-views]).\n",
         "Room, for a room's modes, or Speaker, for a loudspeaker's drive units ([@sec:decay-views]). Its **Projection** draws\n"
         "the slices Oblique or, where WebGL2 draws them as **3D drawing** in the Settings dialog's Display section chooses, in\n"
         "Perspective, a box turned by dragging while the gimbal button above the plot is on; **Reset view** brings back its\n"
         "start, and the cursor reads the slices in the oblique view.\n", 1),
    ],
    "notes/manual/source_map.md": [
        ("`fra_math.js` (`gateErrorSpans`), `fra_decay.js`, `gateway/src/fra_calc.cpp` (`fra_impulse_gate`) |",
         "`fra_math.js` (`gateErrorSpans`), `fra_decay.js`, `wf3dview.js` (P181.5, P181.6; I13.10, the pop-up's Projection), "
         "`gateway/src/fra_calc.cpp` (`fra_impulse_gate`) |", 1),
    ],
    "frontend/README.md": [
        ("runs the 3D waterfall window's `waterfall.js`, with `display.js`, `plot.js`, `units.js` and `colormaps.js`, in Node\n",
         "runs the 3D waterfall window's `waterfall.js`, with `display.js`, `plot.js`, `units.js`, `colormaps.js` and the 3D\n"
         "drawing's `wf3d.js`, `sgramgl.js`, `wf3dgl.js` and `wf3dview.js`, in Node\n", 1),
    ],
}


def main():
    root = Path(sys.argv[1])
    out = {}
    for name, edits in EDITS.items():
        raw = (root / name).read_bytes()
        crlf = b"\r\n" in raw
        text = raw.decode("utf-8").replace("\r\n", "\n")
        for old, new, want in edits:
            got = text.count(old)
            if got != want:
                raise SystemExit(f"nothing written: {name}: found {got} times, not {want}: {old[:70]!r}")
            # a fragment of a table's row (the source map's) is exempt, as the rows themselves are
            at = text.index(old)
            in_row = text.rfind("\n", 0, at) + 1 < at and text[text.rfind("\n", 0, at) + 1] == "|"
            long = [s for s in new.split("\n") if not s.startswith("|") and len(s) > 120]
            if long and not in_row:
                raise SystemExit(f"nothing written: {name}: lines over 120 characters: {long}")
            text = text.replace(old, new)
        out[name] = (text, crlf)
    for name, (text, crlf) in out.items():
        (root / name).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print(f"{name}: {len(EDITS[name])} edits")


if __name__ == "__main__":
    main()
