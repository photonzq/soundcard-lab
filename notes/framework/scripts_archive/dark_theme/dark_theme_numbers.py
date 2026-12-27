"""The numbers of framework_plan.md, Section 165: the contrast of each colour role of the pages against the background
it is drawn on, in the light theme the pages use now and in WinUI's dark theme, by WCAG 2.2's definitions.

Contrast ratio (L1 + 0.05) / (L2 + 0.05), L1 the lighter colour's relative luminance, L2 the darker's (WCAG 2.2,
glossary "contrast ratio" [WB6]); relative luminance L = 0.2126 R + 0.7152 G + 0.0722 B with each channel c = C/255
linearised as c/12.92 if c <= 0.04045, else ((c + 0.055)/1.055)^2.4 (glossary "relative luminance" [WB6]). A colour
with transparency is first laid over its background, c = a f + (1 - a) b per sRGB channel, as the browser composites
it. The thresholds: 4.5:1 for text, 3:1 for large text and for graphical objects (SC 1.4.3 and 1.4.11 [WB6]).

Sources of the colours (the dark values as Common_themeresources_any.xaml gives them in its "Default" dictionary at the
commit of interfaces.md's [U1], the light ones in its "Light" dictionary; framework_plan.md [W31]):
  backgrounds  page SolidBackgroundFillColorBase #F3F3F3 / #202020; plot SolidBackgroundFillColorQuarternary
               #FFFFFF / #2C2C2C
  text         TextFillColorPrimary #E4000000 / #FFFFFF; TextFillColorSecondary #9E000000 / #C5FFFFFF;
               TextFillColorDisabled #5C000000 / #5DFFFFFF
  strokes      DividerStrokeColorDefault (the grid) #0F000000 / #15FFFFFF; ControlStrokeColorSecondary (the frame)
               #29000000 / #18FFFFFF; ControlStrongStrokeColorDefault #72000000 / #8BFFFFFF
  status       SystemFillColorSuccess #0F7B0F / #6CCB5F; SystemFillColorCaution #9D5D00 / #FCE100;
               SystemFillColorCritical #C42B1C / #FF99A4
  traces       the Fluent charting palette's qualitative 1 to 5 and 7, one value for both themes (colors.ts,
               [W33]): #637CEF, #E3008C, #2AA0A4, #9373C0, #13A10E, #CA5010
  accent text  the fallback where Windows gives no accent: Fluent brandWeb 80 #0F6CBD in the light theme (today's
               fallback, interfaces.md [U3]); in the dark theme brandWeb 100 #479EF5, the step Fluent's dark theme
               takes for colorBrandForeground1 (darkColor.ts and brandColors.ts, [W34], [W35])
Prints the table of Section 165 (Table 389) and checks the values the text quotes (value, reference, error,
tolerance); no asserts.

Run:  python dark_theme_numbers.py
"""


def rgba(h):
    h = h.lstrip("#")
    if len(h) == 8:  # #AARRGGBB, as WinUI writes it
        a, r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4, 6))
        return r, g, b, a / 255.0
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return r, g, b, 1.0


def over(fg, bg):
    """fg laid over the opaque bg, per sRGB channel, as 0-255 values."""
    r, g, b, a = rgba(fg)
    R, G, B, _ = rgba(bg)
    return tuple(a * f + (1 - a) * k for f, k in ((r, R), (g, G), (b, B)))


