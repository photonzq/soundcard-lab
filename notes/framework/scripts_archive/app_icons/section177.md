## 177. The programs' icons: the Android drawing on the Windows programs, a letter for each helper, a Linux menu entry

The Android app has had a launcher icon since the port (a light grid and a blue scope trace with its trigger dot), and
the pages' favicon was drawn from it. The Windows programs had no icon, so Explorer showed the generic one for all of
them, and the Linux package had no way into a desktop's menu. The user asked for the same drawing on the Windows
programs and for Linux where a standard exists, with the engine, the gateway and the recorder told apart by a small E,
G or R at the bottom left. The user's choices: the launcher gets the drawing alone and the three helpers the badged
one; the small tools (`fft_wisdom`, which the launcher runs, `asio_probe` and the diagnostics) get no icon; a Python
script draws the icons, and its output (the `.ico` files and the SVG) is committed, so that a build needs no drawing
tool; the badge's letter is Consolas, its outlines extracted once into the repository; the letter sits at the badge's
geometric centre. The user also asked for the Windows programs' version details. Section 38.12 (case B3) gives them
by a version resource in the same four programs; this section adds no second one, and its icon resource sits beside
that one in a resource file of its own.

### 177.1 One drawing, drawn by one script

`packaging/make_icons.py` reads the Android launcher's two vector drawables, `android/res/drawable/ic_scope_grid.xml`
and `ic_scope_trace.xml`, and writes every icon from them, so that the drawing has one source:

- `packaging/icons/soundcardlab.ico`, the launcher's icon, the drawing alone;
- `packaging/icons/engine.ico`, `gateway.ico` and `recorder.ico`, the drawing with a badge E, G or R;
- `packaging/icons/soundcardlab.svg`, the drawing for a Linux menu entry (177.4);
- `frontend/web/favicon.ico`, the pages' icon, which the script now redraws as well, so that the browser page that drew
  it before (`scripts_archive/android_port/make_favicon.html`) is no longer needed.

Each icon shows the central 72 dp of the 108 dp canvas under a rounded square with a 12 dp corner radius, the part an
Android launcher shows and the crop the favicon had. The script reads the drawables' path data itself (the commands
M, L, H, V, C, Q, A and Z, absolute and relative), cuts the curves into short straight pieces, draws each size at 16
times its size and averages it down, so that every edge is antialiased by area. A Windows icon holds 16, 20, 24, 32,
40, 48 and 64 px as 32-bit bitmaps and 256 px as PNG, the usual layout for a program's icon, which Explorer picks from
for each view; the favicon keeps its six PNG images of 16 to 128 px. The script needs Pillow only and is run by hand
after a change of the drawables or of the letters, `python packaging/make_icons.py [--preview sheet.png]`; `--preview`
writes every size of every icon, enlarged, on a light and a dark ground for a look by eye.

### 177.2 The badge and its letter at the badge's centre

The badge is a rounded square in the trace's own blue (`#0F6CBD`) at the bottom left, about 0.40 of the icon's side,
its corner radius the icon's. From 32 px a white rim along its top and right edge sets it apart from the grid and the
trace; at 16 to 24 px it covers the trace's left end, which at those sizes is only a few pixels long, and from 32 px it
stays below that end, which lies at half the height. The letter is white Consolas Bold. Its outlines are kept as plain
path data in `packaging/icons/badge_letters.svg`, which `scripts_archive/app_icons/extract_badge_glyphs.py` wrote once
from the font file of the computer it ran on (fontTools: the three glyphs' outlines, in font units, y down from the cap
height of 1307 units). The font file itself is copied nowhere, and the user judged that the three outlines, kept so,
raise no copyright concern. `make_icons.py` needs no font and fills the outlines by the even-odd rule, so that the
counters of G and R stay open.

The letter's ink box is centred on the badge exactly, horizontally and vertically, at every size. Centring alone would
leave the small sizes blurred, since a centre that falls between pixels puts the letter's straight strokes across two
pixel rows or columns. So the script searches, for each size, the badge's side within a pixel of the planned 0.40 and
the letter's cap height within 0.08 of 0.62 of the side, under three rules. The side and the cap height have the same
parity, so that the centred letter's baseline lies on a pixel edge. Up to 64 px the cap height is odd, so that the E's
three bars each fall on one pixel row; with an even one the middle bar straddles two rows and smears, as it did at 20
and 24 px in a first drawing. Of the combinations left, the one whose E, G and R left edges lie nearest to pixel edges
in sum is taken, so that the vertical strokes are as sharp as the centre allows. The result, in pixels, is a side of 9
and a cap height of 5 at 16 and 20 px, 11 and 7 at 24 px, 13 and 9 at 32 px, 15 and 9 at 40 px, 19 and 11 at 48 px,
25 and 15 at 64 px and 103 and 65 at 256 px; the E's left edge falls within 0.01 px of a pixel edge at 16 and 20 px.
Figure 518 shows the four icons at five of their sizes, pixel for pixel.

