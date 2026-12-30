"""The notes of plan Section 38.12 as built: the plan's subsection gains the user's choices and what was built (put before
Section 39), interfaces.md the state message's program and the gateway's version, BUILDING.md the packages' version
and the APK's version name. Exact replacements found once; the files keep their line ends.

    python edit_build_number_notes.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

PLAN = [
    ("""and given where they are not, and the archive's name, the `VERSION` file, `soundcardlab --version`, the presets'
`program`, the state message and the APK's version name are all made from that one pair. Nothing is built yet.
""",
     """and given where they are not, and the archive's name, the `VERSION` file, `soundcardlab --version`, the presets'
`program`, the state message and the APK's version name are all made from that one pair.

**The user's choices.** B1 (b), the number and the commit, 0.1.0 dropped; B2 (a), the builder gives both where the
sources are no repository; B3, the Windows version resources; B4 (a), a line in the Settings dialog; and with them B5,
the Android gateway built with the same pair, so that the pages served from the phone name the APK's build; and B6
(b), asked once the first builds were made, only a change to the program's sources marks a build `.dirty`.

**Which changes mark a build `.dirty` (case B6).** The first development builds from the shared checkout read back
`.dirty` although the question was only whether their programs were the commit's: `git describe --dirty`, the test the
version used before, counts a change to any tracked file, and the checkout held other sessions' notes in progress and
five figure PDFs that git sees as changed only through the sizes of the Drive's placeholders. Three cases were put to
the user: (a) any tracked change, as before; (b) a change to the program's sources only; (c) no mark at all, the commit
alone. The user chose (b). The program's sources are the files the programs, the package and the APK are built from:
the top-level `CMakeLists.txt` and `CMakePresets.json`, `LICENSE` and `licenses/`, `packaging/`, `engine/` and
`gateway/` without their `checks/`, `launcher/`, `frontend/web/` and `frontend/examples/` (both installed in the
package), `android/` and `build_android.sh`. A file git does not track is not counted, as with `git describe --dirty`.
The APK's version name already tested a list of the same kind for its `-modified` (`engine gateway android frontend
packaging`, files git does not track included).

**As built.**

- `packaging/scm_version.cmake` finds the pair when a build folder is configured: `SCM_BUILD_NUMBER`, `SCM_COMMIT` (8
  digits), `SCM_DIRTY` (`git status` over the program's sources of case B6, from the repository's root and without
  git's optional locks) and `SCM_VERSION`, `1920+6b832661`, `.dirty` after it for such changes, `unnumbered` without
  a number (`unnumbered+H` with the commit alone). A value given as a CMake option or an environment variable of the
  same name wins over git's. The top-level `CMakeLists.txt` takes it, and the engine's and the gateway's when they
  are built alone; `project()` carries no version any more, and CPack's version is the build number, the archive's
  name carrying the whole version: `soundcardlab-1920-6b832661-windows-x64.zip`.
- `scm_version_resource` gives `soundcardlab.exe`, the engine, the gateway and the recorder a version resource from
  `packaging/version.rc.in`: file and product version 0.0.0.N (0 past 65535) and the version text, which the built
  programs read back as `1970+f794c35d.dirty` in a development build from the shared checkout, whose program files
  this work had changed before its commit.
- The gateway compiles in `SCM_PROGRAM_BUILD`, `SCM_PROGRAM_COMMIT` and `SCM_PROGRAM_DIRTY` beside
  `SCM_PROGRAM_VERSION` and sends them in the state message as `program`, `{build, commit, dirty, version}`
  (interfaces.md, Section 8, the `state` row). The Settings dialog writes after its Licences link
  " · soundcardlab build 1920 (6b832661)", with ", changed sources" inside the brackets for a build from changed
  sources and ", an unnumbered build" without a number.
- `android/build_apk.sh` takes the number from `--version-code`, else `SCM_BUILD_NUMBER`, else git, and the commit from
  `SCM_COMMIT`, else git, and exports both for `build_android.sh`, so that the gateway inside names the same build;
  the APK's version name is `1920+6b832661` by default, no longer the commit alone with `-modified`, and its `.dirty`
  comes from the same list of the program's sources.
- The builds from exports on the Linux test computer give the pair from the repository they export from
  (`scripts_archive/build_number/linux_package_apk_run.sh`), and the installed package takes its archive's name.
- Checks: `main_check` reads the state's `program` against the build's values and the version against the number and
  the commit (five checks); `settings_check.js` the Settings line for a numbered build, an unnumbered one from changed
  sources, and a state without `program`; `preset_check` the version's presence, as before; the package checks still
  compare `soundcardlab --version` with `VERSION`. On Windows the engine, the gateway and the recorder built with it
  carry the version resource, `main_check` (1077 checks) and all 36 page checks pass, with no compiler warning. In
  the shared checkout the test of case B6 listed the program files changed and none of the checks, the notes or the
  five figure PDFs that git also saw as changed; the APK script's test, run alone there, gave `.dirty` as the CMake
  module did.
"""),
]

IFACE = [
    ("""the Settings dialog its Mode lists from it, Sections 27.5 and 27.6), `running`,""",
     """the Settings dialog its Mode lists from it, Sections 27.5 and 27.6), `program` (the gateway's build,
`framework_plan.md`, Section 38.12: `build`, the build number, 0 when not known; `commit`, the commit's hash, 8 digits,
empty when not known; `dirty`, true for a build whose program sources held changes not committed (Section 38.12, case
B6); `version`, the version text,
`1920+6b832661`; the Settings dialog names it after its Licences link), `running`,"""),
    ("""The gateway is built with the program's version as `SCM_PROGRAM_VERSION` (`gateway/CMakeLists.txt`): the package's
`SCM_VERSION` when built as part of it, else `dev+` and `git describe --always --dirty` of the checkout.""",
     """The gateway is built with the program's version as `SCM_PROGRAM_VERSION` (`gateway/CMakeLists.txt`): the package's
`SCM_VERSION` when built as part of it, else the same found for the gateway alone (`packaging/scm_version.cmake`), the
build number and the commit, `1920+6b832661` (`framework_plan.md`, Section 38.12)."""),
]

BUILDING = [
    ("""`packaging/build_deps_linux.sh` into `~/soundcard-deps/install` (it downloads with wget or curl). The package runs on
distributions whose glibc is at least as new as the build computer's, so an older build computer reaches more systems.
""",
     """`packaging/build_deps_linux.sh` into `~/soundcard-deps/install` (it downloads with wget or curl). The package runs on
distributions whose glibc is at least as new as the build computer's, so an older build computer reaches more systems.

**The version.** A package is named by its build number and the commit it was built from,
`soundcardlab-1920-6b832661-windows-x64.zip`: the number of commits of that commit's history (`git rev-list --count
HEAD`), which every later commit on main raises, and the commit's first eight hexadecimal digits
(`packaging/scm_version.cmake`; `notes/framework/framework_plan.md`, Section 38.12). Changes not committed to the
program's sources add `.dirty`; changes to the notes, the checks or the documents at the root do not. The same pair,
`1920+6b832661`, is the package's `VERSION` file and `soundcardlab --version`, the Windows
programs' version resource (the number as the fourth part of the file version, 0.0.0.1920, in the file's
Properties), the gateway's version in the presets it saves and in the Settings dialog of every page, and the Android
app's version code and name. Built from a copy of the sources that is no git repository (an export), a build needs both
given, as the environment variables `SCM_BUILD_NUMBER` and `SCM_COMMIT` or as CMake options of those names; without
them it is named `unnumbered`.
"""),
    ("""   update only over a lower one, is the number of commits of the tree's history (`git rev-list --count HEAD`) for every
   build; `--version-code` gives another, and a tree that is no repository needs it for a release. The app shows the
   tree's git commit as its version name, with "-modified" where the tree differs from it, or the source stamp where
   the tree is no repository; `--version-name` gives another. `--app-id` gives another application id than
   `org.soundcardlab`, `--keystore` another key, and `--out` another path for the APK.""",
     """   update only over a lower one, is the build number, the number of commits of the tree's history (`git rev-list
   --count HEAD`) for every build; `--version-code` or the environment's `SCM_BUILD_NUMBER` gives another, and a tree
   that is no repository needs one of them for a release. The app's version name is the build's version as the
   packages name it, `1920+6b832661` (`.dirty` for changes to the program's sources), the commit taken from
   `SCM_COMMIT` where the tree is no repository, or the source stamp where neither is known; `--version-name` gives
   another. The pair goes on to `build_android.sh`, so that the gateway inside names the same build on the pages.
   `--app-id` gives another application id than `org.soundcardlab`, `--keystore` another key, and `--out` another path
   for the APK."""),
]


def apply(path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path)


apply(ROOT / "notes" / "framework" / "framework_plan.md", PLAN)
apply(ROOT / "notes" / "framework" / "interfaces.md", IFACE)
apply(ROOT / "BUILDING.md", BUILDING)
