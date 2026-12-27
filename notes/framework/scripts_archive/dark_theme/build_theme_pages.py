"""Design B of framework_plan.md, Section 165.5, the mechanical part of the build (Section 165.7): run once on a checkout
of the frontend. It
  - replaces the accent's shade names by role names in the stylesheets and scripts: var(--accent-dark1[, fallback])
    becomes var(--accent-fill) and var(--accent-dark2[, fallback]) var(--accent-text) (19 and 5 uses), and the two
    scripts that read --accent-dark1 read --accent-fill;
  - gives style.css the role variables and the program's own colours as variables in :root, color-scheme, and the dark
    block :root[data-theme="dark"] with WinUI's dark values (Table 388), and makes the eight lines that wrote a colour
    as a value use the variables (Section 165.4, item 2);
  - makes generator.css mix the playing block with the plot's colour instead of white;
  - makes the Generator page's table preview draw its midline in the frame colour (generator.js);
  - points the theme listeners of plot.js and lockin.js at the event "scm-theme" of theme_boot.js;
  - loads /static/theme_boot.js in the head of each of the fourteen pages, after their stylesheets.
Each old text must occur exactly once (or the stated number of times); the files' line endings are kept.

Run:  python build_theme_pages.py <frontend/web folder>
"""
import re
import sys
from pathlib import Path

WEB = Path(sys.argv[1])


def load(name):
    raw = (WEB / name).read_bytes()
    return raw.decode("utf-8").replace("\r\n", "\n"), b"\r\n" in raw


def save(name, text, crlf):
    (WEB / name).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def edit(text, old, new, label, count=1):
    n = text.count(old)
    if n != count:
        raise SystemExit(f"{label}: {n} matches, expected {count}, for {old[:60]!r}")
    return text.replace(old, new)


ROOT_ADD = """    --marker: #CA5010;          /* qualitative 7 [U4] */
    /* The accent's roles, which /theme.css feeds with the user's accent (framework_plan.md, Section 165): the fill and
       the text take the dark shades 1 and 2 in the light theme and the light shades 2 and 3 in the dark one [U1]. */
    --accent-fill: var(--accent-dark1, #0F6CBD);   /* AccentFillColorDefault [U1] */
    --accent-text: var(--accent-dark2, #0F6CBD);   /* AccentTextFillColorPrimary [U1] */
    /* The program's own colours (framework_plan.md, Table 388): the buttons, the disabled buttons, the outline of the
       floating dialogs and the tips, what hover and press mix in, and the close button under the pointer. */
    --button-fill-rest: #FFFFFF;
    --button-stroke-rest: #767676;
    --button-fill-disabled: #F0F0F0;
    --button-stroke-disabled: #C4C4C4;
    --surface-stroke: #707070;
    --shade: black;                 /* darker under the pointer in the light theme */
    --close-hover: #C42B1C;         /* SystemFillColorCritical of the light theme, with white text in both themes */
    color-scheme: light;            /* the browser's own canvas, scrollbars and form controls (framework_plan.md, [WB5]) */
}

/* The dark theme (framework_plan.md, Sections 165.2 and 165.7): WinUI's dark values, the theme dictionary "Default"
   of the same file [U1], set when theme_boot.js marks the page dark. The trace colours and the marker stay: the
   Fluent charting palette gives them one colour for both themes [U4]. The last values are the program's own,
   proposed in the plan's Table 388. */
:root[data-theme="dark"] {
    color-scheme: dark;
    --page: #202020;            /* SolidBackgroundFillColorBase [U1] */
    --panel: #FFFFFF0D;         /* CardBackgroundFillColorDefault #0DFFFFFF [U1] */
    --panel-stroke: #00000019;  /* CardStrokeColorDefault #19000000 [U1] */
    --plot: #2C2C2C;            /* SolidBackgroundFillColorQuarternary [U1] */
    --grid: #FFFFFF15;          /* DividerStrokeColorDefault #15FFFFFF [U1] */
    --zero: #FFFFFF24;          /* white at the light value's opacity (the program's own) */
    --frame: #FFFFFF18;         /* ControlStrokeColorSecondary #18FFFFFF [U1] */
    --axis-stroke: #FFFFFF8B;   /* ControlStrongStrokeColorDefault #8BFFFFFF [U1] (the program's own choice) */
    --text: #FFFFFF;            /* TextFillColorPrimary [U1] */
    --text2: #FFFFFFC5;         /* TextFillColorSecondary #C5FFFFFF [U1] */
    --text-disabled: #FFFFFF5D; /* TextFillColorDisabled #5DFFFFFF [U1] */
    --ok: #6CCB5F;              /* SystemFillColorSuccess [U1] */
    --warning: #FCE100;         /* SystemFillColorCaution [U1] */
    --error: #FF99A4;           /* SystemFillColorCritical [U1] */
    --accent-fill: var(--accent-light2, #479EF5);  /* SystemAccentColorLight2; Fluent brandWeb 100 without one */
    --accent-text: var(--accent-light3, #479EF5);  /* SystemAccentColorLight3 */
    --button-fill-rest: #FFFFFF0F;      /* ControlFillColorDefault #0FFFFFFF [U1] */
    --button-stroke-rest: #FFFFFF8B;    /* ControlStrongStrokeColorDefault #8BFFFFFF [U1] */
    --button-fill-disabled: #FFFFFF0B;  /* ControlFillColorDisabled #0BFFFFFF [U1] */
    --button-stroke-disabled: #FFFFFF12;/* ControlStrokeColorDefault #12FFFFFF [U1] */
    --surface-stroke: #75757566;        /* SurfaceStrokeColorDefault #66757575, the same in both themes [U1] */
    --shade: white;                     /* lighter under the pointer, as WinUI's dark controls are */
}"""