![Figure 518](figures/framework_app_icons.png)

*Figure 518. The programs' icons as `packaging/make_icons.py` draws them: the launcher's (the drawing alone) and the
engine's, the gateway's and the recorder's (the drawing with a badge E, G or R), each size shown pixel for pixel at one
display size (`scripts_archive/fig_app_icons.py`).*

### 177.3 Windows: the icon inside each program

`packaging/app_icon.cmake` gives `scm_icon_resource(<target> <icon>)`. On Windows it writes a resource file of one line,
`1 ICON "<the icon file>"`, into the build folder and adds it to the program, so that the icon file is compiled into
the program as icon group 1, the lowest ordinal, which Explorer shows for the file; the icon file is a dependency of
that resource, so that a new drawing recompiles it. On other systems it does nothing. It is called beside the version
resource of Section 38.12 for the launcher (`soundcardlab.ico`), the engine (`engine.ico`), the gateway (`gateway.ico`)
and the recorder (`recorder.ico`), in `launcher/CMakeLists.txt`, `engine/CMakeLists.txt` and `gateway/CMakeLists.txt`,
and so also in the engine's and the gateway's builds of their own (`build.ps1`). The two resources stay in separate
files, so that neither feature's file holds the other's lines.

The icon then shows in Explorer, in shortcuts and the Start menu, in Task Manager, and in the title bar and taskbar
button of a console window run by the classic console host. Windows 11 runs console programs in Windows Terminal by
default, whose taskbar button shows the Terminal's icon, not the program's; the pages, which open in the browser,
carry the favicon.

### 177.4 Linux: a menu entry the user adds

A Linux program file has no place for an icon. The desktops (GNOME, KDE and the others) follow freedesktop.org's
Desktop Entry and Icon Theme specifications instead: a `.desktop` file in `~/.local/share/applications` names the
program to start and an icon by name, which they look up in `~/.local/share/icons/hicolor/scalable/apps`. A package
that unpacks anywhere cannot register itself, so the Linux package carries the icon as `share/soundcardlab.svg` and the
script `install-desktop-entry.sh` beside the launcher. Run once, it copies the icon there and writes
`soundcardlab.desktop`, whose `Exec` names this folder's `./soundcardlab` in double quotes (the path's `\`, `"`, `` ` ``
and `$` escaped as the specification asks, then its backslashes doubled, `%` written as `%%`), with `Terminal=true`:
the launcher's messages show in that terminal and Ctrl+C there stops the programs. It writes only into the home folder
(`$XDG_DATA_HOME` where it is set) and needs no administrator; run again, it updates the entry, so that it follows the
folder after a move, and `--remove` takes the entry and the icon out. It refreshes the menu's cache with
`update-desktop-database` where a desktop keeps one. The Linux README's new paragraph "The application menu" says so.
The engine, the gateway and the recorder get no entry and no icon on Linux, since no desktop shows one for them.

### 177.5 The checks

`packaging/package_check_windows.py` (1a) opens each program as a data file, so that nothing of it runs, and checks
that its icon group 1 lists the sizes of its icon file in `packaging/icons` and that each of its images equals that
file's, and that `fft_wisdom.exe` has no icon. `packaging/package_check_linux.py` (1a) runs `install-desktop-entry.sh`
with `XDG_DATA_HOME` set to a folder of its own, in the check's folder whose path holds a space and a letter beyond
ASCII, and checks the entry's `Exec`, `Icon`, `Terminal` and `Type` lines, that the icon equals the package's, that
`desktop-file-validate` finds nothing wrong where it is installed, and that `--remove` takes both out. Every image of
every icon file, decoded again by Pillow, equals the image the script drew, and the SVG drawn by Edge shows the same
drawing as the 256 px icon.

Both packages were built from an export of main at `d72b1e60` with this section's files and Section 38.12's edits, not
yet committed then, applied on top (the build number given as 1): on Windows by `build_package_windows.cmd`, on the
Linux test computer by the preset `package-linux`, each with no compiler warning, each program's icon and version
resources compiled side by side. Of the two package checks only the new cases ran, on the unpacked packages. On
Windows (1a) all five checks passed, Windows' own icon of each file (`ExtractAssociatedIcon`) is the drawing with
its badge and `fft_wisdom.exe` keeps the generic one, and Explorer's version fields show Section 38.12's
descriptions and `1+00000000`. On Linux (1a) all eight checks passed, `desktop-file-validate` included. Run once
more in a folder whose name holds spaces, a dollar sign, double quotes, backticks and a percent sign, the script
wrote an entry that `desktop-file-validate` accepts and whose `Exec`, decoded by the specification's rules, gives
that folder's path back exactly. The other cases of the two package checks (the launcher's runs) were not run.
