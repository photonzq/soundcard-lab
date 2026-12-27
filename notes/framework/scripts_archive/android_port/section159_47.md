### 159.47 The pages' licences index written for each build, as the user asked: the APK's names only what the APK carries, and says which licence applies to it

The user asked for the APK's copy of `licenses/README.txt` to be fitted to the APK, after Section 159.46 found that,
beyond zlib's line, it named FFTW and the GNU General Public License, zlib-ng and the computers' runtimes, none of which
the APK has, and left out PFFFT, which it carries. This subsection records what was built (9634675a) and how it was
checked.

**What was built.** `packaging/web_licenses.cmake` writes the pages' `README.txt` for the build in a new function,
`scm_web_readme`, in place of copying it unchanged; `licenses/README.txt` and the computers' packages' `licenses/`
folders, which the top `CMakeLists.txt` installs, are unchanged. The README's text is taken apart at its blank lines,
and each paragraph is kept, dropped or replaced by what the build carries:

- An entry of its lists, a line that begins with a file name with the indented lines after it, stays only where the
  build carries the text it names. This covers zlib's line, which took 159.46's removal's place, and drops FFTW's two
  lines and zlib-ng's from the APK.
- "In the Windows package only:", its list and the paragraph on Steinberg's ASIO Compatible logo stay only with ASIO.
- Without FFTW and without ASIO the paragraph on the GNU General Public License becomes "No component under the GNU
  General Public License is linked into this build: the program's own licence (soundcardlab-LICENSE.txt) and the
  licences of the components above apply, each to its part"; with ASIO and without FFTW it says that the ASIO SDK's
  GPLv3 option makes the package GPL-3.0.
- Without FFTW, pocketfft's entry says that pocketfft also transforms the doubles of the lengths PFFFT does not
  transform (or every double, without PFFFT); with PFFFT's text in the build and no entry for it in the README, PFFFT's
  entry comes in after pocketfft's: "PFFFT 1.3.2, the marton78 fork (BSD-style licence, J. Pommier, H. Ayguen, D. Mambro
  and FFTPACK's UCAR notice)", the copyright holders of its `LICENSE.txt`.
- For the Android app (`FOR_ANDROID` in script mode, a ninth argument of `scm_web_licences`), which
  `android/build_apk.sh` now passes, the program's parts name the app instead of the launcher, HDF5 is linked into
  the gateway alone (the recorder's library does not take it in, Section 159.43), and the paragraph on the runtimes
  names LLVM's libc++,
  linked in statically under the Apache License 2.0 with LLVM Exceptions, whose exception asks for no notice for the
  parts that a program's object code embeds.

The README's semicolons are held as a placeholder while CMake takes the text apart, since CMake splits its lists at
semicolons.

**The checks.** Run as a script on the Linux test computer:

- with the Windows package's flags (HDF5, FFTW, zlib-ng and ASIO) the copy equals `licenses/README.txt` byte for byte,
  apart from its line ends;
- with the Linux package's (HDF5, FFTW and zlib-ng) the copy lacks the Windows-only paragraphs on the ASIO SDK and its
  logo, and nothing else;
- with the APK's (PFFFT, HDF5 without zlib, `FOR_ANDROID`) the copy names the 13 texts that the folder holds and no
  other, pocketfft and PFFFT as above, no FFTW, zlib, zlib-ng or ASIO, the paragraph on the licence that applies without
  the GPL, the app, and libc++; no line is longer than 120 characters.

`build_apk.sh` then built the APK from the libraries already in its build root (their source stamp matched), and the
`README.txt` inside it, read with `unzip -p`, equals the script's copy for the APK.
