"""Design B of framework_plan.md, Section 165.5, as built on the branch dark-theme: the notes. Writes
  - interfaces.md, Section 9: the dark theme beside the light one (the opening sentence, the names of the accent's
    roles in the table, a table of the dark values, the accent paragraph), the reference [U1] widened to the dark
    dictionary and the new [U14] for Fluent's dark brand step; Section 9.7: the Theme row of the Display settings;
  - framework_plan.md, Section 165.7, appended after Section 165.6, which must be the plan's end.
The numbers are those of the build's checks (theme_check.js; the page checks; the gateway's build and checks), which
the text gives as read. Each old text must occur exactly once; the files' line endings are kept.

Run:  python notes_dark_theme_built.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
IFACE = ROOT / "notes" / "framework" / "interfaces.md"
PLAN = ROOT / "notes" / "framework" / "framework_plan.md"

IFACE_EDITS = [
    ("""The page uses the light theme of Windows 11 apps and the user's own Windows accent, with no colour of its own. Every
colour has a source:""",
     """The page uses the light theme of Windows 11 apps, or their dark theme by the Theme of Section 9.7, and the user's own
Windows accent, with no colour of its own. Every colour has a source; the light theme's are these:"""),
    ("""| Links between the pages | the user's accent, dark shade 2 (`--accent-dark2`) |""",
     """| Links between the pages | the user's accent, dark shade 2 (the accent text, `--accent-text`) |"""),
    ("""| Generator page: wires and buses of what plays | the user's accent, dark shade 1 (`--accent-dark1`), 2 px |""",
     """| Generator page: wires and buses of what plays | the user's accent, dark shade 1 (the accent fill, `--accent-fill`), 2 px |"""),
    ("""the top of `frontend/web/style.css`, and the accent variables `--accent`, `--accent-dark1` and `--accent-dark2` in the
`/theme.css` that the gateway writes.""",
     """the top of `frontend/web/style.css`, and the accent and its shades, `--accent`, `--accent-dark1`, `--accent-dark2`,
`--accent-light2` and `--accent-light3`, in the `/theme.css` that the gateway writes (on this computer the light shades
2 and 3 are `#4CC2FF` and `#99EBFF`). The pages use the shades only through two roles, the accent fill `--accent-fill`
and the accent text `--accent-text`, which `style.css` sets to the dark shades 1 and 2 in the light theme and to the
light shades 2 and 3 in the dark one, as WinUI's `AccentFillColorDefaultBrush` and `AccentTextFillColorPrimaryBrush`
take them [U1]; without a Windows accent the light shades fall back to `#479EF5`, Fluent's `brandWeb` step 100, which
Fluent's dark theme takes for its brand text [U3], [U14].

**The dark theme** (`framework_plan.md`, Sections 165.2 and 165.7) takes WinUI's dark values, the theme dictionary
"Default" of the same file [U1], under the root element's `data-theme="dark"`, which `theme_boot.js` sets in each page's
head (Section 9.7). The trace colours, the marker and the colour maps stay, the Fluent charting palette giving them one
colour for both themes [U4]. The program's own colours take the dark values of the plan's Table 388.

| Role (variable) | Dark value | Source |
|---|---|---|
| Page background (`--page`) | `#202020` | `SolidBackgroundFillColorBase` [U1] |
| Panels (`--panel`) | `#0DFFFFFF` | `CardBackgroundFillColorDefault` [U1] |
| Panel outline (`--panel-stroke`) | `#19000000` | `CardStrokeColorDefault` [U1] |
| Plot background (`--plot`) | `#2C2C2C` | `SolidBackgroundFillColorQuarternary` [U1] |
| Plot grid (`--grid`) | `#15FFFFFF` | `DividerStrokeColorDefault` [U1] |
| Plot frame and ticks (`--frame`) | `#18FFFFFF` | `ControlStrokeColorSecondary` [U1] |
| Text (`--text`) | `#FFFFFF` | `TextFillColorPrimary` [U1] |
| Secondary text, axis labels (`--text2`) | `#C5FFFFFF` | `TextFillColorSecondary` [U1] |
| Disabled text (`--text-disabled`) | `#5DFFFFFF` | `TextFillColorDisabled` [U1] |
| Status: running, warning, error (`--ok`, `--warning`, `--error`) | `#6CCB5F`, `#FCE100`, `#FF99A4` | `SystemFillColorSuccess`, `SystemFillColorCaution`, `SystemFillColorCritical` [U1] |
| Accent fill, accent text (`--accent-fill`, `--accent-text`) | the accent's light shades 2 and 3 | as above [U1], [U2] |
| Buttons (`--button-fill-rest`, `--button-stroke-rest`) | `#0FFFFFFF`, `#8BFFFFFF` | `ControlFillColorDefault`, `ControlStrongStrokeColorDefault` [U1] |
| Disabled buttons (`--button-fill-disabled`, `--button-stroke-disabled`) | `#0BFFFFFF`, `#12FFFFFF` | `ControlFillColorDisabled`, `ControlStrokeColorDefault` [U1] |
| Dialog and tip outline (`--surface-stroke`) | `#66757575` | `SurfaceStrokeColorDefault` [U1] |
| Boxed axes' ticks (`--axis-stroke`) | `#8BFFFFFF` | `ControlStrongStrokeColorDefault` [U1] |
| Lines at zero in the scope (`--zero`) | `#24FFFFFF` | White at the light value's opacity |
| What hover and press mix in (`--shade`) | white (black in the light theme) | As WinUI's dark controls lighten |

The close button keeps the light theme's red `#C42B1C` under the pointer, with white text, in both themes
(`--close-hover`). `color-scheme` follows the theme, so that the browser draws its own canvas, scrollbars and form
controls light or dark with it."""),
    ("""| Low-power drawing | `lowPower`, false by default |""",
     """| Theme | `theme`, `"system"` (the default), `"light"` or `"dark"` | System follows the light or dark setting that the browser reports (`prefers-color-scheme`), the system's unless the browser's own appearance setting overrides it; Light and Dark hold. `theme_boot.js`, the only script in each page's head, reads the choice before the first paint and sets the root element's `data-theme` to `light` or `dark`, on which `style.css` keys the dark values (Section 9); each change of it raises the event `scm-theme` on the document, on which `plot.js` and `lockin.js` read the colours again and draw again. A choice made in the gear or in another tab reaches it through `display.js`. |
| Low-power drawing | `lowPower`, false by default |"""),
    ("""- [U1] Microsoft, WinUI (microsoft-ui-xaml), `controls/dev/CommonStyles/Common_themeresources_any.xaml`, light theme
  dictionary, at commit `43873f24f230a3825ce324b708fd7f32acdfd5ea` (MIT licence).""",
     """- [U1] Microsoft, WinUI (microsoft-ui-xaml), `controls/dev/CommonStyles/Common_themeresources_any.xaml`, the light
  theme dictionary "Light" and the dark theme dictionary "Default", at commit `43873f24f230a3825ce324b708fd7f32acdfd5ea`
  (MIT licence)."""),
    ("""  https://gist.github.com/mikhailov-work/6a308c20e494d9e0ccc29036b28faa7a
""",
     """  https://gist.github.com/mikhailov-work/6a308c20e494d9e0ccc29036b28faa7a
- [U14] Microsoft, Fluent UI, `packages/tokens/src/alias/darkColor.ts`, at commit
  `d0836b9c2607ef5ba8da3b776af48780aa419478` (MIT licence): in the dark theme `colorBrandForeground1` takes the brand
  ramp's step 100.
  https://github.com/microsoft/fluentui/blob/d0836b9c2607ef5ba8da3b776af48780aa419478/packages/tokens/src/alias/darkColor.ts
"""),
]

