"""Plan Section 156.9, the spectrogram drawn by WebGL2 (case D4): the design questions, the user's choices, the
prototype as built, what its checks found and what it costs, put after 156.8 (before Section 157), adding no numbered
item; the ignore line is already in .gitignore; the rows of this folder in scripts_archive/README.md. Applied to the
working files of the worktree (their line endings kept).

    python notes_section156_9.py        (from the worktree's root)
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

README_BLOCK = """
## The spectrogram drawn by WebGL2, a prototype (`webgl2d_prototype/`, plan Section 156.9)

| Script | What it does | Output |
|---|---|---|
| `webgl2d_prototype/section156_9.md` | The text of plan Section 156.9, as `notes_section156_9.py` puts it into the plan. | Historical |
| `webgl2d_prototype/edit_page.py` | The main page's changes for the WebGL2 spectrogram beside `sgramgl.js` and `plot.js`'s `useGl`: the display setting `gl` (`display.js`), Spectrogram drawing in the Settings dialog (`settings.js`), the cursor's style (`style.css`), the script tag (`index.html`) and `app.js`'s WebGL branches; `python edit_page.py WORKTREE_ROOT`. | Historical |
| `webgl2d_prototype/sgram_gl_bench.py` | The spectrogram drawn by WebGL2 against the 2D canvas in a headless Edge with the graphics processor allowed, by `sgram_draw_bench.py`'s method: the stream's processor time by process, a row, the draw after a change of the colour map, a draw; `python sgram_gl_bench.py [--seconds 10] [--rounds 3] [--json FILE]`, the JSON to the ignored `research_records/webgl2d_prototype/local/`. | Historical |
| `webgl2d_prototype/notes_section156_9.py` | Plan Section 156.9 put after 156.8 and these rows. | Historical |
"""


def rewrite(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    out = fn(raw.replace("\r\n", "\n"))
    path.write_bytes((out.replace("\n", "\r\n") if crlf else out).encode("utf-8"))


def plan_edit(text):
    sec = (HERE / "section156_9.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
    if "\n### 156.9 " in text:
        raise SystemExit("plan: a 156.9 is there already")
    anchor = "\n## 157. "
    if text.count(anchor) != 1 or text.count("\n### 156.8 ") != 1:
        raise SystemExit("plan: Section 157 or 156.8 not found once")
    i = text.index(anchor)
    return text[:i].rstrip("\n") + "\n\n" + sec.rstrip("\n") + "\n" + text[i:]


def readme_edit(text):
    if "`webgl2d_prototype/" in text:
        raise SystemExit("README: the rows are there already")
    return text.rstrip("\n") + "\n" + README_BLOCK


if __name__ == "__main__":
    rewrite(PLAN, plan_edit)
    rewrite(README, readme_edit)
    print("written", PLAN, README)
