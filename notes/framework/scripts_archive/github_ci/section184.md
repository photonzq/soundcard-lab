## 184. GitHub's hosted runners can build and check the program with the scripts as they stand; workflow files, a few pinned tools and the user's choices are missing

The user asked how far the program is from using GitHub's CI, given that its builds are already automated. Section
38.11 answered this once for the two computer packages ("What a build on GitHub still needs"). Since then the Android
build (Sections 159 and 178), the build number from the commit history (38.12), the pages' minified scripts (43.5 and
43.6), ASIO in the Windows package (110) and the build with LLVM have been added, and the engine's diagnostics have
grown. This section reads the scripts as they stand (184.1) against what GitHub's hosted runners offer (184.2), lists
what is missing (184.3, Table 420) and what CI can and cannot check (184.4, Table 421), sets out five ways (184.5,
Figures 542 to 546), and gives the choices for the user (184.6). Nothing was built or run on GitHub for it: the
runners' facts are from GitHub's documentation and the runner images' published lists of their software, read on
1 January 2027, and the repository's from its scripts.

### 184.1 The scripts already build, check and package without a person

- *A development build with its checks.* `build.ps1 -RunChecks` on Windows and `./build.sh --run-checks` on Linux
  configure and build the engine and the gateway with their release presets, start each program with `--help` (no
  audio device is opened), write `build-info.txt` into each build folder, run the checks that need no sound card, and
  exit with 1 on a failed build or check (`BUILDING.md`, "Notes for a build server"). `build.ps1` finds Visual Studio's
  C++ tools itself through vswhere, so a plain PowerShell runs it.
- *The libraries.* `packaging/build_deps_windows.cmd` and `packaging/build_deps_linux.sh` download the source releases
  of zlib, HDF5, FFTW and zlib-ng, check each one's SHA-256, and build them into `soundcard-deps/install` in the home
  folder. The folder depends only on the versions in those scripts, so it can be kept between runs under a key made
  from them (`BUILDING.md`, "Notes for a build server"). Both scripts already give FFTW's CMake build the policy
  minimum that CMake 4 asks for (`CMAKE_POLICY_VERSION_MINIMUM=3.5`).
- *The packages.* `packaging/build_package_windows.cmd` and `packaging/build_package_linux.sh` build a package from
  nothing: the libraries when they are missing, a build folder from another copy of the sources afresh (Section 38.11),
  and esbuild, which minifies the pages' scripts, downloaded once from the npm registry and checked against its SHA-512.
  The Windows package builds with ASIO from the ASIO SDK's files that the repository holds
  (`engine/third_party/asiosdk`, Section 110), so no file from outside the repository is needed for it.
- *The Android app.* `packaging/build_deps_android.sh` cross-builds HDF5 once, and `android/build_apk.sh --build
  --release` builds the programs, the libraries and the APK. They need the Android SDK's command-line tools, the
  platform `android-36`, the build tools 36.x, the NDK, which they take from `ANDROID_NDK_HOME` or else the newest under
  the SDK, a JDK 17, and the signing key: `--release` refuses to make a new one ("a release takes the existing key").
- *The version.* A package is numbered by the count of commits in its history (`git rev-list --count HEAD`, Section
  38.12), 2053 on main at 39279004, so a build needs the whole history of commits, or the count given as
  `SCM_BUILD_NUMBER` together with `SCM_COMMIT`.
