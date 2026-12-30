**The pages' scripts minified.** Both scripts minify the pages' scripts in the package with esbuild (CMake's option
`SCM_MINIFY_JS`, on by default; `notes/framework/framework_plan.md`, Sections 43.5 and 43.6): when the package is
assembled, `packaging/minify_web.cmake` runs esbuild once over every `web/*.js`, keeping the scripts' top-level names,
which they share with one another and with the pages, and writing only syntax that the browsers the pages need already
read (Chrome and Edge 114, Firefox 125, Safari 17, for the pages' popovers). esbuild need not be installed: the first
package build downloads the release that `minify_web.cmake` pins, the archive of esbuild's package for the computer
(Windows x64, Linux x64 or Linux arm64) from the npm registry, checks it against its SHA-512 and keeps its one program
in `soundcard-deps/esbuild` in the home folder, where later builds find it. esbuild runs only in the build, under the
MIT licence; the package does not carry it. `--no-minify` packs the scripts as they are, as does `-DSCM_MINIFY_JS=OFF`
with CMake itself, and `-DSCM_ESBUILD=<program>` names an esbuild of one's own in place of the download, for a computer
without a network connection or of another kind. `android/build_apk.sh` minifies the app's pages the same way and
takes `--no-minify` too. The repository's scripts stay as they are: the checks test them, before a package is made,
and a development build serves them. Minified, the 52 scripts take 1160.8 KiB in place of 2409.4 KiB, 405.3 KiB in
place of 736.8 KiB compressed; an error a browser reports from a package names a place in the minified script.
