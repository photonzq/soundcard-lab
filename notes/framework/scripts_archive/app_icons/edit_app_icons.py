"""Plan Section 177, the programs' icons, in the shared files: each program's icon resource on Windows, the Linux
package's icon and menu-entry script, the Linux README, and both package checks.

    python edit_app_icons.py [ROOT]      (ROOT: the repository, or a folder holding copies of the files; default the
                                          repository this script lies in)

Each edit inserts after an anchor that must occur exactly once. The engine's, the gateway's, the recorder's and the
launcher's anchors are the lines that plan Section 38.12's edit (scripts_archive/build_number/edit_build_number.py)
also inserts after; where that edit's own line follows the anchor already, this one goes after it, so that the two
edits give the same file in either order.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[4]
INCLUDE = 'include("${CMAKE_CURRENT_SOURCE_DIR}/../packaging/app_icon.cmake")\n'


def insert_after(path, anchor, text, then=None):
    """text after anchor (and after `then`, when that follows the anchor). Refuses if text is in the file already."""
    p = ROOT / path
    s = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in s
    s = s.replace("\r\n", "\n")
    if s.count(anchor) != 1:
        sys.exit(f"{path}: the anchor is there {s.count(anchor)} times: {anchor[:70]!r}")
    if text in s:
        sys.exit(f"{path}: the text is there already: {text[:70]!r}")
    at = s.index(anchor) + len(anchor)
    if then and s.startswith(then, at):
        at += len(then)
    s = s[:at] + text + s[at:]
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


# ---- Windows: each program's icon resource (packaging/app_icon.cmake) --------------------------------------------------
insert_after("engine/CMakeLists.txt",
             "    add_executable(engine apps/engine_main.cpp)\n    target_link_libraries(engine PRIVATE engine_win)\n",
             "    # the program's icon, the drawing with an E (packaging/make_icons.py; framework_plan.md, Section 177)\n"
             "    " + INCLUDE +
             "    scm_icon_resource(engine engine.ico)\n",
             then='    scm_version_resource(engine "soundcardlab engine")\n')
insert_after("gateway/CMakeLists.txt",
             "add_executable(gateway src/main.cpp)\ntarget_link_libraries(gateway PRIVATE gateway_lib)\n",
             "# the programs' icons, the drawing with a G and an R on Windows (packaging/make_icons.py; framework_plan.md,\n"
             "# Section 177)\n" + INCLUDE +
             "scm_icon_resource(gateway gateway.ico)\n",
             then='scm_version_resource(gateway "soundcardlab gateway")\n')
insert_after("gateway/CMakeLists.txt",
             "add_executable(recorder recorder/recorder_main.cpp)\ntarget_link_libraries(recorder PRIVATE gateway_lib)\n",
             "scm_icon_resource(recorder recorder.ico)\n",
             then='scm_version_resource(recorder "soundcardlab recorder")\n')
insert_after("launcher/CMakeLists.txt",
             'target_compile_definitions(launcher PRIVATE SCM_VERSION="${SCM_VERSION}")\n',
             "# the program's icon on Windows, the drawing alone (packaging/make_icons.py; framework_plan.md, Section 177)\n"
             + INCLUDE +
             "scm_icon_resource(launcher soundcardlab.ico)\n",
             then='scm_version_resource(launcher "soundcardlab")  # the version shown in the file\'s Properties '
                  '(plan Section 38.12)\n')

# ---- Linux: the package's icon and the script that adds the menu entry ----------------------------------------------
insert_after("CMakeLists.txt",
             "#   README.txt, VERSION\n",
             "#   share/soundcardlab.svg, install-desktop-entry.sh   on Linux, the icon and the script that adds the program\n"
             "#                        to the desktop's application menu (framework_plan.md, Section 177)\n")
insert_after("CMakeLists.txt",
             "else()\n    install(FILES packaging/README-linux.txt DESTINATION . RENAME README.txt)\nendif()\n",
             "# A Linux package's menu entry (framework_plan.md, Section 177): the icon, which packaging/make_icons.py draws\n"
             "# from the Android launcher icon, and the script that adds the entry for the user's desktop with this folder's\n"
             "# path. A Windows package's programs carry their icons inside (packaging/app_icon.cmake).\n"
             "if(NOT WIN32)\n"
             "    install(FILES packaging/icons/soundcardlab.svg DESTINATION share)\n"
             "    install(PROGRAMS packaging/install-desktop-entry.sh DESTINATION .)\n"
             "endif()\n")
insert_after("packaging/README-linux.txt",
             "  ./soundcardlab --help                 all options\n\n",
             "The application menu (once per folder)\n"
             "  ./install-desktop-entry.sh adds soundcardlab to the desktop's application menu for this user, with its icon.\n"
             "  The entry starts ./soundcardlab of this folder in a terminal, where its messages show and Ctrl+C stops it. The\n"
             "  script writes only into the home folder (~/.local/share/applications and ~/.local/share/icons) and needs no\n"
             "  administrator. The entry names this folder: run the script again after moving the folder.\n"
             "  ./install-desktop-entry.sh --remove takes the entry and the icon out again.\n\n")

# ---- the Linux check: the files, and the script run into a folder of its own -----------------------------------------
insert_after("packaging/package_check_linux.py",
             '                "web/licenses/index.html", "web/licenses/README.txt", "web/licenses/CivetWeb-LICENSE.txt"',
             ',\n                # the menu entry\'s icon and script (framework_plan.md, Section 177)\n'
             '                "share/soundcardlab.svg", "install-desktop-entry.sh"')
insert_after("packaging/package_check_linux.py",
             '        check(f"{rel} is executable", os.access(root / rel, os.X_OK))\n',
             '    check("install-desktop-entry.sh is executable", os.access(root / "install-desktop-entry.sh", os.X_OK))\n')
insert_after("packaging/package_check_linux.py",
             '        check(f"{rel} needs no libstdc++, HDF5 or zlib library on the system", not bad, ", ".join(bad))\n',
             '''    menu_entry_case(root)
''')
# the case itself, before main()
p = ROOT / "packaging/package_check_linux.py"
s = p.read_bytes().decode("utf-8")
crlf = "\r\n" in s
s = s.replace("\r\n", "\n")
anchor = "\ndef main():\n"
if s.count(anchor) != 1 or "def menu_entry_case(" in s:
    sys.exit("packaging/package_check_linux.py: def main() not there once, or menu_entry_case there already")
CASE = r'''
def desktop_exec(path):
    """A path as the Exec key of a desktop entry writes it: \\ " ` $ escaped by a backslash (the specification's quoting
    of arguments), then every backslash doubled (its escaping of string values), % written as %%."""
    quoted = "".join("\\" + c if c in '\\"`$' else c for c in path)
    return quoted.replace("\\", "\\\\").replace("%", "%%")


def menu_entry_case(root):
    """The menu entry (framework_plan.md, Section 177): install-desktop-entry.sh run with XDG_DATA_HOME set to a folder
    of its own writes the entry, whose Exec names this folder's launcher in double quotes (the folder's path holds a
    space and a letter beyond ASCII), and the icon equal to the package's; desktop-file-validate, where it is
    installed, finds nothing wrong with the entry; --remove takes both out."""
    print("1a. The application menu (install-desktop-entry.sh)")
    data = Path(tempfile.mkdtemp(prefix="scm-menu-"))
    env = dict(os.environ, XDG_DATA_HOME=str(data))
    r = subprocess.run([str(root / "install-desktop-entry.sh")], capture_output=True, text=True, env=env)
    check("the script ends with exit code 0", r.returncode == 0, (r.stderr or r.stdout).strip()[-200:])
    entry = data / "applications" / "soundcardlab.desktop"
    icon = data / "icons" / "hicolor" / "scalable" / "apps" / "soundcardlab.svg"
    text = entry.read_text(encoding="utf-8") if entry.is_file() else ""
    exe = str((root / "soundcardlab").resolve())
    want = 'Exec="' + desktop_exec(exe) + '"'
    got = next((line for line in text.splitlines() if line.startswith("Exec=")), "no Exec line")
    check("the entry starts this folder's launcher", got == want, got)
    for line in ("Icon=soundcardlab", "Terminal=true", "Type=Application"):
        check(f"the entry says {line}", line in text.splitlines())
    check("the icon is the package's share/soundcardlab.svg",
          icon.is_file() and icon.read_bytes() == (root / "share" / "soundcardlab.svg").read_bytes())
    if shutil.which("desktop-file-validate"):
        v = subprocess.run(["desktop-file-validate", str(entry)], capture_output=True, text=True)
        check("desktop-file-validate finds nothing wrong with the entry", v.returncode == 0 and not v.stdout.strip(),
              (v.stdout + v.stderr).strip() or "nothing printed")
    else:
        print("  (desktop-file-validate is not installed here: the entry is not validated; package "
              "desktop-file-utils)")
    r = subprocess.run([str(root / "install-desktop-entry.sh"), "--remove"], capture_output=True, text=True, env=env)
    check("--remove ends with exit code 0 and takes the entry and the icon out",
          r.returncode == 0 and not entry.exists() and not icon.exists(), (r.stderr or r.stdout).strip()[-200:])
    shutil.rmtree(data, ignore_errors=True)

'''
s = s.replace(anchor, CASE + anchor[1:], 1)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))

# ---- the Windows check: each program carries its icon, the same images as packaging/icons; fft_wisdom none ----------
insert_after("packaging/package_check_windows.py",
             '    check("soundcardlab.exe --version names the package\'s version", '
             'v == (root / "VERSION").read_text().strip(), v)\n',
             "    icon_case(root)\n")
p = ROOT / "packaging/package_check_windows.py"
s = p.read_bytes().decode("utf-8")
crlf = "\r\n" in s
s = s.replace("\r\n", "\n")
anchor = "\ndef main():\n"
if s.count(anchor) != 1 or "def icon_case(" in s:
    sys.exit("packaging/package_check_windows.py: def main() not there once, or icon_case there already")
CASE = '''
def resource(module, name, kind):
    """A resource's bytes (FindResourceW, LoadResource, LockResource), or None when the module has none of that name."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.FindResourceW.restype = wintypes.HANDLE
    k32.FindResourceW.argtypes = (wintypes.HMODULE, wintypes.LPVOID, wintypes.LPVOID)
    k32.SizeofResource.restype = wintypes.DWORD
    k32.SizeofResource.argtypes = (wintypes.HMODULE, wintypes.HANDLE)
    k32.LoadResource.restype = wintypes.HANDLE
    k32.LoadResource.argtypes = (wintypes.HMODULE, wintypes.HANDLE)
    k32.LockResource.restype = ctypes.c_void_p
    k32.LockResource.argtypes = (wintypes.HANDLE,)
    found = k32.FindResourceW(module, ctypes.c_void_p(name), ctypes.c_void_p(kind))
    if not found:
        return None
    size = k32.SizeofResource(module, found)
    return ctypes.string_at(k32.LockResource(k32.LoadResource(module, found)), size)


