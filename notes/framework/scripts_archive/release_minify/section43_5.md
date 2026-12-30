### 43.5 What minifying the scripts would need, and what it would add to the build

The user asked again what minifying the pages' scripts would need, if it is worth doing, and whether it would add to
the build's dependencies. The scripts have grown since Section 43.2 was measured, so its numbers were taken again on
main a259d160, with the same scripts (`scripts_archive/web_release_numbers.py`, `web_parse_time.js`) and one that
splits a package's archive by part (`scripts_archive/web_release_share.py`).

**What it would save now.** The 52 scripts take 2409.4 KiB, 736.8 KiB compressed by gzip at level 6, against 999.3 KiB
in 27 scripts when Section 43.2 was written. In the Windows package of a259d160, 6 424 476 bytes or 6273.9 KiB, they
take 736.8 KiB of the zip's entries, 11.8 %, with the programs 79.6 % and the rest of the pages 5.1 %: a full minifier
can take at most that 11.8 % off the archive. Comments and indentation out, every name kept, take the scripts to 458.7
KiB compressed, $f = 1 - 458.7/736.8 = 0.377$ less, and every stripped script still parses (52 of 52, `node --check`).
By Eq. (143), $\Delta A = f\,S_\mathrm{js} = 0.377 \times 736.8\ \mathrm{KiB} = 277.8$ KiB, and
$\Delta A / A = 277.8/6273.9 = 4.4$ % of the archive, against 2.8 % then. The main page's files cross a network
compressed by the gateway (Section 43.3, item 2) as 277.6 KiB, 185.8 KiB stripped; by Eq. (144) over 10 Mbit/s that is
$8 \times 284\,262 / 10^{7}\ \mathrm{s^{-1}} = 0.23$ s against $8 \times 190\,259 / 10^{7}\ \mathrm{s^{-1}} = 0.15$ s,
75 ms less, and over 100 Mbit/s 7.5 ms less, at the first load and after a new release only, since the browser keeps the
files until they change (item 1); on the computer the gateway runs on, nothing. V8 compiles all 52 scripts in 79.3 and
79.9 ms as they are and in 74.0 and 73.7 ms stripped (two runs, the median of 20 each); the main page loads 718.2 KiB of
the 2409.4 KiB, so its start would be about 2 ms quicker.

**What any minifier needs in this build.** A step that writes minified copies into the package only, at its
installation (the root `CMakeLists.txt` installs `frontend/web` as it is), and the same step in the Android build,
which copies `frontend/web` into the app's assets (`android/build_apk.sh`); the repository's scripts stay as they are,
so that the page checks, which load `frontend/web`, and a developer's build see readable code. The checks would then
have to run on the minified copies as well, or a mistake of the minifier would ship unseen: the page checks pointed at
the package's `web/`, and a package check that loads each page in a headless browser. A browser's error would point
into minified code, unless source maps are written and kept beside each release, as the debug files are (item 5). And
the package's scripts would no longer be readable by a user of the program as they are now. The pages' scripts share
their global names: a function or class defined in one script is called from another and from the pages' HTML, so a
minifier must keep the top-level names and rename only the local ones.

**What it would add to the build.** The release build needs CMake and a C++ compiler with the libraries of
`packaging/build_deps_*`; Python and Node.js serve only the checks and the profiling (BUILDING.md: no build step uses
Python). The usual minifiers each add a dependency:

- **esbuild**, a single native program per platform, MIT licence, obtained from the npm registry's archive of its
  platform package without npm itself (<https://esbuild.github.io/getting-started/>, "Other ways to install", "Download
  a build"); the build would download and check one program for Windows x64 and one for Linux x64, the Android build
  using the Linux one. Without bundling it keeps the top-level names and renames the local ones ("By default esbuild
  won't minify the names of top-level declarations", <https://esbuild.github.io/api/>, "Minify"), keeps licence
  comments, and writes source maps with `--sourcemap`.
- **terser**, a JavaScript program, BSD licence: Node.js becomes needed for the release build, with terser and its four
  dependencies from npm (`@jridgewell/source-map`, `acorn`, `commander` and `source-map-support`, by its
  `package.json`), held at fixed versions by a lock file. Its `toplevel` option is off by default, so it keeps the
  top-level names (README, "Mangle options", <https://github.com/terser/terser>), and it writes source maps with
  `--source-map`.
- **A stripper in Python**, such as the tokenizer of `web_release_numbers.py`, which takes out comments and indentation
  and keeps every name: Python 3 becomes needed for the release build.
- **A stripper compiled with the program**: the same tokenizer written in C++, built by CMake with the compiler the
  build has already and run at the package's installation and in the Android build. Nothing is added to the build's
  dependencies; it does only the safe part, the 4.4 % above, and its tokenizer, which tells a regular expression from a
  division by what comes before it, is code of the project's own to keep and to check.

How much more than stripping a full minifier would take off was not measured, since that needs one of the tools
downloaded; it lies between the 4.4 % of stripping and the scripts' whole 11.8 % of the archive.

**The cases for the user.** Not minified, as now: readable scripts, the same files the checks run, 4.4 % more
archive than stripped and nothing more on the computer the gateway runs on. Stripped by a C++ tool of the build's own,
perhaps as an option off by default like the debug files: no new dependency, 4.4 % less archive, 75 ms less at the
main page's first load over 10 Mbit/s, the checks run on the stripped copies too. Minified by esbuild: one downloaded
program per platform in the build, between 4.4 and 11.8 % less archive, with source maps to keep. Minified by terser:
Node.js and five npm packages in the build, for about the same.
