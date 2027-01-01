### 184.7 The workflows as drafted: packages for distribution first, both started by hand

The user chose the aim and two of the choices of 184.6. GitHub's CI is to serve distribution first and the checks
second, so that a check left out because a runner lacks what it needs, such as a Python check, is acceptable. Both
workflows start only by hand (C2), and the Linux packages build on Ubuntu 24.04 (C3). Two files in
`.github/workflows/` follow; nothing has run on GitHub yet.

**`packages.yml`, the packages.** Started from the repository's Actions page, it builds the three files that are handed
out, each with the repository's own script:

- *Windows* (`windows-2025`): `packaging\build_package_windows.cmd`, which builds the static libraries first when
  they are missing, and keeps `soundcardlab-<version>-windows-x64.zip` with the run.
- *Linux* (`ubuntu-24.04`): the development files of ALSA and Avahi from apt, then `packaging/build_package_linux.sh`,
  keeping `soundcardlab-<version>-linux-x86_64.tar.gz`. The input `linux_arm64` adds the same job on
  `ubuntu-24.04-arm`, which builds the package for 64-bit ARM for the first time; its failure stops nothing else.
- *Android* (`ubuntu-24.04`): `ANDROID_NDK_HOME` set to the image's NDK 30.0.16248370, which the build takes (the
  image's default is NDK 27), and installed with `sdkmanager` if a later image lacks it; HDF5 for the phone built when
  its cache has none; then `android/build_apk.sh --build --release`, signed with the keystore that the repository's
  secret `ANDROID_KEYSTORE_B64` holds, base64-encoded. The APK is named as the packages are,
  `soundcardlab-<number>-<commit>-android-arm64.apk`, and the libraries' symbols stay with the run. Without the secret
  the job builds no APK and says so, naming the secret and where to add it: an APK signed with another key does not
  install over the app (`BUILDING.md`, step 4 of setting up the build computer). The keystore is decoded into the
  runner's temporary folder and removed at the job's end.
- *The release.* With the input `tag` given, a last job waits for the three, takes their files and publishes them
  with `gh release create` as a release of the commit built, as a draft unless the input `draft` is unticked, so that
  the user releases it on GitHub's page. It refuses a tag that exists already. Without a tag the files stay with the
  run as its artifacts, for 90 days. Only this job may write the repository's contents; the others may only read them.

The checkout fetches the whole history of commits (`fetch-depth: 0`) without the files of older commits
(`filter: blob:none`), so that the build number, the count of commits (Section 38.12), is main's. The static libraries
and esbuild are kept between runs in caches keyed by the scripts that make them: for Windows
`build_deps_windows.cmd`, `scrub_build_settings.cmake`, `fftw_version.cmake` and `minify_web.cmake`; for Linux
`build_deps_linux.sh` with the same and `fftw_neon.cmake`; for Android `build_deps_android.sh`,
`scrub_build_settings.cmake` and `minify_web.cmake` with the NDK's version. A run of the same workflow on the same
branch waits for the one before it to end.

**`checks.yml`, the checks.** Also started by hand, it runs `build.ps1 -RunChecks` on `windows-2025` and
`./build.sh --run-checks` on `ubuntu-24.04`, with Node.js 24 set up for the page checks and the static libraries from
the packages' caches, whose keys it shares; where a cache has none, it builds them first. The input `linux_arm64` adds
the Linux job on `ubuntu-24.04-arm`, where the NEON kinds of Section 182 and FFTW's NEON code of Section 158.10 run.
Each job keeps the two `build-info.txt` files with the run, and a new run cancels one still running on the same
branch. The Python checks, the package checks and the live checks are left out, as the user allowed, and the six check
programs of Table 421 stay outside the scripts' lists until C6 is decided.

**Checked before any run.** `scripts_archive/github_ci/lint_workflows.py` reads both files and checks that each parses,
starts by hand only, gives its token read access alone by default, names a runner, a time limit and a name for every
step, uses each action at the major version current on 1 January 2027 (`actions/checkout@v7`, `actions/cache@v6`,
`actions/upload-artifact@v7`, `actions/download-artifact@v8`, `actions/setup-node@v7`), passes inputs and the secret to
its scripts through the environment only, never pasted into a script's text, and names the shell of every script step
on Windows; and that in `packages.yml` the release job alone may write the contents and waits for every package job.
All its checks pass. The cache keys, folded over lines in the files, read as one string each, with the same keys in
both workflows.

**What the user does to use them.**

1. Push the two files to main: a workflow started by hand appears on the Actions page only once it is on the
   repository's default branch.
2. For an APK, add the secret `ANDROID_KEYSTORE_B64`: the keystore that signs the installed app, base64-encoded on one
   line, under the repository's Settings, Secrets and variables, Actions. On the Linux test computer the Android
   builds ran with the home folder `~/scm-work/android-port/app-home`, so the keystore is
   `~/scm-work/android-port/app-home/.android/debug.keystore` (`~/.android` holds only adb's keys there); its
   certificate's SHA-256, 03:75:6B:D4:...:2B:C6:C3, is that of the APK of build 2045. The choice C4 of 184.6 is whether to store it there at all; without it the packages still build.
3. Start Packages, with a tag such as `v2060` for a release or without one for a trial, and Checks when wanted.

The first run of each job is its real check; it builds the libraries, which later runs take from the caches.
