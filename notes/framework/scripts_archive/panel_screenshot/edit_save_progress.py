"""The picture menu's indicator while a picture is saved, copied or uploaded, as the user chose (plan Section 170.11,
case B, the bar after about 300 ms; as built, 170.12): frontend/web/capture.js (the line, the disabled items, the
waiting cursor, the progress bar after PROGRESS_DELAY_MS, the outcome only for the picture still shown),
frontend/web/style.css (the bar's row kept when idle, the waiting cursor) and frontend/checks/capture_check.py (the
same with the browser's PNG encoder slowed in the page).

Each edit replaces a text found exactly once in HEAD's version of its file (git show HEAD:<path>), so that the result
is HEAD's text plus these hunks alone; written to the working file with the line endings it has there (the Drive
checkout holds the code with CRLF; git stores LF). Every new line outside a table is at most 120 characters.

Usage, from anywhere:
    python edit_save_progress.py <repository root> [--check]
--check writes nothing and says, for each file, whether the working file already holds HEAD's text with the edits.
commit_save_progress.py imports expected() to rebuild the same texts.
"""
import subprocess
import sys
from pathlib import Path

CAPTURE = "frontend/web/capture.js"
STYLE = "frontend/web/style.css"
CHECK = "frontend/checks/capture_check.py"

