### 166.8 The user's choices, as built: the texts copied into the pages' licenses folder by each build, a minimal index, and a link in the Settings dialog

The user chose case B for where the texts live, "copied into a licenses folder during build, don't change them just
copy and rename", a very minimal HTML page as the index, and case U1, a link in the Settings dialog. For the source the
user said "let's just ignore it for now, anyone distributing the pkg take care", so the pages carry no pointer to the
source (166.6), which is left to whoever passes a package on.

**As built.** `packaging/web_licenses.cmake` holds the one list of the texts. It is the list of the package's
`licenses/` folder in the top `CMakeLists.txt`, with the optional texts taken by the options that link them: HDF5 with
zlib, FFTW, zlib-ng, the ASIO SDK, and PFFFT for the Android build of Section 159.36. The script copies each text
unchanged into a folder under the name that `licenses/` gives it, ".md" taken as ".txt" so that the browser shows
CivetWeb's, pocketfft's and zlib-ng's texts as text too (166.2). It also writes `index.html`: a heading, one sentence
and a list of links, in the list's order. The top `CMakeLists.txt` runs it at configure time into the build folder and
installs that folder as `web/licenses/`, beside the `licenses/` folder that the package keeps as before, since its
checks and its README name that folder. The gateway serves the new folder at `/static/licenses/` with no change of
its own (166.2). The Settings dialog ends with a line "Licences", which opens `/static/licenses/index.html` in a tab
of its own. The list follows each build (case L2), while the README is copied as it stands, by the user's "don't
change them"; on a build without FFTW its paragraph on the GPL therefore still reads as written. The Android app's
build is to run the same script into the pages that it packs, `cmake -DSRC=<repository root> -DDEST=<folder>
-DWITH_PFFFT=ON -P packaging/web_licenses.cmake`, in `android/build_apk.sh` on the branch android-port, with the app's
session. A developer's run from the source tree serves `frontend/web` without the folder, and the link then finds
nothing.

**Checks.** The Linux package's configure step (`cmake --preset package-linux`, on the Linux test computer, from HEAD
with this change's files) wrote the folder with its 16 texts and the index: the program's licence, the README, SciPy's,
NumPy's, turbo's, CivetWeb's, yyjson's, pocketfft's, Selawik's, the icon font's, HDF5's two, zlib's, FFTW's two and
zlib-ng's. Every text compared was byte for byte its source, the renamed Markdown files among them. The script run on
its own with PFFFT, as the Android build will call it, wrote the app's 11 texts and the index, PFFFT's licence
byte for byte. Both package checks now expect the folder's index, its README and CivetWeb's renamed text, and the
Windows check also expects the ASIO SDK's licence there. No package was built or run for this change.