PLAN_END = """- **The accent's names**: the same two names redefined in the dark theme, or two role names (Section 165.4, item 3).
"""
PLAN_NEW = PLAN_END + r"""
### 165.7 Design B as built: the theme kept by each browser, chosen in the gear

The user chose design B: a choice of System, Light or Dark kept by each browser, in the gear's dialog, shared by every
page. The build, on the branch `dark-theme`, takes for the program's own colours the dark values that Table 388
proposes, and for the accent two role names, which the user may still change; it carries out the items of Section
165.4 as follows.

- **The choice and its head script.** `frontend/web/theme_boot.js`, the only script in each of the fourteen pages' heads,
  after their stylesheets, reads the choice from the browser's display settings (`scm-display`, its new field `theme`)
  before the page first paints, and sets the root element's attribute `data-theme` to `light` or `dark`: Dark and Light
  hold, System follows the media query `prefers-color-scheme` [WB4] and follows its changes. Each change of the
  attribute raises the event `scm-theme` on the document. `display.js` keeps the field with the other display
  settings and passes a choice made in the gear, or in another tab through the storage event, to the head script.
- **The gear.** The dialog's Display section begins with a Theme row, System, Light or Dark, and its information says
  what each does (`frontend/web/settings.js`).
- **The colours.** `style.css` gives `:root` the accent's roles, `--accent-fill` and `--accent-text`, on the dark
  shades 1 and 2, the program's own colours as variables, and `color-scheme: light`; a block
  `:root[data-theme="dark"]` sets `color-scheme: dark` and the dark values of Table 388, the roles on the light shades
  2 and 3. The 19 uses of `--accent-dark1` and the 5 of `--accent-dark2` in the stylesheets and two scripts became the
  roles, and the eight lines of Section 165.4, item 2, take the variables; the close button keeps `#C42B1C`. The
  Generator page's table preview draws its midline in the frame colour. These mechanical edits were made by
  `scripts_archive/dark_theme/build_theme_pages.py`.
- **The plots.** `plot.js` and `lockin.js`, which emptied their colour caches and redrew on a change of the media query,
  now do so on `scm-theme`, which covers both the choice and the system's setting; `backdropOf` (`display.js`) starts
  from the dark page's colour in the dark theme.
- **The gateway.** It reads the accent's light shades 2 and 3 with the dark ones (`read_accent`,
  `gateway/src/gw_core.cpp`) and writes them into `/theme.css` as `--accent-light2` and `--accent-light3`, with
  `#479EF5` without a Windows accent [W34], [W35]; on this computer they are `#4CC2FF` and `#99EBFF`. The Python reader
  that the render checks use for their stand-in `/theme.css` reads them too (`frontend/scm_client/accent.py`).

**Checks.** `frontend/checks/theme_check.js` drives `theme_boot.js` and `display.js` with a stored choice and a media
query it sets: Dark on a light system and Light on a dark one hold, System follows the system and its change, a choice
from the gear overrides the system's change, unreadable storage and an unknown choice fall back to System, and another
display setting keeps the theme in storage; it checks every variable of the dark block against Table 388, that the
trace colours are not redefined, that the accent's shade names remain only in the two roles, and that each page loads
the head script after its stylesheets. All 63 of its checks pass, and all 33 page checks pass, three of them
(`display_check.js`, `replies_check.js`, `settings_check.js`) taught that the head holds `theme_boot.js` before the
body's scripts. `scripts_archive/dark_theme/dark_shots.py` drew the fourteen pages in a headless Edge with the choice
Dark, each with `data-theme` dark and no exception, the main page also with the gear's dialog open and once in the light
theme; looked at by eye, the dark pages show the dark plot areas with their faint grids and legible axis labels, the
links and primary buttons in the accent's light shades, and the browser's own controls dark, and the light theme is as
before. The engine and the gateway build with ASIO in a folder of the branch's own (`build.ps1` with the checks), with
one warning, C4456 in `gateway/checks/queue_check.cpp`, a file this change does not touch; all 11 engine diagnostics
and all 43 gateway check programs pass. No gateway was started to serve the new `/theme.css`, since a gateway attaches
to whatever engine runs on the computer; the stand-in of the render checks served the same five shades.
"""


def edit(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit(f"{text.count(old)} matches for the {label} anchor: {old[:60]!r}")
    return text.replace(old, new)


def main():
    raw = IFACE.read_bytes()
    crlf = b"\r\n" in raw
    t = raw.decode("utf-8").replace("\r\n", "\n")
    for i, (old, new) in enumerate(IFACE_EDITS):
        t = edit(t, old, new, f"interface {i + 1}")
    IFACE.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    raw = PLAN.read_bytes()
    crlf = b"\r\n" in raw
    t = raw.decode("utf-8").replace("\r\n", "\n")
    if not t.endswith(PLAN_END):
        raise SystemExit("Section 165.6 is no longer the plan's end: place Section 165.7 by hand")
    t = edit(t, PLAN_END, PLAN_NEW, "plan")
    PLAN.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("edited the interface note and the plan")


if __name__ == "__main__":
    main()
