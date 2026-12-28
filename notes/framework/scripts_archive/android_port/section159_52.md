### 159.52 A release APK from the same script: the user's own key, no debug mode, stripped libraries and a version code, with the choices for the user

The user asked for a scripted option that builds a release APK. `android/build_apk.sh` makes only the build for trials:
it signs with Android's debug key (alias androiddebugkey, password android, in `~/.android/debug.keystore`), writes
version code 1 every time, and packs the three programs' libraries as `build_android.sh` left them, with their debug
information. The NDK compiles with debug information, and Gradle would strip it when packing; this script packs the APK
itself and has no such step. Measured on the Linux test computer with the NDK's `llvm-strip` on the libraries of a
current build of the branch:

- `libgateway.so`: 77 886 968 bytes as built, 10 608 920 with `--strip-debug` (the debug information removed, the symbol
  table kept), 9 214 736 with `--strip-all` (the symbol table removed too);
- `librecorder.so`: 13 321 824, 2 107 856 and 1 693 392 bytes;
- `libengine.so`: 8 435 336, 1 366 600 and 1 155 560 bytes.

The debug information is 86 % of the three libraries; the symbol tables are a further 2.0 MB. Neither is code: the
phone runs the same instructions either way, and the dynamic symbols, which the JNI bridge's `dlsym` and the crash
report's `dladdr` read, stay in every case.

The proposed option, `--release`, changes four things and leaves the build otherwise as it is.

1. The key. `--release` refuses to run without `--keystore` and `--key-alias`, so that a release is never signed with
   the debug key. The keystore lies outside the repository, and its two passwords never appear on a command line or
   in a file of the repository. BUILDING.md gives the `keytool` command that makes the key once, which the user runs,
   choosing the passwords. The key has to be kept: an APK signed with another key cannot update the installed app.
2. No debug mode. `--release` refuses `--debuggable`.
3. Stripped libraries. The copies packed into the APK are stripped with the NDK's `llvm-strip`. The unstripped
   libraries stay in the build folders, and the script also copies them into a folder beside the APK, so that the
   addresses of a crash can be named afterwards (`ndk-stack`, `llvm-symbolizer`).
4. A version code. Android installs an update only when its version code is higher than the installed one's; the
   script writes 1 every time, which was left open in Section 159.45.

The choices for the user:

- S1, how far a release strips: (a) `--strip-all`, the smallest, about 12.1 MB of libraries in all, where Android's
  crash reports show addresses with the exported names only and the copies beside the APK name the rest; or (b)
  `--strip-debug`, which keeps the symbol tables, and with them the function names in Android's crash reports, for
  2.0 MB more.
- S2, the builds for trials: strip their debug information too (`--strip-debug`, the APK much smaller and the crash
  reports' names kept), or leave them as they are now.
- V, the version code of a release: (a) given by hand with `--version-code N`, required with `--release`; or (b)
  derived from the tree, the number of commits on the branch (`git rev-list --count HEAD`), which grows with every
  commit, with `--version-code` needed only in an export without git.
- K, the passwords: (a) asked by `apksigner` on the terminal, for builds started by hand; or (b) also taken from two
  environment variables that the user names, for builds that run unattended, through `apksigner`'s own `env:` form.