EDITS = {
    CAPTURE: [
        (r"""// clipboard) or keeps it in the data folder (pictures/, through POST /api/data/upload). Shift with the right-click
// leaves the browser's own menu.
""",
         r"""// clipboard) or keeps it in the data folder (pictures/, through POST /api/data/upload), saying so while it works.
// Shift with the right-click leaves the browser's own menu.
"""),
        (r"""    const MARGIN_WAIT_MS = 400;    // the longest wait for the page's drawing after a margin's right-click
""",
         r"""    const MARGIN_WAIT_MS = 400;    // the longest wait for the page's drawing after a margin's right-click
    // The wait before the menu's progress bar shows while a picture is saved, copied or uploaded: about 300 ms, the
    // user's choice, so that a fast save shows the line's text alone (framework_plan.md, Sections 170.11 and 170.12)
    const PROGRESS_DELAY_MS = 300;
"""),
        (r"""    let menu = null, picture = null, ticket = 0;
""",
         r"""    let menu = null, picture = null, ticket = 0, busy = null;  // busy: a save in progress, with its bar's timer
"""),
        (r"""            '<p class="small capture-msg" role="status"></p>';
""",
         r"""            '<p class="small capture-msg" role="status"></p>' +
            '<progress class="capture-progress" aria-label="Picture in progress"></progress>';
"""),
        (r"""            if (b && picture) act(b.dataset.do, picture);
""",
         r"""            if (b && picture && !busy) act(b.dataset.do, picture);
"""),
        (r"""    async function act(what, pic) {
        try {
            if (what === "copy") {
""",
         r"""    // A save, a copy or an upload in progress (framework_plan.md, Section 170.12, the user's case B of 170.11): every
    // item disabled, the line saying what is done, the waiting cursor (aria-busy), and the browser's progress bar
    // without a value, in the row the menu always keeps for it, once the work has taken PROGRESS_DELAY_MS.
    function working(text) {
        for (const b of menu.querySelectorAll("button")) b.disabled = true;
        menu.setAttribute("aria-busy", "true");
        say(text);
        const bar = menu.querySelector(".capture-progress");
        busy = {timer: setTimeout(() => bar.classList.add("shown"), PROGRESS_DELAY_MS)};
    }

    // The end of it: the bar hidden and its timer stopped, and the items enabled again when asked.
    function idle(enable) {
        if (busy) clearTimeout(busy.timer);
        busy = null;
        menu.querySelector(".capture-progress").classList.remove("shown");
        menu.removeAttribute("aria-busy");
        if (enable) for (const b of menu.querySelectorAll("button")) b.disabled = false;
    }

    async function act(what, pic) {
        // The outcome goes on the line only while the menu still shows this picture: a right-click meanwhile (open)
        // moves the ticket on, and the work then ends unseen, as it does when the menu is closed.
        const mine = ticket;
        const done = text => {
            if (mine !== ticket) return;
            idle(true);
            say(text);
        };
        // synchronous, so that the copy's write below still starts in the click (Section 171.3)
        working(what === "copy" ? "Copying the picture…" : what === "data" ? "Saving to the data folder…"
                                                                            : "Saving the picture…");
        try {
            if (what === "copy") {
"""),
        (r"""                say("Copied to the clipboard.");
""",
         r"""                done("Copied to the clipboard.");
"""),
        (r"""                say(`Sent to the browser's downloads as ${pic.name}.`);
""",
         r"""                done(`Sent to the browser's downloads as ${pic.name}.`);
"""),
        (r"""                say(a && a.message ? a.message
                                   : r.ok ? `Saved to the data folder as ${PICTURES_DIR}/${pic.name}.`
                                          : `Not saved: the gateway answered ${r.status}.`);
""",
         r"""                done(a && a.message ? a.message
                                    : r.ok ? `Saved to the data folder as ${PICTURES_DIR}/${pic.name}.`
                                           : `Not saved: the gateway answered ${r.status}.`);
"""),
        (r"""            say(`Not done: ${e && e.message ? e.message : e}`);
""",
         r"""            done(`Not done: ${e && e.message ? e.message : e}`);
"""),
        (r"""        const mine = ++ticket;
        picture = null;
        for (const b of menu.querySelectorAll("button")) b.disabled = true;
""",
         r"""        const mine = ++ticket;
        picture = null;
        idle(false);  // a save of the picture before goes on unseen: its bar and its waiting cursor go
        for (const b of menu.querySelectorAll("button")) b.disabled = true;
"""),
    ],
    STYLE: [
        (r""".capture-menu .capture-msg { margin: 2px 0 0; height: 32px; overflow: hidden; overflow-wrap: anywhere; }
""",
         r""".capture-menu .capture-msg { margin: 2px 0 0; height: 32px; overflow: hidden; overflow-wrap: anywhere; }
/* The browser's own progress bar while a picture is saved, copied or uploaded, shown once the work has taken 300 ms;
   its row is kept when idle, so that the menu's height never changes (framework_plan.md, Section 170.12). */
.capture-menu .capture-progress { width: 100%; visibility: hidden; }
.capture-menu .capture-progress.shown { visibility: visible; }
.capture-menu[aria-busy="true"] { cursor: progress; }
"""),
    ],
    CHECK: [
        (r"""  the browser's own menu;
""",
         r"""  the browser's own menu; while an item works (framework_plan.md, Section 170.12), with the browser's PNG encoder
  slowed in the page, the line says so with every item disabled and the menu busy, the progress bar shows in its
  kept row only after 300 ms and goes with the outcome, the menu's height never changes, and a right-click meanwhile
  keeps the earlier save's outcome off the new picture's line;
"""),
        (r"""COPY_BUTTON = """,
         r'''# The browser's PNG encoder slowed in the page by DELAY ms (the callback of toBlob held back), for the checks of a
# save in progress; FAST_PNG puts the browser's own back.
SLOW_PNG = """(() => {{ window.__ownToBlob = window.__ownToBlob || HTMLCanvasElement.prototype.toBlob;
  HTMLCanvasElement.prototype.toBlob = function (cb, ...rest) {{
    return window.__ownToBlob.call(this, blob => setTimeout(() => cb(blob), {delay}), ...rest); }};
  return true; }})()"""
FAST_PNG = """(() => { if (window.__ownToBlob) HTMLCanvasElement.prototype.toBlob = window.__ownToBlob;
  return true; })()"""
# The menu while an item works: the line, busy, the bar shown, its row's height, every item disabled, the menu's height
BUSY = """(() => { const m = document.querySelector('.capture-menu'), p = m.querySelector('.capture-progress');
  return {msg: m.querySelector('.capture-msg').textContent, busy: m.getAttribute('aria-busy') === 'true',
          bar: getComputedStyle(p).visibility === 'visible', row: p.getBoundingClientRect().height,
          disabled: [...m.querySelectorAll('button')].every(b => b.disabled),
          height: Math.round(m.getBoundingClientRect().height)}; })()"""
SAVE_NOW = "(() => {{ document.querySelector('.capture-menu [data-do=save]').click(); return " + "{busy}" + "; }})()"


async def busy_state(cdp, until, timeout):
    t0 = time.monotonic()
    while True:
        s = await cdp.js(BUSY)
        if until(s) or time.monotonic() - t0 > timeout:
            return s, time.monotonic() - t0
        await asyncio.sleep(0.05)


async def menu_in_progress(cdp):
    print("the menu while a save works (Section 170.12)")
    g = await cdp.js(RECT.format(canvas="scopePlot.canvas"))
    x, y = g["vx"] + g["l"] / 2, g["vy"] + g["t"] + g["ph"] / 2
    await right_click(cdp, x, y)
    m = await menu_state(cdp, lambda m: m and m["open"] and m["enabled"])
    idle = await cdp.js(BUSY)
    check("  idle: the bar hidden, its row kept, the menu not busy",
          m and m["open"] and not idle["bar"] and idle["row"] > 0 and not idle["busy"], idle)
    await cdp.js(SLOW_PNG.format(delay=1200))
    now = await cdp.js(SAVE_NOW.format(busy=BUSY))
    check("  Save picture, slow encoder: at once the line says so, every item disabled, the menu busy, no bar yet",
          now["msg"] == "Saving the picture…" and now["disabled"] and now["busy"] and not now["bar"], now)
    s, t = await busy_state(cdp, lambda s: s["bar"], 1.0)
    check(f"  the bar shows after about 300 ms ({t:.2f} s after the click's answer), the menu's height unchanged",
          s["bar"] and 0.15 <= t <= 0.9 and s["height"] == idle["height"] and s["busy"], (s, idle["height"]))
    s, t = await busy_state(cdp, lambda s: s["msg"].startswith("Sent to the browser's downloads as "), 5.0)
    check("  the outcome: the line says what was done, the bar hidden, the items enabled, the menu not busy",
          s["msg"].startswith("Sent to the browser's downloads as ") and not s["bar"] and not s["disabled"] and
          not s["busy"] and s["height"] == idle["height"], s)
    await cdp.js(SAVE_NOW.format(busy=BUSY))
    await right_click(cdp, x, y - 40)  # above the menu, which lies where the first right-click was
    m = await menu_state(cdp, lambda m: m and m["open"] and m["enabled"])
    await asyncio.sleep(1.6)  # the first save's encoder answers 1.2 s after its click
    s = await cdp.js(BUSY)
    check("  a right-click during a slow save: the new picture's name stays on the line, no bar, the menu not busy",
          bool(NAME.match(s["msg"])) and not s["bar"] and not s["busy"] and not s["disabled"], s)
    await cdp.js(FAST_PNG)
    await cdp.key("Escape")
    await menu_state(cdp, lambda m: m and not m["open"])


COPY_BUTTON = '''),
        (r"""            await menu(cdp, downloads, uploads)
""",
         r"""            await menu(cdp, downloads, uploads)
            await menu_in_progress(cdp)
"""),
    ],
}


