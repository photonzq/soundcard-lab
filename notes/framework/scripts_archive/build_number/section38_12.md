### 38.12 One build number for the Windows, Linux and Android packages, shown on the pages: the cases

The user asked whether the Windows and Linux packages could be numbered as the Android app is, by its build number
(1919 at commit `04e9c2c7`), optionally with the commit, whether the version 0.1.0 could be dropped, and whether the
pages could report the version. Today the three builds name themselves in three ways, and no page names any of them.

**What each build carries now.**

- **The Windows and Linux packages.** The top-level `CMakeLists.txt` sets `SCM_VERSION` to the project's version, 0.1.0
  (`project(soundcardlab VERSION 0.1.0 ...)`, its only use of that number), followed by `+` and
  `git describe --always --dirty --abbrev=7`, which without tags is the commit's short hash: `0.1.0+04e9c2c`. The
  archive is named from it (`soundcardlab-0.1.0-04e9c2c-windows-x64.zip`), the package's `VERSION` file holds it
  (`packaging/VERSION.in`), `soundcardlab --version` prints it, and both package checks compare the two. Built from a
  copy without git, as the Linux test computer's exports are, it is `0.1.0` alone.
- **The Android app.** `android/build_apk.sh` sets the version code to the number of commits of the tree's history,
  `git rev-list --count HEAD`, so that every commit raises it and Android installs each build over the one before
  (Section 159.53), and the version name to the commit's hash, or `src-` and the source stamp in a copy without git,
  where the version code falls to 1 for a trial build. An APK built so from an export was refused on the phone as a downgrade
  (`INSTALL_FAILED_VERSION_DOWNGRADE`, the installed app at 1837), until `--version-code 1919 --version-name 04e9c2c7`
  were given.
- **The gateway.** It compiles the version in as `SCM_PROGRAM_VERSION` (`gateway/CMakeLists.txt`): the package's
  `SCM_VERSION` when built as part of it, otherwise `dev+` and the commit, as in the development builds and in the
  Android build, which `build_android.sh` configures on its own. It writes it only into the presets it saves (their
  `program`, Section 86.14, `gateway/src/preset.cpp`).

**A build number.** The number of commits of the history of the commit built, $N$ = `git rev-list --count <commit>`,
grows by one with each commit on a line of history and by the commits a merge brings in, so that a later build of main
carries a larger number; it is what the Android app already uses. Two commits on different branches can share a
number, and a shallow clone counts only the commits it holds, so the number alone names a build only on main and in a
full clone; the commit's hash names it everywhere.

**The cases for the user.**

- *B1, the version's form, 0.1.0 dropped.* (a) The number alone, `1919`, the archive
  `soundcardlab-1919-windows-x64.zip`. (b) The number and the commit, `1919+04e9c2c7` (a plus sign, as build metadata is written after a version), the
  archive `soundcardlab-1919-04e9c2c7-windows-x64.zip`, and the same string as the Android app's version name, its
  version code staying the number. In both, a tree with uncommitted changes adds `+dirty` (now `-dirty` from
  `git describe --dirty`), so that a build from changed sources never passes for the commit's.
- *B2, a build from a copy without git* (an export, an archive of the sources). (a) The builder gives the number and the
  commit: CMake options of the package and of the gateway (`-DSCM_BUILD_NUMBER=1919 -DSCM_COMMIT=04e9c2c7`), passed on
  by `build_package_*`, `build_android.sh` and `build_apk.sh` (which already takes `--version-code` and
  `--version-name`); the scripts that build from exports on the Linux test computer take both from the repository
  they export from. (b) `git archive` writes the commit into the export by itself, through a file marked `export-subst`
  in `.gitattributes` whose `$Format:%H$` it replaces; it has no placeholder for the count, so the number still has
  to be given as in (a). (c) Without them the build says so, `unnumbered` and the source stamp, rather than a number
  that could be wrong.
- *B3, the Windows programs' file version* (optional). A version resource in `soundcardlab.exe`, the engine, the gateway
  and the recorder, so that Explorer's Details tab shows the build: the number as the fourth part of the file version
  (`0.0.0.1919`; each part holds at most 65535) and the full string as the product version.
- *B4, what the pages show.* The gateway has the version compiled in already, the commit included, so showing it costs
  only a field of the state message: `program`, with `build` (the number, or null), `commit` (the hash, or null) and
  `text` (`build 1919 (04e9c2c7)`). Where the pages show it: (a) a line in the gear's Settings dialog, on every page;
  (b) the title of the header's page name, as a tooltip; (c) both. The engine is a program of its own and reports no
  version; in a package it is the same build, and a mismatch in a development setup would be a case of its own, for
  later. On the phone the app's own screen could show the same text from its version name.
- *B5, the Android gateway's version.* `build_android.sh` passes the same number and commit to the gateway's build, so
  that the pages served from the phone name the same build as the APK, instead of `dev+04e9c2c`.

The number is found where the sources are a repository (`git rev-list --count HEAD`, `git rev-parse --short=8 HEAD`)
and given where they are not, and the archive's name, the `VERSION` file, `soundcardlab --version`, the presets'
`program`, the state message and the APK's version name are all made from that one pair. Nothing is built yet.
