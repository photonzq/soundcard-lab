## 166. The licences carried by the web pages: the texts reach every package and the app with the pages, the gateway serves them as it serves the pages, and a page lists them

The Android app's APK carries almost no licence notice: `android/build_apk.sh` on the branch android-port packs the
classes, the manifest, the pages, the JNI bridge and the programs' libraries, while the `licenses/` folder that the top
`CMakeLists.txt` installs into the computers' packages stays behind (Section 159.30, on that branch). Its libraries and
pages contain components whose licences ask for their notice in every copy, binary copies included: the MIT licences
of the program, CivetWeb, yyjson and the icon font, the BSD licences of pocketfft and of the SciPy and NumPy routines
that the gateway ports, the Apache licence of the turbo colour map, and the SIL Open Font License of Selawik. The user
decided that the web pages carry the licences, probably as text that the gateway serves. Every package ships the
pages, so that covers the Windows and Linux packages and the APK at once, and the same texts reach anyone who opens the
pages from another computer or a phone. This section states what each package contains and carries now (166.1, Table
390), how the gateway already serves the files of the pages (166.2), the cases for where the texts live (166.3, Figure
491), for which list a page shows (166.4), for where the pages show it (166.5) and for the pointer to the source that
the GPL asks of a binary (166.6), and the questions for the user (166.7). Nothing is built.

### 166.1 What each package contains, and which notices it carries today

`licenses/README.txt` names the program's components with their licences and says which are in the Windows package
only. The top `CMakeLists.txt` installs it with the texts into the package's `licenses/` folder beside `web/`, and the
texts of the optional components by the options that link them: HDF5's two files and zlib's when the gateway links
HDF5 statically (`GATEWAY_HDF5_STATIC`), FFTW's COPYING and COPYRIGHT when the engine or the gateway links FFTW
(`ENGINE_FFTW`, `GATEWAY_FFTW`), zlib-ng's when the gateway links it (`GATEWAY_ZLIBNG`), and the ASIO SDK's two
licences with the GPLv3's text when the engine has ASIO (`ENGINE_WITH_ASIO`). The release presets of
`CMakePresets.json`, `package-windows` and `package-linux`, turn HDF5, FFTW and zlib-ng on for both systems and ASIO
on for Windows. The APK's programs are built by `build_android.sh` without FFTW, zlib-ng and HDF5, and `build_apk.sh`
packs the pages, which hold the two fonts' licence files (`frontend/web/fonts/`), and no other licence. Table 390 sets
the components against the three packages.

| Component | Licence | Windows package | Linux package | APK (android-port) |
|---|---|---|---|---|
| The program: engine, gateway, recorder, launcher and pages | MIT | yes | yes | yes, without the launcher |
| CivetWeb, the gateway's HTTP and WebSocket server | MIT | yes | yes | yes |
| yyjson, JSON in the gateway and the engine | MIT | yes | yes | yes |
| pocketfft | BSD-3-Clause | yes | yes | yes, for both precisions |
| SciPy's routines, ported into the gateway | BSD-3-Clause | yes | yes | yes |
| NumPy's routines, ported into the gateway | BSD-3-Clause | yes | yes | yes |
| Selawik, the pages' text font | SIL OFL 1.1 | yes | yes | yes |
| The pages' icon font | MIT | yes | yes | yes |
| The colour map turbo | Apache-2.0 | yes | yes | yes |
| FFTW 3.3.10 | GPL-2.0-or-later | yes | yes | no (Section 159.30 leaves it to the user) |
| HDF5, with zlib for its deflate filter | BSD-style; zlib | yes | yes | no |
| zlib-ng 2.2.4 | zlib | yes | yes | no |
| The ASIO SDK 2.3.5 under its GPLv3 option, and its host files | GPL-3.0; the host files' own | yes | no | no |
| The notices carried | | all, in `licenses/` | all, in `licenses/` | the two fonts' files, in the pages' `fonts/` |

*Table 390. The components of the three packages with their licences, and the notices that each package carries today
(sources: `licenses/README.txt`, the top `CMakeLists.txt`, `CMakePresets.json`, and `build_android.sh` and
`android/build_apk.sh` of the branch android-port).*

### 166.2 The gateway already serves every file of the pages' folder

The gateway serves the pages through its own handler, not through CivetWeb's document root. A request for
`/static/<path>` gets the file `<path>` of the pages' folder (`server.cpp`, `static_handler`); a path that holds `..`
or a backslash is answered 404; the file goes out with an entity tag and `Cache-Control: no-cache`
(`http_send_file`), with the type that `mime_type` gives, "text/plain; charset=utf-8" for `.txt` and "text/markdown;
charset=utf-8" for `.md`. The pages' folder is `web/` in a package, found beside the program or one folder up, or the
source tree's `frontend/web` in a developer's build (`main.cpp`, `default_web`); in the app it is the folder into which
`AppFiles.java` copies the APK's pages. A folder `licenses/` inside the pages' folder would therefore be served at
`/static/licenses/` in every package and in the app with no change to the gateway.

