### 178.10 The FFT library and the trimmed runtime are the Android build's default, with LLVM's licence in the app

The user installed the trial APK of 178.9's case B and D (2014+c84f14e2.trial) on the phone, found that it works, and
asked to make it the default, with the licences considered. Commit a7b8993e makes it so; the computers' packages are
unchanged. The licences are the larger part of this subsection, because a `libc++_shared.so` in the APK is a copy of
LLVM's library itself, which the static runtime was not, and that changes what the app has to carry.

- **What the build does now.** Both Android presets link the libraries against the NDK's shared C++ runtime
  (`ANDROID_STL` `c++_shared`), and the engine's preset builds the FFT layer as `libscmfft.so` (`SCM_FFT_SHARED`,
  which `engine/CMakeLists.txt` no longer refuses on Android). The gateway, a CMake project of its own in the Android
  build, imports the engine's `libscmfft.so` from the engine's build folder (`SCM_FFT_LIBRARY`, which
  `build_android.sh` gives it) and links it as the root build's gateway links the engine's target. `build_apk.sh`
  packs `libscmfft.so` with the three programs' libraries, links the JNI bridge to the shared runtime, and runs
  `android/trim_cxx_runtime.sh`, 178.9's script: it links the APK's `libc++_shared.so` from the NDK's static libc++
  and libc++abi with only the symbols that the libraries take, then checks that every symbol each library leaves
  undefined is defined by a library it names, and the build stops if one is not. Case E's linker option is not
  needed, since no library links libc++ statically any more, and the app has one runtime, as the NDK's guide asks
  (178.7).
- **The APK built from the commit.** The Linux test computer built version 2019+a7b8993e from an export of the commit
  with a build folder of its own (`default_run.sh`; an export of the same change on the main before, ae960925, gave the
  same). It compiled with no warnings; the libraries take 131 of the 2337 symbols that the NDK's `libc++_shared.so`
  exports, and the check found none missing; and every program and library needs only the phone's system libraries,
  `libscmfft.so` and `libc++_shared.so`. The libraries stripped as a release packs them come to 9,835,008 bytes, the
  trial's to the byte (`trial_sizes.sh`), against 12.318 MB before (Table 410): $12.318 - 9.835 = 2.483$ MB, or
  $2.483 / 12.318 = 20.2$ % less. The APK is 5.411 MB against the trial's 5.407 MB: the licence text below adds 6.5 kB
  compressed (68.5 kB as text), and the rest of the app changed in between (159.57 and 159.58). The build was not
  installed on the phone; the user's run was of the trial APK.
- **Programs run from adb's shell need the two libraries beside them.** The engine, the gateway, the recorder and the
  check programs, run from `/data/local/tmp/scm`, now load `libscmfft.so` and `libc++_shared.so`, which that folder
  has to hold, with `LD_LIBRARY_PATH` naming it. The runtime there should be the NDK's own, whole: the APK's holds only
  what the app's libraries use, and a program or a check program that uses another part of libc++ would not find it.
  `BUILDING.md` says so; no program was run this way here.

**The licences.** This is a reading of the licence texts, not a lawyer's opinion.

- **Four of LLVM's runtime libraries are in the app.** libc++, the C++ standard library, and libc++abi, its support for
  exceptions and run-time type information, make up `libc++_shared.so`. The NDK's clang links the other two into
  every library it builds, whichever runtime is chosen: compiler-rt's builtins, helper routines for arithmetic
  (`libclang_rt.builtins-aarch64-android.a`), and libunwind, the unwinder that exceptions use (`-l:libunwind.a`), as
  the driver's command line shows (`clang++ -###`) for a shared library with `-static-libstdc++` and without it. That
  was so before this change as well.
- **Their licence.** Each library's `LICENSE.TXT` in the LLVM project gives the Apache License 2.0 with LLVM
  Exceptions and, for code that was contributed before LLVM's relicensing and has not been relicensed, the legacy
  licence: the University of Illinois/NCSA licence or the MIT licence, at the user's choice. The four files of
  release 21.1.0 differ only in the library's name and one year. The NDK r30, whose clang is 21.0.0 (Android's
  r574158c), carries the same texts for libc++, libc++abi and compiler-rt in its `NOTICE.toolchain` (compared with
  `diff -w`), and none that names libunwind.
