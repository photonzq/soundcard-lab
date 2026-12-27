### 159.46 The APK's licences index no longer names zlib's text, which the APK does not carry, and what else in it does not fit the APK

The APK's licences leave zlib's text out, since its HDF5 links Android's own `libz.so` (Sections 159.43 and 159.44),
but `licenses/README.txt`, which names each text and which the pages copy unchanged, still had the line
"zlib-LICENSE.txt zlib (zlib licence): HDF5's deflate compression". The user asked for that to be fixed at once.

**The fix (336bf330).** `packaging/web_licenses.cmake` removes that line from the pages' copy of `README.txt` where
zlib's text stays out (`WITH_ZLIB` off, or the eighth argument of its functions false), after the copy; every other
line, and the copy wherever zlib's text is in, stay as they are. The computers' packages, whose `licenses/` folder
the top `CMakeLists.txt` installs with zlib's text, and their pages are unchanged.

**The check.** Run as a script on the Linux test computer with `-DWITH_PFFFT=ON -DWITH_HDF5=ON`: with
`-DWITH_ZLIB=OFF` the folder held 14 texts, none of them zlib's, and its `README.txt` 50 lines, the zlib line gone and
the zlib-ng line kept; with `-DWITH_ZLIB=ON` 15 texts with zlib's, and `README.txt` byte for byte the repository's.
The two copies differ by that one line alone.

**What else in the APK's copy does not fit the APK, for the user.** `README.txt` describes the computers' packages:

- it names FFTW's two texts and says that the package as a whole is under the GNU General Public License because the
  engine and the gateway are linked with FFTW, while the APK links no FFTW (PFFFT and pocketfft, Section 159.36) and
  carries neither text, so that on the phone the program's own licence (MIT) and the components' permissive licences
  apply;
- it names zlib-ng's text, which the APK lacks too (zlib-ng stays out of the Android build, `build_android.sh`);
- it does not name PFFFT's text, which the APK carries (`PFFFT-LICENSE.txt`, BSD-style);
- its last paragraph names the computers' C and C++ runtimes and not the Android build's, LLVM's libc++, linked in
  statically.

A copy written for each build, naming only the texts that the folder holds and the licence that applies to the whole,
would fit every build; that is the user's to decide.