Two details follow from the files themselves. Three texts are Markdown files (CivetWeb's, pocketfft's and zlib-ng's),
and how a browser treats a text/markdown file opened on its own varies, shown as text or offered as a download (not
checked browser by browser); a page that fetches the texts and writes each into a `<pre>` element shows every one the
same way, in the pages' style and theme. CivetWeb's licence holds non-ASCII characters in two lines, which the UTF-8
charset of both types covers.

### 166.3 Where the texts live

Figure 491 shows the path that the texts would take. Three cases bring them to the gateway:

- **(A) In the pages' folder of the repository.** `frontend/web/licenses/` holds every text and the index, copied
  there once from `licenses/`, the vendored components' folders and `frontend/web/fonts/`. Every build that ships the
  pages then carries them with no build step, a developer's run from the source tree included. Each vendored
  component's licence stands twice in the repository, so that an update of the component has to update both copies,
  and the texts of components that a package lacks ship in it too, unless the builds leave them out (166.4).
- **(B) Copied by each build into the pages' folder it ships.** The top `CMakeLists.txt` installs the texts that it
  installs today into `web/licenses/`, by the same options, in place of `licenses/` or beside it; `build_apk.sh`
  copies the APK's texts into the pages among its assets, from which `AppFiles.java` already copies the pages. The
  repository keeps one copy of each text and each package carries exactly its own. A developer's run from the source
  tree has none, and the page would say so; and the APK's texts are a list of their own in `build_apk.sh`, which has
  to follow what `build_android.sh` links.
- **(C) The gateway serves the package's `licenses/` folder.** A route of its own, `/licenses/`, serves the folder that
  the gateway finds as it finds the pages, beside the program or one folder up. The computers' packages need no copy;
  but the APK has to carry the texts among its assets and the app has to copy them to a folder that the gateway is
  told of, and a developer's run finds the repository's `licenses/` without the vendored components' texts.

![Figure 491](figures/framework_licences_pages.png)

*Figure 491. The licence texts' path, a proposal: today the Windows and Linux packages carry the texts in `licenses/`,
which no page shows, and the APK carries only the fonts' two files among its pages; in the proposal the texts reach
every package and the app with the pages, by case A, B or C of Section 166.3, the gateway serves them under
`/static/licenses/` (A and B) or by a route of its own (C), and a licences page opened from the Settings dialog lists
them. Drawing: `scripts_archive/licences/fig_licences.py`.*

### 166.4 Which list a page shows

- **(L1) One fixed list for every package**, `licenses/README.txt` as it stands. It names components that a package
  may lack (the APK lacks FFTW, HDF5, zlib, zlib-ng and ASIO), and its paragraph that the package as a whole is
  distributed under the GPL, because the engine and the gateway are linked with FFTW, would be untrue of an APK
  without FFTW.
- **(L2) The list that each build installs.** The build writes the index from the same options by which it installs
  the texts (CMake for the computers' packages, `build_apk.sh` for the APK), so that a page lists exactly what the
  package carries, and the paragraphs on the GPL and on ASIO stand only where they hold. The README becomes a template
  whose parts the options keep or drop.
- **(L3) A full list that the page filters at run time** by what the programs report. The gateway reports its FFT
  library through `fft_backend_text`, while HDF5, zlib-ng and ASIO would need reports of their own. The list then
  follows the running programs, but the reports and the files in the package could disagree.

### 166.5 Where the pages show it

- **(U1) In the Settings dialog**, which the gear of every page opens (`header.js`): a line "Licences" with an
  information icon for the explanation, as the pages give explanations (`button.info` with `span.info-pop`), opening a
  page `licenses.html` in a tab of its own, with the index first and then each text, fetched from `/static/licenses/`
  and shown in a `<pre>` element.
- **(U2) At the foot of the main page**, a short line with the same link: seen without opening a dialog, at the cost
  of a line of the main page's room.

### 166.6 The pointer to the source that the GPL asks of a binary

The packages linked with FFTW are distributed under the GPL (`licenses/README.txt`), the Windows package under its
version 3 because of the ASIO SDK. The GPL asks that a binary come with its source or with a way to get it. Version 2
accepts, in its Section 3, the source itself, a written offer, or, where the binary is offered for copying from a
designated place, "offering equivalent access to copy the source code from the same place"
(`licenses/FFTW-COPYING.txt`). Version 3's Section 6 has the same ways and, where the binary is copied from a network
server, asks for "clear directions next to the object code saying where to find the Corresponding Source"
(`licenses/GPL-3.0.txt`). The licences page could carry that pointer:

- **(S1)** a link to the source of the very version, which the build stamps (`packaging/VERSION.in`, "soundcardlab
  @SCM_VERSION@"), beside the place from which the packages are offered;
- **(S2)** the source of that version shipped in the package itself;
- **(S3)** a written offer, in the terms that the GPL gives.

An APK without FFTW holds no component under the GPL (Table 390), so there the pointer would be a courtesy rather than
a condition; with FFTW (Section 159.30, case 1a) it is the same condition as for the computers' packages.

### 166.7 The questions for the user

1. Where the texts live: (A) in `frontend/web/licenses/` in the repository; (B) copied by each build into the pages'
   folder that it ships; or (C) the package's `licenses/` folder, served by a route of the gateway.
2. Which list a page shows: (L1) the present README for every package; (L2) the list that each build installs; or
   (L3) a full list filtered by the programs' reports.
3. Where the pages show it: (U1) a line in the Settings dialog; or (U2) a line at the foot of the main page.
4. The pointer to the source: (S1) a link to the version's source, (S2) the source in the package, or (S3) a written
   offer; and whether the APK carries it while it holds nothing under the GPL.
