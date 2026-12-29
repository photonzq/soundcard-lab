"""The main screen's state marks in colours of an existing palette made for dark backgrounds, the user's choice after
the project palette's muted green (#477A57) and red (#9E403D) proved too dim on the dark theme: the pages' own dark
theme (frontend/web/style.css, :root[data-theme="dark"]), its --ok #6CCB5F for running or listening and its --error
#FF99A4 for a recording; the grey outline stays #6F6F6F. Edits MainActivity.java, android_main_screen.md and its
figure. Every anchor must occur the stated number of times, else nothing is written; line endings kept. Run from the
repository's root: python <this script>
"""
import sys
from pathlib import Path

EDITS = {
    "android/src/scm/app/MainActivity.java": [
        ("""    /**
     * The colours that mark a program's state, and only that, from the project's palette (android_main_screen.md,
     * "Layout and behaviour", the user's choice of the native theme): muted green for running or listening, muted red
     * for a recording, and grey for the outline of any other state.
     */
    private static final int STATE_ACTIVE = 0xFF477A57;
    private static final int STATE_RECORDING = 0xFF9E403D;
    private static final int STATE_OTHER = 0xFF6F6F6F;""",
         """    /**
     * The colours that mark a program's state, and only that (android_main_screen.md, "Layout and behaviour", the
     * user's choice of the native theme), taken from the pages' own dark theme, made for dark backgrounds, as the user
     * chose once the project palette's muted green and red proved too dim there: its --ok for running or listening and
     * its --error for a recording (frontend/web/style.css, :root[data-theme="dark"]); the project palette's grey for
     * the outline of any other state.
     */
    private static final int STATE_ACTIVE = 0xFF6CCB5F;
    private static final int STATE_RECORDING = 0xFFFF99A4;
    private static final int STATE_OTHER = 0xFF6F6F6F;""", 1),
    ],
    "notes/framework/android_main_screen.md": [
        ("""the address, which the user asked for. Use colour only to mark states, from the project's palette:
muted green `#477A57` for a program running or listening, muted red `#9E403D` for the recording dot,
and a grey `#6F6F6F` outline for a program stopped or idle. The console's program tags (engine,
gateway, app) stay in the theme's text colours. Preserve the actual log text for selection and copying.""",
         """the address, which the user asked for. Use colour only to mark states, from the pages' own dark theme
(`frontend/web/style.css`, `:root[data-theme="dark"]`), whose colours are made for dark backgrounds:
its `--ok` green `#6CCB5F` for a program running or listening and its `--error` red `#FF99A4` for the
recording dot, and the project palette's grey `#6F6F6F` for the outline of a program stopped or idle.
The project palette's muted green `#477A57` and red `#9E403D`, tried first, were too dim on the dark
theme (contrast about 2.6 and 2.1 to 1 on a `#303030` background), the user's finding. The console's
program tags (engine, gateway, app) stay in the theme's text colours. Preserve the actual log text for
selection and copying.""", 1),
        ("""- The three programs' states stand in three columns, a word after a mark: a filled dot in the palette's green for
  running or listening, in its red for recording, and a grey outline for every other state.""",
         """- The three programs' states stand in three columns, a word after a mark: a filled dot in the pages' dark-theme
  green for running or listening, in its red for recording, and a grey outline for every other state.""", 1),
    ],
    "notes/framework/figures/android_main_screen.svg": [
        ('fill="#477A57"', 'fill="#6CCB5F"', 2),
    ],
}

out = {}
for path, edits in EDITS.items():
    data = Path(path).read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in data else "\n"
    for old, new, count in edits:
        o, n = old.replace("\n", nl), new.replace("\n", nl)
        if data.count(o) != count:
            sys.exit(f"{path}: anchor found {data.count(o)} times, not {count}; nothing written: {old[:70]!r}")
        data = data.replace(o, n)
    out[path] = data
for path, data in out.items():
    Path(path).write_bytes(data.encode("utf-8"))
    print("written", path)


# The changed bullet of "The first pass as built" wrapped again to the note's width of 120 characters.
def rewrap_bullet(text, start):
    lines = text.split("\n")
    i = next(k for k, line in enumerate(lines) if line.startswith(start))
    j = i + 1
    while j < len(lines) and lines[j].startswith("  ") and not lines[j].startswith("- "):
        j += 1
    body = " ".join(line.strip() for line in lines[i:j])[2:]
    wrapped = textwrap.fill(body, width=120, initial_indent="- ", subsequent_indent="  ",
                            break_long_words=False, break_on_hyphens=False)
    return "\n".join(lines[:i] + wrapped.split("\n") + lines[j:])


import textwrap  # noqa: E402

p = Path("notes/framework/android_main_screen.md")
d = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in d else "\n"
d = rewrap_bullet(d.replace("\r\n", "\n"), "- The three programs' states stand in three columns")
p.write_bytes(d.replace("\n", nl).encode("utf-8"))
print("bullet rewrapped")
