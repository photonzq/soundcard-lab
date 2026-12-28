### 159.53 The release APK as the user chose it: a release strips everything, a trial build its debug information, and the version code counts the commits

Of the choices of Section 159.52 the user took S1 (a), a release stripped of its symbol tables too; S2, the trial
builds stripped of their debug information; and V (b), the version code counted from the commits. For K the user
chose that a release keeps the debug key and the application id `org.soundcardlab`, the same as the trial builds,
until that is changed, so `--release` needs no key of its own and the passwords stay those of Android's debug key;
a release never makes that key, so that it always takes the existing one, which the installed app was signed with.
`edit_release_apk.py` made the changes.

- `android/build_apk.sh --release` builds the APK for others: never debuggable (it refuses `--debuggable`), its
  libraries stripped with the NDK's `llvm-strip --strip-all`, signed as before.
- Every build strips the libraries it packs, a trial build with `--strip-debug`, which keeps the symbol tables and so
  the function names in Android's crash reports. The libraries as built are copied first into a folder beside the APK,
  named as the APK with `.symbols` in place of `.apk`, so that a crash's addresses can be named afterwards.
- `--version-code N` gives the version code, and by default it is the number of commits of the tree's history
  (`git rev-list --count HEAD`) for every build, not only for a release: a trial build and a release share key and
  application id, so a trial build with version code 1 could not install over a release, which Android refuses for a
  lower version code. A tree that is no repository needs `--version-code` for a release and takes 1 for a trial build.
- BUILDING.md's Android section has the release command in step 2, the stripping, the symbols folder and the version
  code in its paragraph on `build_apk.sh`, and no longer lists the version code among what is not automatic yet.

Checked on the Linux test computer with `release_apk_check.sh`, from an export of the tree with the change, in a
scratch HOME. The trial build with `--build` made an APK of 6 577 297 bytes, against 28.2 MB before, not debuggable
and with version code 1, since the export has no git; its libraries kept their symbol tables (`libgateway.so`
10 608 400 bytes), and their copies as built lay in `soundcardlab.symbols/`. `--release` refused to run in that export
without `--version-code`, and `--release --debuggable` refused too. `--release --version-code 1234` made an APK of
6 159 505 bytes, not debuggable, with version code 1234, its four libraries without a symbol table or a debug section
(`libgateway.so` 9 214 432 bytes). In a repository made of the export, a trial build took its version code from git.
A release on a computer without the debug keystore stopped with its message and made no key. BUILDING.md's install
step also says what a lower version code does: an export takes code 1 unless `--version-code` gives the commit count,
`INSTALL_FAILED_VERSION_DOWNGRADE` follows over a higher one, and `adb install -r -d` replaces it for a debuggable
build, while otherwise the app has to be uninstalled.
