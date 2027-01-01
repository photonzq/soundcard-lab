# GitHub's hosted runners, public and private: the facts behind plan Section 184

Read on 1 January 2027 from GitHub's documentation (docs.github.com, whose texts are under CC BY 4.0), the runner
images' published lists of their software (github.com/actions/runner-images, MIT), the repositories of the actions
named, the GitHub changelog and Microsoft Learn. The versions are those of the images deployed then; the "Set up job"
step of a run's log names the image that ran it. Three facts were read again at their raw sources on the same day: the
Ubuntu 24.04 list (GCC, CMake, Ninja, the NDKs and their variables), the Windows 2025 list (Visual Studio, CMake, the
Visual C++ runtime) and the sentence on the cost for public repositories.

## Cost, size and limits

- "Use of the standard GitHub-hosted runners is free and unlimited on public repositories."
  https://docs.github.com/en/actions/reference/runners/github-hosted-runners (the table's source in the docs'
  repository: `data/reusables/actions/supported-github-runners.md`). Larger runners are billed for public repositories
  too (https://docs.github.com/en/billing/concepts/product-billing/github-actions).
- For public repositories, every standard label has 4 processors, 16 GB of memory and a 14 GB SSD: Linux x64
  (`ubuntu-latest`, `ubuntu-24.04`, `ubuntu-22.04`, `ubuntu-26.04`), Windows x64 (`windows-latest`, `windows-2025`,
  `windows-2025-vs2026`, `windows-2022`), Linux arm64 (`ubuntu-24.04-arm`, `ubuntu-22.04-arm`, `ubuntu-26.04-arm`),
  Windows arm64 (`windows-11-arm`, `windows-11-vs2026-arm`). Private repositories get 2 processors and 8 GB.
- A job runs for up to 6 hours, a workflow run for up to 35 days; a free account runs up to 20 jobs at once; the default
  `timeout-minutes` is 360. https://docs.github.com/en/actions/reference/limits

## Windows

- `windows-latest`, `windows-2025` (and `windows-2025-vs2026`, whose label is being deprecated from 1 December 2026):
  Windows Server 2025 with "Visual Studio Enterprise 2026 | 18.13.12503.80", image 20261213.340.1; CMake 4.5.0, Ninja
  1.13.2, LLVM 20.1.8, Node.js 22.24.0 (24.24.0 cached), Python 3.12.10, JDK 17 as the default, Git 2.56.1, GitHub CLI
  2.107.0; the Visual C++ 2022 runtime 14.52.37029; the Windows SDK 10.0.26100.0.
  https://github.com/actions/runner-images/blob/main/images/windows/Windows2025-VS2026-Readme.md
- The move of `windows-latest` and `windows-2025` to Visual Studio 2026 ran from 8 to 15 June 2026; Visual Studio 2022
  stays on `windows-2022` (17.14.37930.15). https://github.com/actions/runner-images/issues/14017 and
  https://github.com/actions/runner-images/issues/15373
- The compiler's version is not in the list. Microsoft: "Starting with Visual Studio 2026, MSVC versioning is decoupled
  from Visual Studio versioning"; its table maps MSVC Build Tools 14.52 to `_MSC_VER` 1952, the compiler 19.52.
  https://learn.microsoft.com/en-us/cpp/overview/compiler-versions
- The Actions workspace's `D:` drive is being formatted with ReFS instead of NTFS from 30 November 2026.
  https://github.com/actions/runner-images/issues/15315

## Ubuntu

- `ubuntu-latest` is Ubuntu 26.04 since the move of 19 October to 19 November 2026 (GCC 13.4, 14.3 and 15.2; CMake
  4.5.2; JDK 25 by default, 17 present); the way back is the label `ubuntu-24.04`.
  https://github.com/actions/runner-images/issues/14748
- `ubuntu-24.04`, image 20261129.29.1: "GNU C++: 12.4.0, 13.3.0, 14.2.0" (the packages `gcc` and `g++` at
  13.2.0-7ubuntu1, so GCC 13 by default), Clang 16.0.6, 17.0.6 and 18.1.3, "CMake 3.31.6" (held there "to avoid CMake
  4.0 compatibility issues", in `images/ubuntu/toolsets/toolset-2404.json`), Ninja 1.13.2, Node.js 22.23.5 (22.23.5,
  24.22.3 and 26.13.1 cached), Python 3.12.3, Google Chrome, ChromeDriver and Microsoft Edge 158, Firefox 161, JDK 8,
  11, 17 (the default), 21 and 25, Git 2.56.1, GitHub CLI 2.106.0.
  https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md
- Android on `ubuntu-24.04`: the command-line tools 12.0; the build tools 34.0.0 to 37.0.0, among them 36.0.0 and
  36.1.0; the platforms `android-36` (revision 2), `android-36.1` and `android-37`; the NDKs "27.3.13750724 (default)",
  29.0.14206865 and 30.0.16248370; `ANDROID_HOME` and `ANDROID_SDK_ROOT` `/usr/local/lib/android/sdk`;
  `ANDROID_NDK`, `ANDROID_NDK_HOME` and `ANDROID_NDK_ROOT` the NDK 27's folder; `ANDROID_NDK_LATEST_HOME` the NDK 30's.
  From 1 October 2026 the set is NDK 27, 29 and 30, NDK 27 staying the default; another NDK installs in a job with
  `sdkmanager --install "ndk;<version>"` in about a minute, and the SDK's folder is writable by the job.
  https://github.com/actions/runner-images/issues/14745 and
  https://github.com/actions/runner-images/blob/main/images/ubuntu/scripts/build/install-android-sdk.sh
- The Linux runners run with passwordless `sudo` (the runners' page above).
- Ubuntu 22.04 and 22.04 on arm64 began their deprecation on 17 September 2026 and are retired on 17 April 2027; the
  images' README supports the latest two versions of each system. https://github.com/actions/runner-images/issues/14254

## ARM

- Linux arm64 runners: free in public repositories from 16 January 2025 (preview); Windows arm64 from 14 April 2025
  (preview); both generally available from 7 August 2025, "The standard runners are 4vCPU".
  https://github.blog/changelog/2025-08-07-arm64-hosted-runners-for-public-repositories-are-now-generally-available/
- GitHub maintains the arm64 images itself since May 2026. https://github.com/actions/runner-images/issues/14100
- `ubuntu-24.04-arm`, image 20261213.212.1: GCC 12.4.0, 13.3.0 and 14.2.0, Clang 16 to 18, CMake 3.31.6, Ninja 1.13.2;
  no Android section. https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Arm64-Readme.md
- `windows-11-arm`: Visual Studio Enterprise 2026 18.13.12503.80, CMake 4.5.1, Ninja 1.13.2, LLVM 22.1.8, Node.js
  24.24.0, Python 3.13.17.
  https://github.com/actions/runner-images/blob/main/images/windows/Windows11-VS2026-Arm64-Readme.md

## No audio device

- Neither the Ubuntu 24.04 list nor the Windows 2025 list names any audio software or device, and GitHub's runner pages
  mention hardware only for the Android emulator's acceleration.
- Ubuntu: the images' maintainers answered on 3 February 2026 that the Azure Ubuntu virtual machines have no ALSA
  support in their kernel and that no kernel rebuilds are planned, recommending self-hosted runners for ALSA.
  https://github.com/actions/runner-images/issues/13610 (and the closed pull request 13614). In 2023 `modprobe
  snd-dummy` found no such module in the Azure kernel (issue 8295).
- Windows: "We do not pre-install any virtual hardware since it can affect end-users" (a maintainer, January 2023).
  https://github.com/actions/runner-images/issues/6983. The Windows Audio service is of the startup type Manual in
  Windows Server; whether the current `windows-2025` runner has an audio endpoint was not read.

## Caches and artifacts

- Up to 10 GB of caches per repository by default; an entry not used for 7 days is removed, and the oldest go first
  when the limit is reached. https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching
- `actions/cache` (v6.1.0 and v5.1.0 of 26 June 2026): a pull request from a fork can restore caches but may not save
  new ones; the cache of the default branch is available to other branches. https://github.com/actions/cache
- Artifacts and logs are kept 90 days by default; a public repository can set 1 to 90 days. `actions/upload-artifact`
  is at v7. https://github.com/actions/upload-artifact

## The checkout and the commit count

- `actions/checkout` is at version 7 (7.0.0 of 18 June 2026). `fetch-depth` defaults to 1; "0 indicates all history
  for all branches and tags". `filter` (from version 4.1.0) makes a partial clone, for example `blob:none`, which still
  fetches every commit and tree, so that `git rev-list --count HEAD` stays right with `fetch-depth: 0`; a filter alone
  leaves the depth at 1. https://github.com/actions/checkout and its pull requests 1396 and 1505
- On a `pull_request` event the commit checked out is the merge commit GitHub makes for the pull request
  (`refs/pull/<number>/merge`).
  https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows

## Releases

- `contents: write` lets a workflow's token make a release; a repository in a personal account gives the token read
  access to its contents by default. https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
  (section `permissions`)
- The GitHub CLI is installed on every hosted runner and needs `GH_TOKEN` in the step; `gh release create <tag>
  <files>` makes a release with its files. https://cli.github.com/manual/gh_release_create
- A release takes up to 1000 files, each under 2 GiB.
  https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases
- GitHub's own `actions/create-release` is archived. https://github.com/actions/create-release

## Self-hosted runners

- "We recommend that you only use self-hosted runners with private repositories. This is because forks of your public
  repository can potentially run dangerous code on your self-hosted runner machine by creating a pull request that
  executes the code in a workflow."
  https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners
- The repository's setting "Approval for running fork pull request workflows from contributors" offers approval for
  first-time contributors new to GitHub, for first-time contributors (the default), or for all outside contributors;
  `pull_request_target` workflows always run. GitHub Docs, "Managing GitHub Actions settings for a repository",
  "Controlling changes from forks to workflows in public repositories".

## Not read

- The compiler's exact version on `windows-2025` (the signs point to 19.52).
- Whether a public repository's artifacts count against the account's storage.
- The audio service's state and audio endpoints on a running `windows-2025`, and sound support in the AWS kernel that
  the Ubuntu list also names.

## Running the workflows (read on 1 January 2027, for plan 184.8)

- "Manually running a workflow",
  https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow:
  the workflow must use `workflow_dispatch` and "must be in the default branch"; "Write access to the repository is
  required to perform these steps." Steps: Actions; the workflow in the left sidebar; Run workflow, above the list of
  runs; the branch; the inputs; Run workflow. The CLI: `gh workflow run WORKFLOW -f name=value`, `gh run watch`.
- "Using secrets in GitHub Actions", "Creating secrets for a repository",
  https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets: Settings; Secrets
  and variables, then Actions; the tab Secrets; New repository secret; the name and the value; Add secret. Secrets
  larger than 48 KB need the workaround the page describes. The CLI: `gh secret set NAME`.
- "Downloading workflow artifacts",
  https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts: Actions; the workflow;
  the run; the artifact in the section Artifacts; read access suffices; logs and artifacts are kept 90 days by
  default. The CLI: `gh run download RUN_ID [-n NAME]`.
- "Managing GitHub Actions settings for a repository" (the page above): Settings, Actions, General, with the sections
  "Actions permissions" and "Workflow permissions"; "By default, when you create a new repository in your personal
  account, `GITHUB_TOKEN` only has read access for the `contents` and `packages` scopes"; anyone with write access can
  change the token's permissions by editing the `permissions` key in the workflow file.
- "Managing releases in a repository",
  https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository: Releases;
  the pencil icon beside a release to edit it; Publish release to publicize it, Save draft to keep it a draft.

## A private repository on GitHub Free (read on 1 January 2027, for plan 184.8)

- "GitHub Actions billing", https://docs.github.com/en/billing/concepts/product-billing/github-actions: GitHub Free
  includes 12 USD of compute a month, "expressed as a monetary amount, not a fixed number of minutes", 500 MB of
  artifact storage shared with GitHub Packages, and 10 GB of cache per repository; "The included amount resets at the
  start of each billing cycle"; "Usage is charged to the repository owner, not the person who triggered the workflow
  runs"; "If your account does not have a valid payment method on file, usage is blocked once you consume the
  included compute usage"; with one, further use is billed and may be limited by budgets; emails at 90 % and 100 %.
  The standard runners are free in public repositories.
- "Actions runner pricing", https://docs.github.com/en/billing/reference/actions-runner-pricing: per minute, Linux
  1-core x64 0.002 USD, Linux 2-core x64 0.006, Linux 2-core arm64 0.005, Windows 2-core x64 0.010, Windows 2-core
  arm64 0.010, macOS 0.062; "GitHub rounds the minutes and partial minutes each job uses up to the nearest whole
  minute"; larger runners are for organizations on the Team or Enterprise Cloud plans only. Storage beyond the
  allowance: 0.25 USD a GB-month for artifacts and Packages, 0.07 for caches.
- "GitHub-hosted runners reference" (the runners' page above): in private repositories the standard labels get
  2 processors, 8 GB of memory and a 14 GB SSD, `ubuntu-24.04-arm` and `windows-11-arm` included; `ubuntu-slim` gets 1
  processor and 5 GB. They draw from the account's included compute, then are charged at the rates above.
- No change of these rates with a date in 2026 or 2027 is stated on the three pages.
