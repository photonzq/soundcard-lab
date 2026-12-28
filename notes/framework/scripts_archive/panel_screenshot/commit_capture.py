"""The picture of a plot panel as built (plan Section 170, the user's choices of 170.5 and after): frontend/web/capture.js
(new, this work's own) and the edits to the shared files that it needs:

- display.js: ScmDisplay.nextDraw(timeout), resolved after the next drawing of any scheduler, for a margin's
  right-click;
- plot.js and lockin.js: each Plot registered in globalThis.ScmPlots;
- sgramgl.js: the WebGL area keeps its last frame's list and repaint() draws it again, so that the capture copies the
  plot area in the task that drew it (preserveDrawingBuffer stays false);
- style.css: the menu's layout;
- the 13 pages with plots: capture.js loaded just before header.js, the last script;
- files.html: the Upload's file chooser offers PNG too;
- gateway/src/files.cpp: the data folder's upload takes PNG files; gateway/checks/files_check.cpp: a PNG kept, the
  messages that name the kinds.

The notes come from capture_notes.py (EDITS), when it is there. Two uses, from the repository's root:

    python commit_capture.py export <folder>     HEAD's tree with these edits and the own files, for a clean build
    python commit_capture.py <commit message file> <own path> ...   commit, as ../remote_fra_example/commit_example.py
"""
import importlib.util
import io
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
OWN = ["frontend/web/capture.js", "frontend/checks/capture_check.py"]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


DISPLAY = [
    ("""            draw(due);  // requests made during drawing belong to the next frame
""",
     """            draw(due);  // requests made during drawing belong to the next frame
            drawn();
"""),
    ("""    const listeners = [];
""",
     """    const listeners = [];
    // nextDraw's waiters, called after the next drawing of any scheduler (capture.js: a picture taken after the page
    // has drawn the plot without its cursor; framework_plan.md, Section 170.5)
    const drawWaiters = [];
    function drawn() {
        const now = drawWaiters.splice(0);
        for (const w of now) w();
    }
"""),
    ("""        backdropOf, scheduler,
""",
     """        backdropOf, scheduler,
        // A promise that resolves after the next drawing of any of the page's schedulers, or after timeoutMs when none
        // comes (a page that drew nothing for the change).
        nextDraw(timeoutMs = 400) {
            return new Promise(resolve => {
                let done = false;
                const finish = () => { if (!done) { done = true; resolve(); } };
                drawWaiters.push(finish);
                setTimeout(finish, timeoutMs);
            });
        },
"""),
]

PLOT = [
    ("""        allPlots.push(this);
""",
     """        allPlots.push(this);
        (globalThis.ScmPlots ??= []).push(this);  // for the picture of a plot (capture.js; framework_plan.md, Section 170)
"""),
]

LOCKIN = [
    ("""        this.name = name;  // its name for requestDraw
""",
     """        this.name = name;  // its name for requestDraw
        (globalThis.ScmPlots ??= []).push(this);  // for the picture of a plot (capture.js; framework_plan.md, Section 170)
"""),
]

SGRAMGL = [
    ("""        let ops = [], vb = new Float32Array(6 * 1024), vn = 0;
""",
     """        let ops = [], vb = new Float32Array(6 * 1024), vn = 0;
        // the last frame's list, which repaint() draws again: its solid vertices stay in the buffer until the next
        // frame's flush uploads others (draw skips the upload with vn 0)
        let last = null;
"""),
    ("""            flush(plotArea) {
                const list = ops;
""",
     """            flush(plotArea) {
                const list = ops;
                last = list;
"""),
    ("""            lost: () => lost,
""",
     """            // The last frame drawn again, now: for a copy of the canvas in this task (capture.js; framework_plan.md,
            // Section 170), which preserveDrawingBuffer: false would otherwise find cleared once the frame was shown.
            repaint() {
                if (!lost && !gl.isContextLost() && last) draw(last);
            },
            lost: () => lost,
"""),
]

STYLE = [
    (""".info-pop:popover-open { display: block; }
""",
     """.info-pop:popover-open { display: block; }
/* The menu of a plot's picture (capture.js; framework_plan.md, Section 170): opened at the pointer by a right-click on
   a plot, as the information bubbles are, with their border and the browser's own popover colours; its items the
   system's own buttons, one under another, and the line that says what was done in a room of its own, so that no
   message moves the menu. Layout only. */
.capture-menu {
    display: none;
    position: fixed;
    inset: auto;
    margin: 0;
    padding: 6px;
    border: 1px solid var(--surface-stroke);
    box-sizing: border-box;
    width: 260px;
    font-size: 12px;
    line-height: 16px;
}
.capture-menu:popover-open { display: flex; flex-direction: column; gap: 4px; }
.capture-menu button { text-align: left; }
.capture-menu button[hidden] { display: none; }
.capture-menu .capture-msg { margin: 2px 0 0; height: 32px; overflow: hidden; overflow-wrap: anywhere; }
"""),
]

PAGES = ["calibration", "correlation", "filters", "fra", "generator", "impedance", "index", "lockin", "meters", "sweeps",
         "waterfall", "xy", "zoomspectrum"]
# before header.js, the last script (settings_check.js: settings.js right after display.js; replies_check.js: replies.js
# before the page's own scripts)
PAGE_EDIT = [("""<script src="/static/header.js"></script>
""", """<script src="/static/capture.js"></script>
<script src="/static/header.js"></script>
""")]

