=== NEW
The guide's alternative, `libc++_shared.so`, is 1.42 MB stripped and 0.46 MB compressed by gzip in NDK r30. The APK
would have to carry it, since Android offers an app no C++ runtime of its own to link against. The NDK's guide says
that "libc++ is not a system library" and that `libc++_shared.so` "must be included in your app" (section "libc++"),
and that "the libc++ used by the NDK is not the same as the one that's part of the OS" (section "Shared runtimes"); the
system's `libstdc++.so` holds only `new` and `delete` (section "C++ runtime libraries"). The libc++ inside Android is no
NDK library: the NDK's list of the system's libraries for apps names none for C++ ("Native APIs", section "C++
library", https://developer.android.com/ndk/guides/stable_apis), and from API level 24 Android's linker refuses an
app's library that names a platform library outside that list, whether by `DT_NEEDED`, `dlopen` or
`System.loadLibrary` (bionic's document, section "Private API (Enforced for API level >= 24)"). The NDK's libc++ also
names its classes in a namespace of its own, `std::__ndk1`: 581 of `libengine.so`'s symbols and none in LLVM's default
`std::__1` (`llvm-nm`, the APK of 1972+3e8ceef9), while the library itself needs only `libandroid.so`, `libdl.so`,
`libaaudio.so`, `libm.so` and `libc.so` from the phone.
With `libc++_shared.so` in the APK, the four libraries and a `libscmfft.so` beside them would share one runtime, as the
guide asks, but it would not make them smaller. Linked in, the runtime takes 79.3 kB of `libengine.so`, 369.8 kB of
`libgateway.so`, 367.5 kB of `librecorder.so` and 58.4 kB of the bridge, 874.9 kB together, each library holding only
the parts it uses, while `libc++_shared.so` holds all of libc++. These are the symbols' sizes that `libc++_static.a` and
`libc++abi.a` define as code or data of their own, or that `libc++_shared.so` exports (`android_runtime_sizes.sh`), with
the unwinder, 17.9 to 20.0 kB in each library, counted apart. The NDK's runtime therefore adds about
$1423.1 - 874.9 = 548.2$ kB unpacked, somewhat less in fact, since the runtime's unwind tables in each library, which
the symbols' sizes leave out, would go with it. With it, case B would save the whole 230.6 kB of one copy of the FFT
code, the library bringing no runtime of its own, so that B and this runtime together come to about
$548.2 - 230.6 = 317.6$ kB more than now.
A runtime of the app's own, holding only what its libraries use, would be smaller instead, as the user asked next. The
NDK ships `libc++_shared.so` already built, with all of libc++; a shared library linked from the NDK's `libc++_static.a`
and `libc++abi.a` with only the symbols that the app's libraries call kept as roots and exported by a version script
would hold once what static linking now puts into each library. Their union is 369.6 kB of code and data in 2376
symbols, nearly all of it what the gateway and the recorder take alike, since they share 2360 of their runtime's names.
At most 2103 of those names would be exported, 107.6 kB of mangled names and about 50 kB of entries of 24 bytes in the
library's table of symbols, fewer where only the names that the libraries call are exported. Such a library comes to
about 0.37 to 0.53 MB by its symbols and that table, against 874.9 kB linked into the four now and 1423.1 kB for the
NDK's file: about 0.35 to 0.5 MB less than now, an estimate from the symbols, since no such library was built. It
would have to be made anew in every build from what the libraries then call, and checked, since a library that calls
a name it lacks fails to load on the phone ("cannot locate symbol"): the APK's build would compare each library's
undefined symbols with what the runtime and the phone's libraries define, and stop on a gap. It could keep the name
`libc++_shared.so`, the programs linked as with the NDK's runtime and the trimmed file packed in its place, or take a
name of its own, the programs then linked against it by hand. The NDK's guide describes neither.
Most of what the gateway and the recorder take is C++'s locales and streams: grouped by their names, the recorder's
C++ symbols hold about 259 kB of locale facets and 69 kB of streams (`android_runtime_sizes.sh`). Six of the gateway's sources use `<fstream>` or
`<sstream>`, for 14 stream objects in all (`calibration.cpp`, `impedance.cpp`, `record.cpp`, `record_hdf5.cpp`,
`record_zip.cpp` and `ts_params.cpp`), and no source of the engine or the gateway includes `<iostream>`, `<regex>` or
`<locale>`. Written with C's `stdio` instead, they could take most of that out of the gateway and the recorder with
the runtime linked in as now, on every system; that was not measured. The runtime is left as it is, and recorded for
the user as cases C and D.
=== CASE_C
*C, the NDK's shared runtime* (`ANDROID_STL=c++_shared` in the Android presets, the bridge linked to it, and
`libc++_shared.so` packed by `build_apk.sh`), with A or with B. One runtime for every library of the app, as the NDK's
guide asks, and B's saving becomes 230.6 kB; about 548 kB more unpacked than now by the symbols' sizes, and less than
the 0.46 MB of the compressed `libc++_shared.so` more in the APK, about 318 kB more unpacked with B.
=== CASE_D
*D, a runtime of the app's own*, linked from the NDK's static archives with only what the libraries call, made anew
and checked in every build, with A or with B. One runtime, as in C, of about 0.37 to 0.53 MB: about 0.35 to 0.5 MB
less than now by the estimate, with B's 230.6 kB on top. It needs the build step that makes and checks the runtime,
outside what the NDK documents.
=== LAST
B is worth its work if more than one FFT library is to be offered on Android, such as an FFTW build under the GPL beside
the BSD-style one. With PFFFT alone it saves about 1 %. C and D are choices of their own: both bring the app in line
with the NDK's guide, where today only C functions cross between its libraries; C costs about half a megabyte unpacked,
and D saves about as much at the cost of a build step of its own. Writing the six gateway sources' streams with
`stdio` is a further way, open in any of the cases and on every system.