- **What Apache 2.0 asks of a redistribution in object form.** Its Section 4: (a) every recipient gets a copy of the
  licence; (b) each modified file carries a prominent notice that it was changed; (c) the copyright and attribution
  notices of the source form are kept, which concerns only a redistribution of source; (d) the attribution notices of
  the work's NOTICE file go with it, where the work has one, which these libraries do not.
- **The LLVM exception covers runtime code in one's own binaries, not a copy of the runtime as a library.** The
  exception lifts Sections 4(a), 4(b) and 4(d) where, as a result of compiling one's own source code, portions of
  LLVM's code are embedded into the object form of that source code (the part headed "LLVM Exceptions to the Apache
  2.0 License" in each text). With the static runtime that described the app: the parts of libc++ that each library
  used were embedded into that library, the object form of the app's own source. The `libc++_shared.so` in the APK is
  another case: a library made of libc++ and libc++abi alone, not the object form of the app's source, so it is a
  redistribution of LLVM's work in object form, and Section 4 applies in full. The app therefore carries the licence
  text (4(a)). No source file of LLVM's was changed; the library was linked from the NDK's unmodified static libraries,
  keeping only the parts that the app's libraries use, and the head of the licence file and README.txt say so, which
  meets 4(b) where a linker's selection counts as a change. Section 4(c) does not apply, since no source is
  distributed, and 4(d) has no NOTICE file to draw from. The builtins and libunwind in each library stay under the
  exception, as before.
- **The legacy licences have no exception.** The NCSA licence asks that a redistribution in binary form reproduce the
  copyright notice, the list of conditions and the disclaimers in the documentation, and the MIT licence that the
  notice and the permission be included in all copies or substantial portions. For whatever parts of the four
  libraries are still under them, that held before this change too, for the static runtime and for the builtins and
  libunwind in every library; the app carried no text of LLVM's then, and README.txt only named the licence. The text
  now in the app meets both conditions, for the shared runtime and for the parts linked into each library.
- **What the app now carries.** `licenses/LLVM-runtimes-LICENSE.txt`: a header that says which part of the app each
  library is in and how `libc++_shared.so` was made, then the four `LICENSE.TXT` files of LLVM 21.1.0, unchanged,
  written by `make_llvm_licence.py`. `packaging/web_licenses.cmake` copies it into the app's licences
  (`assets/web/licenses`, which the Settings dialog links), for the Android build only; README.txt there gains an entry
  for it after the QR Code generator's, and its paragraph on the runtime now says that the app carries
  `libc++_shared.so` under that licence. The APK of 2019+a7b8993e holds the file unchanged (the same SHA-256 as the
  repository's), and its index links it. The computers' packages do not carry the file: their programs link
  Microsoft's runtime or GCC's, as before. The repository's README.txt, which describes every package, says that the
  app carries `libc++_shared.so` with that licence's text.
- **The licences together.** The Apache License 2.0 sits beside the program's MIT licence and the components'
  BSD-style and zlib licences without conflict: each part keeps its own licence (README.txt). The Android build links
  no component under the GNU General Public License; were one linked, Apache 2.0 is compatible with its version 3, and
  the LLVM exception's second paragraph provides for combinations with code under its version 2.
- **`libscmfft.so` changes no licence.** It holds PFFFT and pocketfft, whose texts the app carries already
  (`PFFFT-LICENSE.txt`, `pocketfft-LICENSE.txt`), and a shared library of their code asks nothing more than the same
  code linked into the programs. The interface lets another FFT library take its place (178.5): whoever builds a
  `libscmfft.so` with FFTW and puts it into an APK that they distribute makes that APK a combination with code under
  the GPL, which, as README.txt says for the computers' packages, goes out under the GPL with its source. The app as
  built carries no such library.