def main():
    css_files = sorted(p.name for p in WEB.glob("*.css"))
    total = {"fill": 0, "text": 0}
    for name in css_files + ["fra.js", "generator.js"]:
        t, crlf = load(name)
        n1 = len(re.findall(r"var\(--accent-dark1(?:, #[0-9A-Fa-f]{6})?\)", t))
        n2 = len(re.findall(r"var\(--accent-dark2(?:, #[0-9A-Fa-f]{6})?\)", t))
        t = re.sub(r"var\(--accent-dark1(?:, #[0-9A-Fa-f]{6})?\)", "var(--accent-fill)", t)
        t = re.sub(r"var\(--accent-dark2(?:, #[0-9A-Fa-f]{6})?\)", "var(--accent-text)", t)
        if name == "fra.js":
            n1 += t.count('cssVar("--accent-dark1")')
            t = t.replace('cssVar("--accent-dark1")', 'cssVar("--accent-fill")')
        if name == "generator.js":
            t = edit(t, 'getPropertyValue("--accent-dark1")', 'getPropertyValue("--accent-fill")', name)
            n1 += 1
            t = edit(t, '    ctx.strokeStyle = "#cccccc";\n',
                     '    // the midline in the plots\' frame colour, which follows the theme (framework_plan.md, Section 165.4)\n'
                     '    ctx.strokeStyle = (typeof getComputedStyle === "function" &&\n'
                     '        getComputedStyle(document.documentElement).getPropertyValue("--frame").trim()) || "#cccccc";\n',
                     name)
        total["fill"] += n1
        total["text"] += n2
        save(name, t, crlf)
    print("accent uses renamed:", total)

    t, crlf = load("style.css")
    t = edit(t, """    --marker: #CA5010;          /* qualitative 7 [U4] */
}""", ROOT_ADD, "style.css root")
    t = edit(t, """    --button-fill: #fff;
    --button-stroke: #767676;""", """    --button-fill: var(--button-fill-rest);
    --button-stroke: var(--button-stroke-rest);""", "style.css button")
    t = edit(t, "--button-fill: color-mix(in srgb, var(--button-stroke) 20%, white);",
             "--button-fill: color-mix(in srgb, var(--button-stroke) 20%, var(--plot));", "style.css primary", count=2)
    t = edit(t, "background: color-mix(in srgb, var(--button-fill), black 5%);",
             "background: color-mix(in srgb, var(--button-fill), var(--shade) 5%);", "style.css hover")
    t = edit(t, "background: color-mix(in srgb, var(--button-fill), black 12%);",
             "background: color-mix(in srgb, var(--button-fill), var(--shade) 12%);", "style.css active")
    t = edit(t, """    background: #F0F0F0;
    border-color: #C4C4C4;""", """    background: var(--button-fill-disabled);
    border-color: var(--button-stroke-disabled);""", "style.css disabled")
    t = edit(t, "dialog.floating, .info-pop { border: 1px solid #707070; }",
             "dialog.floating, .info-pop { border: 1px solid var(--surface-stroke); }", "style.css border")
    t = edit(t, "button.dlg-close:enabled:hover { background: var(--error); color: #fff; }",
             "button.dlg-close:enabled:hover { background: var(--close-hover); color: #fff; }", "style.css close")
    t = edit(t, "button.dlg-close:enabled:active { background: color-mix(in srgb, var(--error), black 10%); color: #fff; }",
             "button.dlg-close:enabled:active { background: color-mix(in srgb, var(--close-hover), black 10%); color: #fff; }",
             "style.css close active")
    save("style.css", t, crlf)

    t, crlf = load("generator.css")
    t = edit(t, "background: color-mix(in srgb, var(--accent-fill) 9%, white);",
             "background: color-mix(in srgb, var(--accent-fill) 9%, var(--plot));", "generator.css")
    save("generator.css", t, crlf)

    old_listener = """if (typeof matchMedia === "function")
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
        cssCache.clear();
        for (const P of allPlots) P.backdrop = ScmDisplay.backdropOf(P.canvas);
        if (typeof requestDraw === "function") requestDraw();
    });"""
    new_listener = """// theme_boot.js raises "scm-theme" whenever the page's theme changes, by the user's choice or by the system's setting
// (framework_plan.md, Section 165.7): the colours are read again and the plots drawn again
if (typeof document !== "undefined" && typeof document.addEventListener === "function")
    document.addEventListener("scm-theme", () => {
        cssCache.clear();
        for (const P of allPlots) P.backdrop = ScmDisplay.backdropOf(P.canvas);
        if (typeof requestDraw === "function") requestDraw();
    });"""
    for name in ("plot.js", "lockin.js"):
        t, crlf = load(name)
        t = edit(t, old_listener, new_listener, name)
        save(name, t, crlf)

    pages = sorted(p.name for p in WEB.glob("*.html"))
    for name in pages:
        t, crlf = load(name)
        if "theme_boot.js" in t:
            raise SystemExit(f"{name} loads theme_boot.js already")
        t = edit(t, "</head>", '<script src="/static/theme_boot.js"></script>\n</head>', name)
        save(name, t, crlf)
    print("pages:", len(pages))


if __name__ == "__main__":
    main()
