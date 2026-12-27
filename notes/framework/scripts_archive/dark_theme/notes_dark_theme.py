"""framework_plan.md, Section 165: what a dark theme of the pages would take (Eqs. 565 and 566, Tables 388 and 389,
Figures 487 to 490), appended after Section 164, which must be the plan's last section; and the references [W31] to
[W35] after [W30] and [WB4] to [WB6] after [WB3]. The numbers are those of dark_theme_numbers.py in this folder and the
figures those of ../fig_dark_theme.py. The plan's line endings are kept. Each anchor must occur exactly once.

Run:  python notes_dark_theme.py <repository root>
"""
import re
import sys
from pathlib import Path

PLAN = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"

W_ANCHOR = r"""  https://learn.microsoft.com/windows-hardware/drivers/audio/audio-signal-processing-modes
"""
W_NEW = W_ANCHOR + r"""- [W31] Microsoft, WinUI (microsoft-ui-xaml), `controls/dev/CommonStyles/Common_themeresources_any.xaml`, at commit
  `43873f24f230a3825ce324b708fd7f32acdfd5ea` (MIT licence): the theme dictionaries "Light" and "Default", the latter
  the dark theme, with the colours of Table 388 (`SolidBackgroundFillColorBase`, `TextFillColorPrimary` and the
  others), `AccentFillColorDefaultBrush` on `SystemAccentColorDark1` in the light theme and `SystemAccentColorLight2`
  in the dark one, `AccentTextFillColorPrimaryBrush` on `SystemAccentColorDark2` and `SystemAccentColorLight3`, and
  `TextOnAccentFillColorPrimary` `#FFFFFF` and `#000000`.
  https://github.com/microsoft/microsoft-ui-xaml/blob/43873f24f230a3825ce324b708fd7f32acdfd5ea/controls/dev/CommonStyles/Common_themeresources_any.xaml
- [W32] Microsoft, UISettings.GetColorValue method (the user's accent colour and its dark and light shades, the
  `UIColorType` values `AccentDark1` to `AccentDark3` and `AccentLight1` to `AccentLight3`).
  https://learn.microsoft.com/en-us/uwp/api/windows.ui.viewmanagement.uisettings.getcolorvalue
- [W33] Microsoft, Fluent UI charts, `packages/charts/react-charts/library/src/utilities/colors.ts`, at commit
  `d0836b9c2607ef5ba8da3b776af48780aa419478` (MIT licence): the qualitative palette, whose entries 1 to 10 hold one
  colour for both themes (index 0 the light theme's or the only one, index 1 the dark theme's where given), and
  `getThemeSpecificColor`, which falls back to index 0.
  https://github.com/microsoft/fluentui/blob/d0836b9c2607ef5ba8da3b776af48780aa419478/packages/charts/react-charts/library/src/utilities/colors.ts
- [W34] Microsoft, Fluent UI, `packages/tokens/src/global/brandColors.ts`, `brandWeb`, at commit
  `d0836b9c2607ef5ba8da3b776af48780aa419478` (MIT licence): step 80 `#0f6cbd`, step 100 `#479ef5`.
  https://github.com/microsoft/fluentui/blob/d0836b9c2607ef5ba8da3b776af48780aa419478/packages/tokens/src/global/brandColors.ts
- [W35] Microsoft, Fluent UI, `packages/tokens/src/alias/darkColor.ts`, at commit
  `d0836b9c2607ef5ba8da3b776af48780aa419478` (MIT licence): in the dark theme `colorBrandForeground1` takes the brand
  ramp's step 100 and `colorBrandBackground` its step 70.
  https://github.com/microsoft/fluentui/blob/d0836b9c2607ef5ba8da3b776af48780aa419478/packages/tokens/src/alias/darkColor.ts
"""