def icon_case(root):
    """The programs' icons (framework_plan.md, Section 177): each program's icon group 1 (RT_GROUP_ICON) lists the
    sizes of its icon file in packaging/icons, and each of its images (RT_ICON) equals that file's; fft_wisdom, a tool
    the launcher runs, has none. The check reads the icon files of the repository it lies in."""
    import struct
    print("1a. The programs' icons")
    icons = Path(__file__).resolve().parent / "icons"
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.LoadLibraryExW.restype = wintypes.HMODULE
    k32.LoadLibraryExW.argtypes = (wintypes.LPCWSTR, wintypes.HANDLE, wintypes.DWORD)
    k32.FreeLibrary.argtypes = (wintypes.HMODULE,)
    datafile = 0x2 | 0x20   # LOAD_LIBRARY_AS_DATAFILE | LOAD_LIBRARY_AS_IMAGE_RESOURCE: nothing of it runs
    for exe, ico in (("soundcardlab.exe", "soundcardlab.ico"), ("bin/engine.exe", "engine.ico"),
                     ("bin/gateway.exe", "gateway.ico"), ("bin/recorder.exe", "recorder.ico"),
                     ("bin/fft_wisdom.exe", None)):
        module = k32.LoadLibraryExW(str(root / exe), None, datafile)
        if not module:
            check(f"{exe} opens as a data file", False, f"error {ctypes.get_last_error()}")
            continue
        try:
            group = resource(module, 1, 14)                  # RT_GROUP_ICON
            if ico is None:
                check(f"{exe} has no icon", group is None)
                continue
            data = (icons / ico).read_bytes()
            count = struct.unpack_from("<H", data, 4)[0]
            images = []
            for i in range(count):
                w, h, _, _, _, _, size, offset = struct.unpack_from("<BBBBHHII", data, 6 + 16 * i)
                images.append(((w or 256, h or 256), data[offset:offset + size]))
            if group is None:
                check(f"{exe} carries an icon", False, "no icon group 1")
                continue
            n = struct.unpack_from("<H", group, 4)[0]
            same, sizes = n == count, []
            for i in range(n):
                w, h, _, _, _, _, size, rid = struct.unpack_from("<BBBBHHIH", group, 6 + 14 * i)
                sizes.append(w or 256)
                image = resource(module, rid, 3)             # RT_ICON
                same = same and i < count and image == images[i][1]
            check(f"{exe} carries {ico}: the same {count} images", same,
                  "sizes " + ", ".join(str(s) for s in sizes))
        finally:
            k32.FreeLibrary(module)

'''
s = s.replace(anchor, CASE + anchor[1:], 1)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edit_app_icons.py: done in", ROOT)