FILES_HTML = [
    ("""accept=".wav,.rf64,.csv,.txt,.json\"""", """accept=".wav,.rf64,.csv,.txt,.png,.json\""""),
]

FILES_CPP = [
    ("""// data folder's subfolder SUB ("files" when empty; folders joined by "/"), the folders made as needed. A WAV, RF64, CSV
// or text file goes there.""",
     """// data folder's subfolder SUB ("files" when empty; folders joined by "/"), the folders made as needed. A WAV, RF64, CSV,
// text or PNG file goes there (PNG: the pictures of the plots, framework_plan.md, Section 170)."""),
    ("""    if (name.empty() || (!json && ext != ".wav" && ext != ".rf64" && ext != ".csv" && ext != ".txt")) {
        drain();
        json_reply(conn, 400, false, "Not uploaded: the data folder takes WAV, RF64, CSV and text files, and presets, "
                                     "calibration files and fixture calibration sets (.json).", "");""",
     """    if (name.empty() ||
        (!json && ext != ".wav" && ext != ".rf64" && ext != ".csv" && ext != ".txt" && ext != ".png")) {
        drain();
        json_reply(conn, 400, false, "Not uploaded: the data folder takes WAV, RF64, CSV, text and PNG files, and "
                                     "presets, calibration files and fixture calibration sets (.json).", "");"""),
    ("""                         "soundcard-preset, scm-calibration-1 and soundcard-impedance-calibration); the data folder "
                         "takes WAV, RF64, CSV and text files besides.";""",
     """                         "soundcard-preset, scm-calibration-1 and soundcard-impedance-calibration); the data folder "
                         "takes WAV, RF64, CSV, text and PNG files besides.";"""),
]

FILES_CHECK = [
    ("""               "takes WAV, RF64, CSV and text files besides.");""",
     """               "takes WAV, RF64, CSV, text and PNG files besides.");"""),
    ("""    check_int("a file of another kind: HTTP status", http_post(port, "/api/data/upload?dir=sounds&name=run.exe", "MZ").status,
              400);
""",
     """    check_int("a file of another kind: HTTP status", http_post(port, "/api/data/upload?dir=sounds&name=run.exe", "MZ").status,
              400);
    // a picture of a plot (framework_plan.md, Section 170): a PNG kept in pictures/, byte for byte; the gateway does
    // not read a PNG's content, and http_post sends its body as text, so the bytes after the signature hold no zero
    const std::string png = "\\x89PNG\\r\\n\\x1a\\n" "a picture of a plot";
    r = http_post(port, "/api/data/upload?dir=pictures&name=index-scope-20261227-143012.png", png);
    check_text("a PNG into pictures (HTTP status, file)", std::to_string(r.status) + " " + answer_field(r.body, "file"),
               "200 pictures/index-scope-20261227-143012.png");
    read_file(path_join(path_join(data, "pictures"), "index-scope-20261227-143012.png"), &text);
    check_int("  the file written as sent (1 = same)", text == png ? 1 : 0, 1);
"""),
    ("""               "files/y.csv, sounds/M__ller _take_.csv, sounds/takes/a b.csv, sounds/tone 1.csv");""",
     """               "files/y.csv, pictures/index-scope-20261227-143012.png, sounds/M__ller _take_.csv, "
               "sounds/takes/a b.csv, sounds/tone 1.csv");"""),
]

EDITS = {
    "frontend/web/display.js": DISPLAY,
    "frontend/web/plot.js": PLOT,
    "frontend/web/lockin.js": LOCKIN,
    "frontend/web/sgramgl.js": SGRAMGL,
    "frontend/web/style.css": STYLE,
    "frontend/web/files.html": FILES_HTML,
    "gateway/src/files.cpp": FILES_CPP,
    "gateway/checks/files_check.cpp": FILES_CHECK,
}
for p in PAGES:
    EDITS[f"frontend/web/{p}.html"] = PAGE_EDIT

try:
    notes = load("capture_notes", os.path.join(HERE, "capture_notes.py"))
    for path, edits in notes.EDITS.items():
        EDITS.setdefault(path, []).extend(edits)
except FileNotFoundError:
    pass


def head_text(path):
    return subprocess.run(["git", "show", f"HEAD:{path}"], capture_output=True, check=True).stdout.decode("utf-8")


def export(folder):
    data = subprocess.run(["git", "archive", "--format=zip", "HEAD"], capture_output=True, check=True).stdout
    zipfile.ZipFile(io.BytesIO(data)).extractall(folder)
    for path, edits in EDITS.items():
        text = head_text(path)
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"{path}: anchor found {text.count(old)} times: {old[:60]!r}")
            text = text.replace(old, new)
        with open(os.path.join(folder, path), "wb") as f:
            f.write(text.encode("utf-8"))
    for path in OWN:
        shutil.copyfile(os.path.join(ROOT, path), os.path.join(folder, path))
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    print(f"exported HEAD {head} with {len(EDITS)} edited files and {len(OWN)} own files to {folder}")


if __name__ == "__main__":
    if sys.argv[1] == "export":
        export(sys.argv[2])
    else:
        commit_example = load("commit_example", os.path.join(HERE, "..", "remote_fra_example", "commit_example.py"))
        commit_example.EDITS = EDITS
        commit_example.main()