def luminance(rgb):
    def lin(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(fg, bg):
    l1, l2 = luminance(over(fg, bg)), luminance(over(bg, bg))
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


LIGHT = {"page": "#F3F3F3", "plot": "#FFFFFF"}
DARK = {"page": "#202020", "plot": "#2C2C2C"}
# role, the background it lies on, light value, dark value, the threshold that applies (None: decorative)
ROLES = [
    ("Text", "page", "#E4000000", "#FFFFFF", 4.5),
    ("Secondary text, axis labels", "plot", "#9E000000", "#C5FFFFFF", 4.5),
    ("Disabled text", "page", "#5C000000", "#5DFFFFFF", None),
    ("Plot grid", "plot", "#0F000000", "#15FFFFFF", None),
    ("Plot frame", "plot", "#29000000", "#18FFFFFF", None),
    ("Strong control outline", "page", "#72000000", "#8BFFFFFF", 3.0),
    ("Trace 1", "plot", "#637CEF", "#637CEF", 3.0),
    ("Trace 2", "plot", "#E3008C", "#E3008C", 3.0),
    ("Trace 3", "plot", "#2AA0A4", "#2AA0A4", 3.0),
    ("Trace 4", "plot", "#9373C0", "#9373C0", 3.0),
    ("Cross-spectrum", "plot", "#13A10E", "#13A10E", 3.0),
    ("Markers", "plot", "#CA5010", "#CA5010", 3.0),
    ("Status: running", "page", "#0F7B0F", "#6CCB5F", 4.5),
    ("Status: warning", "page", "#9D5D00", "#FCE100", 4.5),
    ("Status: error", "page", "#C42B1C", "#FF99A4", 4.5),
    ("Accent text (fallback)", "page", "#0F6CBD", "#479EF5", 4.5),
]


def row(name, value, reference, tolerance):
    err = value - reference
    print(f"{'ok  ' if abs(err) <= tolerance else 'FAIL'} {name}: value {value:.4g}, reference {reference:.4g}, "
          f"error {err:.3g}, tolerance {tolerance:g}")


def table():
    out = []
    for name, on, lv, dv, need in ROLES:
        out.append((name, on, lv, dv, contrast(lv, LIGHT[on]), contrast(dv, DARK[on]), need))
    return out


def main():
    print("role | on | light | dark | contrast light | contrast dark | needed")
    for name, on, lv, dv, cl, cd, need in table():
        print(f"{name} | {on} | {lv} | {dv} | {cl:.2f} | {cd:.2f} | {need if need else '-'}")
    t = {r[0]: r for r in table()}
    print()
    # the values Section 165 quotes
    row("text, light", t["Text"][4], 15.7, 0.05)
    row("text, dark", t["Text"][5], 16.3, 0.05)
    row("secondary text, light", t["Secondary text, axis labels"][4], 6.2, 0.05)
    row("secondary text, dark", t["Secondary text, axis labels"][5], 9.0, 0.05)
    row("trace 2 on the dark plot, the lowest trace there", t["Trace 2"][5], 3.1, 0.05)
    row("markers on the dark plot", t["Markers"][5], 3.1, 0.05)
    row("trace 3 on the light plot, the lowest trace there", t["Trace 3"][4], 3.2, 0.05)
    row("status warning, light", t["Status: warning"][4], 4.7, 0.05)
    row("status warning, dark", t["Status: warning"][5], 12.3, 0.05)
    row("accent text fallback, light", t["Accent text (fallback)"][4], 4.9, 0.05)
    row("accent text fallback, dark", t["Accent text (fallback)"][5], 5.8, 0.05)
    row("plot grid, dark", t["Plot grid"][5], 1.3, 0.05)
    row("white text on the dark error colour #FF99A4", contrast("#FFFFFF", "#FF99A4"), 2.03, 0.005)
    row("white text on the light error colour #C42B1C", contrast("#FFFFFF", "#C42B1C"), 5.66, 0.005)
    # the worked row of Section 165.3: trace 2 on the dark plot, channel by channel
    def lin(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    fg, bg = rgba("#E3008C")[:3], rgba("#2C2C2C")[:3]
    lf, lb = [lin(c) for c in fg], [lin(c) for c in bg]
    Lf, Lb = luminance(fg), luminance(bg)
    print("worked row: #E3008C linear R G B", ", ".join(f"{v:.4f}" for v in lf), f"L {Lf:.5f};",
          "#2C2C2C linear", f"{lb[0]:.5f}", f"L {Lb:.5f};", f"contrast {(Lf + 0.05) / (Lb + 0.05):.3f}")
    row("worked row: L of #E3008C", Lf, 0.1822, 0.0001)
    row("worked row: L of #2C2C2C", Lb, 0.02518, 0.00001)
    worst_dark = min((r[5], r[0]) for r in table() if r[6] == 3.0 and r[0].startswith(("Trace", "Cross", "Markers")))
    print(f"lowest trace contrast on the dark plot: {worst_dark[1]} {worst_dark[0]:.2f}")
    worst_light = min((r[4], r[0]) for r in table() if r[6] == 3.0 and r[0].startswith(("Trace", "Cross", "Markers")))
    print(f"lowest trace contrast on the light plot: {worst_light[1]} {worst_light[0]:.2f}")


if __name__ == "__main__":
    main()