WB_ANCHOR = r"""  read 15 December 2026. https://developer.mozilla.org/en-US/docs/Web/API/WebGL2RenderingContext
"""
WB_NEW = WB_ANCHOR + r"""- [WB4] MDN, `prefers-color-scheme`, first paragraph: the media feature detects whether the user has requested light
  or dark colour themes, a preference given through an operating system setting or a user agent setting.
  https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-color-scheme
- [WB5] MDN, `color-scheme`: the colour schemes an element can be rendered in, after which the user agent changes the
  canvas surface's colour and the default colours of scrollbars, form controls and other browser-provided interface;
  `:root { color-scheme: light dark; }` opts the whole page into the user's preference.
  https://developer.mozilla.org/en-US/docs/Web/CSS/color-scheme
- [WB6] W3C, Web Content Accessibility Guidelines (WCAG) 2.2, Recommendation, 12 December 2024: Section 6, the glossary's
  "contrast ratio" and "relative luminance" (with the threshold 0.04045 and its Note 2), Success Criterion 1.4.3
  Contrast (Minimum) and Success Criterion 1.4.11 Non-text Contrast. https://www.w3.org/TR/WCAG22/
"""

SECTION = r"""
## 165. A dark theme for the pages: WinUI's dark values for the same variables, the accent's light shades, and a way to choose

The user asked what a dark theme of the pages would take. The answer is less than the number of pages suggests. The
pages take nearly every colour from CSS variables whose values come from WinUI's light theme and from the user's
Windows accent (interface note, Section 9), the plots read those variables when they draw, and the plots already
redraw when the system's light or dark setting changes. A dark theme is therefore mainly a second set of values for
the same variables, from WinUI's own dark theme, together with eight lines of the stylesheets and one of a script that
write a colour as a value,
the accent's light shades, which the gateway does not read yet, and a decision on how the theme is chosen. No plot's
drawing code changes. This section sets out what the pages have (Section 165.1), the dark values (Section 165.2), how
legible they are (Section 165.3), the changes piece by piece (Section 165.4), three ways to choose the theme (Section
165.5) and the decisions left to the user (Section 165.6). The numbers come from
`scripts_archive/dark_theme/dark_theme_numbers.py` and the figures from `scripts_archive/fig_dark_theme.py`. Nothing is
built.

### 165.1 The pages already take their colours from variables, and the plots redraw when the system's setting changes

Four things are in place:

- **The palette is a set of variables.** `frontend/web/style.css` defines the page, panel, plot, grid, frame, text,
  status, trace and marker colours in its `:root` block (lines 4 to 25), each with its WinUI source, and the rest of the
  stylesheets use them through `var()`: 71 uses in `style.css` alone. Only 16 lines of the eight stylesheets write a
  colour as a value outside a variable's definition, and eight of those are fallbacks after an accent variable,
  `var(--accent-dark1, #385C9E)`.
- **The accent comes from the gateway.** Every page loads `/theme.css` in its head (line 7 of each of the fourteen
  pages), which the gateway writes from the user's Windows accent, read once with `UISettings.GetColorValue`
  (`gateway/src/gw_core.cpp`, `r_theme`): the accent and its dark shades 1 and 2, which WinUI's light theme uses for
  the accent fill and the accent text [W31].
- **The plots read the variables when they draw, and redraw on a change.** `cssVar` (`frontend/web/plot.js`, lines 5
  to 24) keeps each colour once read, and empties that cache and redraws every plot when the media query
  `prefers-color-scheme: dark` changes, which the browser reports from the system's setting or its own [WB4]. The
  WebGL waterfall and spectrogram take their background, grid and frame from the same variables at each draw
  (`look()`, `frontend/web/waterfall.js`, line 211), and no page exports a plot as an image.
- **Dialogs and tips use the browser's own colours.** The floating dialogs and the information tips set no
  background of their own and take the browser's canvas colour, which the property `color-scheme` switches together
  with the scrollbars and the form controls [WB5].

What is missing is small and countable: the dark values themselves; the other eight lines of the stylesheets, which
write a colour as a value (Section 165.4, item 2); one colour in a script, the midline of the Generator page's table preview,
`"#cccccc"` (`frontend/web/generator.js`, line 1264), with a fallback after it; the accent's light shades; and the
declaration `color-scheme: light dark`, without which the browser keeps light form controls on a dark page.

### 165.2 The dark values come from the same WinUI file, and the accent takes its light shades

WinUI's theme file holds the dark theme beside the light one, in its dictionary "Default" [W31], so every role of the
palette has a dark value from the same source, listed in Table 388. Three things differ from a mere swap of values.
First, the accent: WinUI's dark theme fills with the accent's light shade 2 and writes accent text in its light shade
3, where the light theme uses the dark shades 1 and 2, and it writes text on the accent fill in black instead of white
[W31]; the gateway reads the light shades as it reads the dark ones [W32]. Where Windows gives no accent (on Linux, or
when the call fails), the light theme falls back to Fluent's `brandWeb` step 80, `#0F6CBD` (interface note, Section
9); the dark theme would fall back to step 100, `#479EF5`, which Fluent's own dark theme takes for its brand text
[W34], [W35]. Second, the trace colours stay as they are: Fluent's charting palette gives its qualitative entries 1 to
7 one colour for both themes [W33], and Section 165.3 shows that they stay legible on the dark plot. The spectrogram's
colour maps stay as well: viridis and the others are perceptual maps that do not depend on the background. Third, a
few colours are the program's own rather than WinUI's: the scope's lines at zero, `--zero` `#00000024`, a grey a
little darker than the grid; the boxed axes' ticks, `--axis-stroke` `#222`; and the buttons' fill and outline,
`#FFFFFF` and `#767676`, with the disabled `#F0F0F0` and `#C4C4C4`. For these Table 388 proposes WinUI's nearest role,
or, for `--zero`, white at the same opacity as the light theme's black, which keeps its relation to the grid.

*Table 388. The colour roles of the pages in the light theme they use now and in WinUI's dark theme, with the source
of each dark value; WinUI writes a colour with transparency as `#AARRGGBB` [W31]. The last rows are the program's own
colours, with the dark value proposed for each.*

| Role | Light (now) | Dark | Source of the dark value |
|---|---|---|---|
| Page background | `#F3F3F3` | `#202020` | `SolidBackgroundFillColorBase` [W31] |
| Panels | `#B3FFFFFF` | `#0DFFFFFF` | `CardBackgroundFillColorDefault` [W31] |
| Panel outline | `#0F000000` | `#19000000` | `CardStrokeColorDefault` [W31] |
| Plot background | `#FFFFFF` | `#2C2C2C` | `SolidBackgroundFillColorQuarternary` [W31] |
| Plot grid | `#0F000000` | `#15FFFFFF` | `DividerStrokeColorDefault` [W31] |
| Plot frame and ticks | `#29000000` | `#18FFFFFF` | `ControlStrokeColorSecondary` [W31] |
| Text | `#E4000000` | `#FFFFFF` | `TextFillColorPrimary` [W31] |
| Secondary text, axis labels | `#9E000000` | `#C5FFFFFF` | `TextFillColorSecondary` [W31] |
| Disabled text | `#5C000000` | `#5DFFFFFF` | `TextFillColorDisabled` [W31] |
| Input fields | `#FFFFFF` | `#B31E1E1E` | `ControlFillColorInputActive` [W31] |
| Strong control outline | `#72000000` | `#8BFFFFFF` | `ControlStrongStrokeColorDefault` [W31] |
| Focus outline | `#E4000000` | `#FFFFFF` | `FocusStrokeColorOuter` [W31] |
| Accent fill | accent, dark shade 1 | accent, light shade 2 | `AccentFillColorDefaultBrush` [W31]; `UISettings` [W32] |
| Accent text, links | accent, dark shade 2 | accent, light shade 3 | `AccentTextFillColorPrimaryBrush` [W31]; [W32] |
| Accent where Windows gives none | `#0F6CBD` | `#479EF5` | Fluent `brandWeb` step 100, brand text of Fluent's dark theme [W34], [W35] |
| Text on accent | `#FFFFFF` | `#000000` | `TextOnAccentFillColorPrimary` [W31] |
| Status: running | `#0F7B0F` | `#6CCB5F` | `SystemFillColorSuccess` [W31] |
| Status: warning | `#9D5D00` | `#FCE100` | `SystemFillColorCaution` [W31] |
| Status: error | `#C42B1C` | `#FF99A4` | `SystemFillColorCritical` [W31] |
| Traces 1 to 4, cross-spectrum, markers | `#637CEF`, `#E3008C`, `#2AA0A4`, `#9373C0`, `#13A10E`, `#CA5010` | the same | One colour for both themes [W33] |
| Buttons: fill, outline (the program's) | `#FFFFFF`, `#767676` | `#0FFFFFFF`, `#8BFFFFFF` | `ControlFillColorDefault`, `ControlStrongStrokeColorDefault` [W31] (proposed) |
| Disabled buttons: fill, outline (the program's) | `#F0F0F0`, `#C4C4C4` | `#0BFFFFFF`, `#12FFFFFF` | `ControlFillColorDisabled`, `ControlStrokeColorDefault` [W31] (proposed) |
| Dialog and tip outline (the program's) | `#707070` | `#66757575` | `SurfaceStrokeColorDefault`, the same in both themes [W31] (proposed) |
| Boxed axes' ticks (the program's) | `#222222` | `#8BFFFFFF` | `ControlStrongStrokeColorDefault` [W31] (proposed) |
| Lines at zero in the scope (the program's) | `#00000024` | `#24FFFFFF` | White at the light value's opacity (proposed) |

### 165.3 The dark values keep the text and every trace legible

Legibility is measured by WCAG's contrast ratio between a colour and the background it lies on [WB6],

$$
C = \frac{L_1 + 0.05}{L_2 + 0.05}, \tag{565}
$$

with $L_1$ the relative luminance of the lighter colour and $L_2$ that of the darker, and

$$
L = 0.2126\,R + 0.7152\,G + 0.0722\,B, \qquad
R = \begin{cases} R_s/12.92, & R_s \le 0.04045, \\ \left((R_s + 0.055)/1.055\right)^{2.4}, & R_s > 0.04045, \end{cases} \tag{566}
$$

with $R_s$ the red channel's 8-bit value over 255, and $G$ and $B$ alike [WB6]. A colour with transparency is first laid
over its background, $c = a\,f + (1 - a)\,b$ for each channel, with $f$ the colour, $b$ the background and $a$ the
opacity, as the browser composites it. WCAG asks for 4.5:1 for text, 3:1 for large text, and 3:1 for the parts of
graphics needed to understand them [WB6], which here are the traces and markers. For trace 2, `#E3008C`, on the dark
plot, `#2C2C2C`, Eq. (566) gives the linear channels $0.7682$, $0$ and $0.2623$, so
$L_1 = 0.2126 \times 0.7682 + 0.0722 \times 0.2623 = 0.1822$, and the plot's channels $0.02519$ each, so
$L_2 = 0.02519$; Eq. (565) gives $C = (0.1822 + 0.05)/(0.02519 + 0.05) = 3.09$. Table 389 lists every role and
Figure 487 draws them.

*Table 389. The contrast ratio of each colour role against the background it lies on, Eq. (565), in the light theme
the pages use now and in WinUI's dark theme (Table 388), with the threshold that applies; the grid and the frame are
dividers, and disabled text is exempt [WB6].*

| Role | On | Light | Dark | Needed |
|---|---|---|---|---|
| Text | page | 15.73 | 16.29 | 4.5 |
| Secondary text, axis labels | plot | 6.19 | 8.96 | 4.5 |
| Disabled text | page | 2.49 | 3.35 | none |
| Plot grid | plot | 1.14 | 1.29 | none |
| Plot frame | plot | 1.45 | 1.34 | none |
| Strong control outline | page | 3.27 | 5.76 | 3 |
| Trace 1 | plot | 3.71 | 3.76 | 3 |
| Trace 2 | plot | 4.52 | 3.09 | 3 |
| Trace 3 | plot | 3.15 | 4.43 | 3 |
| Trace 4 | plot | 3.85 | 3.63 | 3 |
| Cross-spectrum | plot | 3.42 | 4.08 | 3 |
| Markers | plot | 4.50 | 3.10 | 3 |
| Status: running | page | 4.90 | 8.03 | 4.5 |
| Status: warning | page | 4.73 | 12.34 | 4.5 |
| Status: error | page | 5.10 | 8.03 | 4.5 |
| Accent text (where Windows gives none) | page | 4.85 | 5.80 | 4.5 |

![Figure 487](figures/framework_dark_contrast.png)

*Figure 487. The contrast ratio of each colour role against its background, Eq. (565), in the light theme the pages
use now and in WinUI's dark theme, with WCAG's thresholds of 3:1 for graphical objects and large text and 4.5:1 for
text (Table 389). Drawing: `scripts_archive/fig_dark_theme.py`.*

Every text and status colour stays above 4.5:1 in the dark theme, most of them well above, since WinUI's dark values
are light colours on a near-black ground: the warning colour rises from 4.73:1 to 12.34:1. Every trace and the markers
stay above 3:1: the lowest in the dark theme are trace 2 and the markers, 3.09:1 and 3.10:1, against trace 3's 3.15:1
in the light theme, so the dark plot is as legible as the light one. The grid and the frame stay faint by design in
both themes, as WinUI's dividers are. The accent text of a user's own accent depends on that accent; WinUI's light
shade 3 is meant for text on its dark background [W31].

### 165.4 What changes, piece by piece

1. **`style.css`: the dark values and `color-scheme`.** The declaration `:root { color-scheme: light dark; }` lets the
   browser switch its own canvas, scrollbars and form controls [WB5], and a block of about 25 variables, Table 388,
   sets the dark values, under the media query `prefers-color-scheme: dark` or under the choice of Section 165.5.
2. **Eight lines of the stylesheets stop writing a colour as a value.** The buttons' hover and press shades, mixed with black
   (`style.css`, lines 66 and 70), mix with a variable that is black in the light theme and white in the dark one, as
   WinUI's controls lighten in the dark; the disabled buttons' `#F0F0F0` and `#C4C4C4` (lines 79 and 80) and the
   dialogs' and tips' outline `#707070` (line 440) take the variables of Table 388; the close button's red under the
   pointer keeps the light theme's `#C42B1C` with white text in both themes (lines 783 and 784), since white text on the
   dark theme's error colour `#FF99A4` would have a contrast of 2.03:1 against 5.66:1 on `#C42B1C`; and the Generator
   page's playing block, mixed with white (`generator.css`, line 125), mixes with the plot's colour.
   The buttons' own variables (`--button-fill` and `--button-stroke`, `style.css`, lines 50, 51, 62 and 925) take dark
   values too.
3. **The accent's two names become roles.** The 19 uses of `--accent-dark1` in five files and the five of
   `--accent-dark2` in one mean "accent fill" and "accent text". Either the gateway's file redefines the same two names
   with the light shades in the dark theme, which leaves names that say the opposite of what they hold, or the pages
   use two role names, for instance `--accent-fill` and `--accent-text`, which `/theme.css` sets to the dark shades in
   the light theme and to the light shades in the dark one.
4. **The gateway reads the light shades.** The call that reads the accent and its dark shades reads `AccentLight2` and
   `AccentLight3` as well [W32], and `/theme.css` writes both sets, the dark theme's under the same condition as the
   dark values; where Windows gives no accent, the dark theme takes `#479EF5`.
5. **One colour in a script.** The table preview's midline, `"#cccccc"`, and the accent fallback after it
   (`frontend/web/generator.js`, lines 1264 and 1275) read the grid and accent variables.
6. **The canvases' backdrop.** `backdropOf` (`frontend/web/display.js`, line 90) blends the ancestors' backgrounds over
   white; the page's body is opaque, so the result is already right, but the starting colour would be the page's
   rather than white, so that a page without an opaque body cannot show a white backdrop in the dark theme.
7. **Checks.** The render checks open the pages in a headless Edge whose colour scheme is light by default; a render
   check that emulates `prefers-color-scheme: dark` would draw each of the fourteen pages in the dark theme for a look
   by eye. The page checks read no colour and stay as they are; the end-to-end check of `/theme.css` would look for the
   light shades too.
8. **Notes.** The interface note's Section 9 would gain the dark column of Table 388.

Nothing changes in the plots' drawing code, the WebGL views or the colour maps, since all of them read the variables.

### 165.5 Three ways to choose the theme

How the theme is chosen is the one real decision, and the three ways differ in who chooses and where the choice is
kept.

**A. Follow the system (Figure 488).** The dark values sit under the media query `prefers-color-scheme: dark`, so the
pages follow the light or dark setting the browser reports, the system's unless the browser's own setting overrides it
[WB4], and `/theme.css` gives both accent sets under the same query. Nothing new appears on the pages, no choice is
stored, the theme is right from the first paint, and a change of the system's setting redraws the open pages at once,
as `plot.js` already does. It is the smallest change and follows Windows as the pages already follow its accent. A user
who wants a dark program on a light desktop must set the browser's own appearance.

**B. A, and a choice kept by each browser (Figure 489).** The gear's display settings gain a choice of System, Light
or Dark, kept with the other display settings in the browser (`scm-display`, `frontend/web/display.js`, line 5). The
stylesheet keys the dark values on an attribute of the page's root that the choice sets, with System falling back to
the media query of design A. The choice must be applied before the page first paints, or a dark page flashes white
while it loads; `display.js` loads at the end of each page, so each of the fourteen pages would gain a short script in
its head that reads the choice and sets the attribute. Each browser keeps its own choice, so a phone viewing the pages
through the web server of Section 79 keeps its own.

**C. A, and one choice kept by the gateway (Figure 490).** The choice is a gateway setting, kept with the presets,
which `/theme.css` carries to every page, so no head script is needed and the theme is right from the first paint; a
change must make the open pages load the stylesheet again. It imposes one theme on every browser, the remote ones
included, and adds a setting, a message and a preset field to the gateway for what is a matter of each screen.

![Figure 488](figures/framework_dark_system.png)

*Figure 488. Design A: the pages follow the system's light or dark setting as the browser reports it; the dark values
sit under a media query in `style.css`, and `/theme.css` gives the accent's dark and light shades. Drawing:
`scripts_archive/fig_dark_theme.py`.*

![Figure 489](figures/framework_dark_browser.png)

*Figure 489. Design B: design A, and a choice of System, Light or Dark in the gear, kept by each browser and applied by
a short script in each page's head before the first paint. Drawing: `scripts_archive/fig_dark_theme.py`.*

![Figure 490](figures/framework_dark_gateway.png)

*Figure 490. Design C: design A, and one choice kept by the gateway with the presets and carried to every page by
`/theme.css`. Drawing: `scripts_archive/fig_dark_theme.py`.*

The suggestion is A first, since it needs no new control and makes the pages follow Windows as they already follow its
accent, with B added if a theme of the program's own, apart from the system's, is wanted.

### 165.6 The decisions this leaves to the user

- **How the theme is chosen**: design A, B or C of Section 165.5.
- **The program's own colours**: the dark values that Table 388 proposes for the buttons, the disabled buttons, the
  dialogs' outline, the boxed axes' ticks and the lines at zero, or others.
- **The accent's names**: the same two names redefined in the dark theme, or two role names (Section 165.4, item 3).
"""


def edit(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit(f"{text.count(old)} matches for the {label} anchor")
    return text.replace(old, new)


def main():
    raw = PLAN.read_bytes()
    crlf = b"\r\n" in raw
    t = raw.decode("utf-8").replace("\r\n", "\n")
    heads = re.findall(r"^## (\d+)\. ", t, flags=re.M)
    if heads[-1] != "164":
        raise SystemExit(f"the plan's last section is {heads[-1]}, not 164: place Section 165 by hand")
    if "\n- [W31] " in t or "\n- [WB4] " in t:
        raise SystemExit("[W31] or [WB4] exists already: the references' numbers moved")
    t = edit(t, W_ANCHOR, W_NEW, "[W30]")
    t = edit(t, WB_ANCHOR, WB_NEW, "[WB3]")
    t = t.rstrip("\n") + "\n" + SECTION
    PLAN.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("edited", PLAN.name)


if __name__ == "__main__":
    main()