- *The presets.* The three `CMakePresets.json` (the root's, the engine's and the gateway's) use the presets' schema
  version 6, which CMake 3.25 and later read.

The repository has no workflow yet: GitHub's API lists no workflow and no release for it, and gives its size as
315 680 kilobytes.

### 184.2 What GitHub's hosted runners offer

Each fact below is listed with its source, and with the further details that this section does not use, in
`research_records/github_ci/runner_facts.md`.

- *Cost and size.* "Use of the standard GitHub-hosted runners is free and unlimited on public repositories" (GitHub
  Docs, "GitHub-hosted runners", https://docs.github.com/en/actions/reference/runners/github-hosted-runners). For a
  public repository the standard runners have 4 processors, 16 GB of memory and a 14 GB SSD, on x64 and on arm64, with
  Linux or Windows. A job may run for up to 6 hours (GitHub Docs, "Actions limits",
  https://docs.github.com/en/actions/reference/limits).
- *Windows.* `windows-latest` and `windows-2025` are Windows Server 2025 with Visual Studio Enterprise 2026
  18.13.12503.80, CMake 4.5.0, Ninja 1.13.2, Node.js 22 (24 cached) and Python 3.12 (the runner images' list for the
  image of 13 December 2026, `images/windows/Windows2025-VS2026-Readme.md` in
  https://github.com/actions/runner-images). The list does not name the compiler's version. Microsoft's table maps MSVC
  Build Tools 14.52 to the compiler 19.52 (https://learn.microsoft.com/en-us/cpp/overview/compiler-versions), and the
  image carries the Visual C++ runtime 14.52.37029; the laptop's development build records
  `Microsoft (R) C/C++ Optimizing Compiler Version 19.52.37029` with CMake 4.3.1 of Visual Studio in its
  `build-info.txt`. So the runner most likely compiles with the laptop's compiler, which its first run's
  `build-info.txt` will show.
- *Ubuntu.* `ubuntu-latest` has moved to Ubuntu 26.04, with GCC 15 as its newest and CMake 4.5 (runner-images
  issue 14748, https://github.com/actions/runner-images/issues/14748). `ubuntu-24.04` stays, with GCC 12.4, 13.3 and
  14.2 (the system's `gcc` is 13, as on the Linux test computer), Clang 16 to 18, CMake 3.31.6, Ninja 1.13.2, Node.js
  22 (24 cached), Python 3.12, Google Chrome and Microsoft Edge 158, and a JDK 17 as the default
  (`images/ubuntu/Ubuntu2404-Readme.md`, image of 29 November 2026). Ubuntu 22.04 is being retired, on 17 April 2027
  (runner-images issue 14254, https://github.com/actions/runner-images/issues/14254).
- *Android on Ubuntu 24.04.* The image holds the SDK's command-line tools, the build tools 36.0.0 and 36.1.0, the
  platform `android-36`, and the NDKs 27.3.13750724, 29.0.14206865 and 30.0.16248370, the one the program's build
  takes. `ANDROID_NDK_HOME` points to NDK 27, the image's default, and `ANDROID_NDK_LATEST_HOME` to NDK 30
  (`Ubuntu2404-Readme.md`, "Android"; runner-images issue 14745).
- *ARM.* `ubuntu-24.04-arm` and `windows-11-arm` are free for public repositories and have been generally available
  since 7 August 2025 (GitHub changelog, "Arm64 hosted runners for public repositories are now generally available",
  https://github.blog/changelog/2025-08-07-arm64-hosted-runners-for-public-repositories-are-now-generally-available/).
  `ubuntu-24.04-arm` has GCC 13.3 and CMake 3.31.6, and no Android SDK (`Ubuntu2404-Arm64-Readme.md`).
- *No audio device.* No runner image lists one. For the Ubuntu runners the images' maintainers answered that the Azure
  virtual machines' kernel has no ALSA support and that there are no plans to change that (runner-images issue 13610,
  https://github.com/actions/runner-images/issues/13610), and for the Windows runners that no virtual hardware is
  installed (issue 6983, https://github.com/actions/runner-images/issues/6983).
- *Caches and artifacts.* A repository keeps up to 10 GB of caches, and an entry not used for 7 days is removed; a pull
  request from a fork can restore caches but not save new ones (GitHub Docs, "Dependency caching";
  https://github.com/actions/cache). Artifacts and logs are kept for 90 days by default, between 1 and 90 days for a
  public repository (https://github.com/actions/upload-artifact).
- *The history.* `actions/checkout`, now at version 7, fetches one commit unless `fetch-depth: 0` asks for the whole
  history; `filter: blob:none` leaves the files of older commits out but keeps every commit, so that the count of
  commits stays right. On a pull request it checks out a merge commit that GitHub makes, whose count is not the count
  of a commit on main (https://github.com/actions/checkout; GitHub Docs, "Events that trigger workflows",
  `pull_request`).
- *Releases.* A job that makes a release needs `permissions: contents: write`, since the token of a repository in a
  personal account may only read its contents by default. The GitHub CLI is installed on every hosted runner, and
  `gh release create <tag> <files>` makes the release with its files, each under 2 GiB (GitHub Docs, "Workflow
  syntax", `permissions`, and "About releases"; https://cli.github.com/manual/gh_release_create).
- *Self-hosted runners.* GitHub advises against them for public repositories: "We recommend that you only use
  self-hosted runners with private repositories" (GitHub Docs, "Adding self-hosted runners",
  https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners), because a pull request
  from a fork can run its own code in a workflow there. By default workflows from first-time contributors wait for
  approval, while `pull_request_target` workflows always run (GitHub Docs, "Managing GitHub Actions settings for a
  repository", "Controlling changes from forks to workflows in public repositories").

### 184.3 What is missing

Table 420 sets each piece of the builds against the runners. Most of it is in the runner images already or is a line
of a workflow; two changes touch the repository's scripts, and three need the user's choice (184.6).

*Table 420. Each piece of the builds and checks on GitHub's hosted runners: where it stands, and what a workflow or the
repository's scripts would need for it.*

| Piece | Where it stands | What it needs |
|---|---|---|
| The workflow files | None (`.github/workflows/` does not exist) | One file per group of jobs, as the ways of 184.5 choose |
| The commit history for the build number | A checkout fetches one commit by default, and the count would be 1 | `fetch-depth: 0` in `actions/checkout`, with `filter: blob:none` to keep it small; packages numbered only from main or a tag, since a pull request's merge commit has another count |
| The Windows compiler | `windows-2025`: Visual Studio 2026 18.13 and, most likely, the laptop's compiler 19.52.37029; CMake 4.5.0 | Nothing; the first run's `build-info.txt` confirms the compiler |
| The Linux system | `ubuntu-latest` is Ubuntu 26.04 with GCC 15; `ubuntu-24.04` has the test computer's GCC 13.3 and CMake 3.31.6 | `runs-on: ubuntu-24.04`, and the development packages the build needs from apt (`libasound2-dev`, `libavahi-client-dev`) |
| Node.js 24 for the page checks | Node.js 22 by default, 24 cached, on both systems | `actions/setup-node` with version 24 |
| The Python checks' packages | Python 3.12; NumPy, SciPy, aiohttp and psutil not listed | `pip install` in the job |
| A browser for the render checks | Chrome and Edge 158 on `ubuntu-24.04` | Nothing |
| The libraries (zlib, HDF5, FFTW, zlib-ng) | Built by `build_deps_*` from checked downloads; some 15 minutes on Windows the first time, most of it HDF5 (Section 38.11) | A cache keyed by the library script's hash, one per system |
| The Android SDK, NDK and JDK | NDK 30.0.16248370, the build tools 36, `android-36` and JDK 17 installed; `ANDROID_NDK_HOME` points to NDK 27 | `ANDROID_NDK_HOME` set to the NDK 30 folder by its full path; the phone's HDF5 cached |
| The APK's signing key | On the Linux test computer only; `--release` refuses a new one | The user's choice C4 |
| Six engine check programs | Built by the target `diagnostics`, run by neither script (Table 421) | Both scripts' lists (C6) |
| The Python checks without the engine | Run by hand only | A step in the Linux job |
| The package checks | Need an audio device for the launcher's starts; no hosted runner has one | An option that checks the archive alone (C5) |
| The live checks | Need the sound card and its cable | A manual step, or way (e) against GitHub's advice |
| Releases | None yet | `permissions: contents: write` in the release job, and `gh release create` |
| ARM Linux | Built and inspected statically only (Section 158.10) | A job on `ubuntu-24.04-arm` (way (d)) |
| Code signing of the Windows programs | Unsigned (Section 38.7, item 3) | A certificate; not needed for CI |

### 184.4 What CI can check, and what needs the sound card or the phone

Table 421 sorts the checks by what they need. The checks that need no sound card are most of them, and a hosted runner
can run every one of those; what it cannot run is the live checks, the package checks' starts of the launcher, and the
Android check programs, which run on a phone from adb's shell.

*Table 421. The program's checks by kind: how many there are, what they need beyond the build, whether `build.ps1
-RunChecks` and `./build.sh --run-checks` run them today, and what a hosted runner can run.*

| Kind | How many | What they need | Run by the scripts today | On a hosted runner |
|---|---|---|---|---|
| The engine's diagnostics (`engine/diagnostics`) | 17 check programs | Nothing beyond the build: each of the six named here links only `engine_core`, the signal processing without an audio layer | 11: `simd_checks`, `fra_periodic_checks`, `fra_snr_checks`, `spectrum_extras_checks`, `correlation_checks` and `triggered_average_checks` are built by the target `diagnostics` but are in neither script's list | All 17, once the six join both lists |
| The gateway's check programs (`gateway/checks`) | 46 | The source folder's reference data (`GATEWAY_SOURCE_DIR`) | All | All |
| The page checks (`frontend/checks/*_check.js`) | 36 | Node.js; the checks are run with Node.js 24 | All, where Node.js is found | All, with Node.js set up in the job |
| The Python checks without the engine | 8, and `layout_check.py` against `layout_dump` | Python with NumPy, SciPy, aiohttp and psutil; the three render checks among them a headless Chrome or Edge | None | All, with the packages installed in the job |
| The package checks (`packaging/package_check_*.py`) | 2 | An audio device for the launcher's starts; their first part (the archive's layout, the licences, the version, the libraries each program needs, the FFT library's exports) needs none | None; a step of its own after a package build | The first part, after an option that leaves the launcher's starts out |
| The live checks (`gateway/tools/live_suite.py` and the render checks that start the engine) | 19 in the suite's list, and others | A sound card, most of them a cable from the output to the inputs | None | None; on the Linux test computer as a self-hosted runner (way (e)) |
| The Android check programs (`build_android.sh --checks`) | The engine's and the gateway's, built for the phone | A phone, from adb's shell | None | None |
| The notes' checks | `plan_numbers_check.py`, `manual_check.py` | Python; pandoc and pandoc-crossref for the manual | None | Both, if wanted |

### 184.5 Five ways, from checks on every push to the live checks on the test computer

- *Way (a), every push built and checked on both systems* (Figure 542). A Windows job runs `build.ps1 -RunChecks` and
  a Linux job `./build.sh --run-checks`, each keeping its libraries' folder between runs under a key made from the
  library script and keeping `build-info.txt` and the checks' output. A failed build or check marks the commit. It needs
  one workflow file and the six missing check programs in both scripts' lists; the Python checks without the engine are
  a step more in the Linux job. The first run of each job builds the libraries, later runs take them from the cache.
  How long a job takes on a runner was not measured; on the Linux test computer, with 4 processors like a runner, the
  chain with LLVM, the libraries included, took 11 minutes (`BUILDING.md`, "A build with LLVM").
- *Way (b), the packages on each version tag* (Figure 543). On a pushed tag, the Windows job runs
  `packaging\build_package_windows.cmd` and the Linux job `packaging/build_package_linux.sh`; the archives' layout,
  licences and version are checked without starting the launcher, and both archives are attached to a release. The
  debug files stay with the run, not in the release (Section 43.3 keeps them beside each release that is handed out).
  Built on a runner, the Windows PDB files name the runner's folders, not the user's (`BUILDING.md`, "Keep in mind").
- *Way (c), the Android APK* (Figure 544). A Linux job on `ubuntu-24.04` points `ANDROID_NDK_HOME` at the NDK 30 that
  the image holds, builds HDF5 for the phone once and keeps it between runs, and runs
  `android/build_apk.sh --build --release`. The APK installs over the app on the phone only when it is signed with the
  same key as the installed one (`BUILDING.md`, "Setting up the build computer, once", step 4), so the job needs the
  user's key as a repository secret; an APK signed with a key made in the job serves a fresh installation only.
- *Way (d), an ARM Linux job* (Figure 545). The Linux build and its checks run on `ubuntu-24.04-arm`. Section 158.10
  took FFTW's NEON patch "to be inspected statically now and tested when a board is at hand", and Section 182's NEON
  kind of the cross-spectrum's accumulation has been built for the phone but never run; on an ARM runner both run, with
  `simd_checks` comparing every kind with the plain loop bit for bit. It checks Linux on ARM, with glibc and GCC, not
  the phone's Android build.
- *Way (e), the live checks on the Linux test computer* (Figure 546). The test computer, with the E2x2 and its cable,
  is registered as a self-hosted runner, and a workflow started by hand runs `gateway/tools/live_suite.py` there. It is
  the only way in which the live checks run from GitHub. GitHub advises against a self-hosted runner on a public
  repository (184.2): the workflow would have to be started by hand only, never by a pull request, and the computer
  would run whatever the repository's main holds.

![Figure 542](figures/framework_ci_checks.png)

*Figure 542. Way (a): every push to main built and checked on Windows and on Linux by the scripts as they stand, each
system's libraries kept between runs; a failed build or check marks the commit, and the checks that need a sound card
stay a manual step. Drawing: `scripts_archive/github_ci/fig_ci_designs.py`.*

![Figure 543](figures/framework_ci_packages.png)

*Figure 543. Way (b): on each version tag both package scripts build from nothing, the archives' layout, licences and
version are checked without starting the launcher, and both archives are attached to a release. Drawing:
`scripts_archive/github_ci/fig_ci_designs.py`.*

![Figure 544](figures/framework_ci_android.png)

*Figure 544. Way (c): the APK built by `android/build_apk.sh` in a Linux job with the NDK, the SDK's packages and the
JDK of the runner image; it updates the installed app only when signed with the user's key, kept as a repository
secret. Drawing: `scripts_archive/github_ci/fig_ci_designs.py`.*

![Figure 545](figures/framework_ci_arm.png)

*Figure 545. Way (d): the Linux build and its checks on an ARM runner, where the NEON kinds and FFTW's NEON code run;
it checks Linux on ARM, not the phone's Android build. Drawing: `scripts_archive/github_ci/fig_ci_designs.py`.*

![Figure 546](figures/framework_ci_selfhosted.png)

*Figure 546. Way (e): the live checks on the Linux test computer, registered as a self-hosted runner and started by
hand; on a public repository no code from others may reach it. Drawing:
`scripts_archive/github_ci/fig_ci_designs.py`.*

### 184.6 How far it is, and the choices for the user

The program is close to CI. The builds, the libraries, the packages and the APK already run from one command each and
stop with an exit code when a step fails, and the runners hold the compilers, CMake, Ninja, the browsers, the Android
SDK with the program's NDK, and the JDK that the scripts take. What is missing is the workflow files with a handful of
settings in them (the whole history, the Ubuntu release, the NDK's folder, Node.js 24, the Python packages, the
caches), two small changes in the scripts (the six check programs in both lists, and the package checks without the
launcher's starts), and the choices below. None of it has run on GitHub yet, so the first run of each job is its real
check.

- **C1, which ways.** (a) alone; (a) and (b); (a), (b) and (d); any of these with (c); (e) on its own terms. The
  recommendation is (a), (b) and (d): they need no secret and no computer of the user's, and (d) tests on ARM what
  Sections 158.10 and 182 left untested.
- **C2, when the jobs run.** Every push to main, pull requests too, or only on request; the packages on a tag such as
  `v2053`, or on request. A pull request's jobs check its merge commit, whose count is not main's, so it would number
  no package. The recommendation is (a) and (d) on every push to main and on request, and (b) on a tag and on request.
- **C3, the Linux system for the packages.** Ubuntu 24.04, with glibc 2.39 and GCC 13 as on the Linux test computer;
  Ubuntu 22.04, with the older glibc 2.35 that more systems have, is retired from the runners on 17 April 2027, so an
  older glibc would need a build in a container of an older system. The recommendation is 24.04.
- **C4, the Android signing key** (way (c) only): the user's key as a repository secret, so that the APK updates the
  installed app; a key made in each run, for APKs that serve a fresh installation only; or no APK on GitHub.
- **C5, the package checks:** an option `--no-launcher` in both package checks, which checks the archive and stops
  before the launcher's starts, run in way (b); or the package checks left to the computers with a sound card.
- **C6, the six check programs** (`simd_checks` and the five others of Table 421) added to both scripts' lists; they
  need nothing but the build, and the recommendation is to add them whichever ways are chosen.