def head_text(root, path):
    out = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "show", "HEAD:" + path],
                         capture_output=True, check=True).stdout
    return out.decode("utf-8")


def apply(text, path):
    for old, new in EDITS[path]:
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"{path}: the text to replace occurs {count} times: {old[:70]!r}")
        long = [line for line in new.split("\n") if not line.startswith("|") and len(line) > 120]
        if long:
            raise SystemExit(f"{path}: new lines over 120 characters: {long}")
        text = text.replace(old, new)
    return text


def expected(root):
    """HEAD's text of each changed file with these edits (LF), by path."""
    return {path: apply(head_text(root, path), path) for path in EDITS}


def on_disk(text, target):
    """The text with the line endings the working file has (CRLF where it holds any)."""
    crlf = target.exists() and b"\r\n" in target.read_bytes()
    return (text.replace("\n", "\r\n") if crlf else text).encode("utf-8")


def main():
    root = Path(sys.argv[1])
    check = "--check" in sys.argv[2:]
    for path, text in expected(root).items():
        target = root / path
        data = on_disk(text, target)
        if check:
            same = target.read_bytes() == data
            print(f"{path}: {'holds the edits' if same else 'DIFFERS from HEAD with the edits'}")
        else:
            target.write_bytes(data)
            lines = data.count(b"\n")
            print(f"{path}: written, {lines} lines")


if __name__ == "__main__":
    main()
