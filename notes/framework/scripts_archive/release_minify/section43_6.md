### 43.6 The pages' scripts minified by esbuild in the packages, on by default (built)

The user chose to minify the pages' scripts with esbuild, in an option on by default, with the build downloading
esbuild itself, so that it suits a build service such as GitHub's as well (Section 43.5). As built:

- `packaging/minify_web.cmake` pins esbuild 0.28.2, the newest release on the npm registry when it was written, under
  the MIT licence. Its program comes from `SCM_ESBUILD` where that names one; otherwise CMake's `file(DOWNLOAD)` takes
  the registry's archive of esbuild's package for the computer that builds,
  `https://registry.npmjs.org/@esbuild/<platform>/-/<platform>-0.28.2.tgz` for `win32-x64`, `linux-x64` or
  `linux-arm64`, once into a cache, checks it against the SHA-512 that the registry's metadata gives for it, written
  into the file, and unpacks its one program there; each run checks that the program answers `--version` with the
  pinned version. Each failure, no release pinned for the computer, a download that fails, a program that does not
  run, stops the build with a message that names esbuild, what failed and the ways on: `--no-minify`,
  `-DSCM_MINIFY_JS=OFF` or `-DSCM_ESBUILD=<program>`.
- One run of esbuild minifies every `*.js` of the pages' folder: `--minify` without bundling, so that esbuild keeps
  the top-level names ("By default esbuild won't minify the names of top-level declarations",
  <https://esbuild.github.io/api/>, "Minify"), which the scripts share with one another and with the pages' HTML, and
  renames only the local ones; `--target=chrome114,edge114,firefox125,safari17`, the browsers that the pages' popovers
  need already, so that it writes no syntax those browsers lack and lowers none that they have; and `--charset=utf8`,
  which keeps the scripts' letters beyond ASCII as they are rather than as escapes. No script calls `eval` or
  `new Function` or reads a function's `name`, which the renaming could change.
- The top `CMakeLists.txt`: `SCM_MINIFY_JS`, on by default, minifies the package's `web/*.js` at its installation
  (`cmake --install`, CPack's `package`), from the repository's scripts over the copies just installed; `SCM_ESBUILD`
  names a program, `SCM_ESBUILD_CACHE` the cache, by default the build folder's `esbuild`. The package scripts keep the
  cache in `soundcard-deps/esbuild` in the home folder, so that a build folder made afresh does not download esbuild
  again, and take `--no-minify`; `android/build_apk.sh` runs the same script on the app's pages and takes
  `--no-minify` too (BUILDING.md, "A package to redistribute").
- The repository's scripts stay as they are. The checks test them before a package is made, as the user said, and no
  check of the minified scripts is part of the build. Many page checks could not run on them anyway: they cut a
  section out of a script between two comment headings, find a function by its name, or compare two scripts' text. A
  trial (`scripts_archive/release_minify/minified_checks_trial.py`) ran every page check on the minified scripts beside
  the scripts as they are: the 22 that load whole scripts passed on both, and the 14 that read the scripts' text failed
  on the minified ones for that reason, as their messages show ("dbOf not found", a section's heading not found).

What it gives. The 52 scripts take 1160.8 KiB minified in place of 2409.4 KiB, and 405.3 KiB compressed by gzip at level
6 in place of 736.8 KiB, $1 - 405.3/736.8 = 0.450$ less, against the 0.377 of comments and indentation alone (Section
43.5). The main page's 19 scripts cross a network compressed by the gateway as 122.3 KiB in place of 230.3 KiB, 108.0
KiB less: by Eq. (144), $8 \times 108.0 \times 1024 / 10^{7}\ \mathrm{s^{-1}} = 0.088$ s less at its first load over 10
Mbit/s. In the Windows package of 611becdf, `soundcardlab-2010-611becdf-windows-x64.zip`, 6 049 031 bytes against 6 424
476 for a259d160's built the same morning, the scripts' entries take 404.4 KiB in place of 736.8 KiB, 6.9 % of the
archive in place of 11.8 %; of the 375 445 bytes less, $736.8 - 404.4 = 332.4$ KiB, 340 378 bytes, are the scripts', the
rest the programs', which differ between the two commits. The Linux package of 611becdf takes 6 961 760 bytes against 7
450 934, its scripts, compressed together by gzip at level 6, 395 471 bytes in place of 725 632. Each build downloaded
esbuild once into `soundcard-deps/esbuild` (its program 11.7 MB for Windows, 11.4 MB for Linux), the minifying took
under a second, and the Linux package passed `package_check_linux.py`. Every page of the Windows package, served as the
render checks serve the pages and opened in a headless Edge, throws no uncaught exception, as the repository's pages
throw none (`scripts_archive/release_minify/page_load_trial.py`, a one-off look at the package, not part of the build).
