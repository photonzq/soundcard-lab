### 184.8 Running the workflows, and what GitHub Free allows on a private repository

**Current for now: as GitHub stated it on 1 January 2027.** The steps, settings, prices and allowances below are
those of GitHub's documentation read that day, and GitHub changes them; each is listed with its page in
`research_records/github_ci/runner_facts.md`, which should be read again before a number here is relied on. The job
times are estimates, scaled from builds on this project's own computers, until the workflows have run on GitHub; the
first runs replace them.

**Enabling and running the builds.** The workflows of 184.7 are on main, the repository's default branch, which a
workflow started by hand must be on, and whoever starts one needs write access to the repository (GitHub Docs,
"Manually running a workflow").

1. *Actions allowed.* Settings, Actions, General, "Actions permissions": the workflows take only GitHub's own actions
   (`actions/checkout`, `actions/cache`, `actions/upload-artifact`, `actions/download-artifact` and
   `actions/setup-node`), so nothing changes there unless the setting was restricted (GitHub Docs, "Managing GitHub
   Actions settings for a repository").
2. *Workflow permissions.* On the same page, the token of a repository in a personal account may by default only read
   the contents and packages. The release job asks for `contents: write` in its own `permissions` key, which anyone
   with write access may set in the workflow file. If the release step ever fails with a permission error, this
   setting goes to read and write.
3. *The APK's signing key,* for the APK only: the keystore of 184.7, step 2, base64-encoded on one line, as the
   repository secret `ANDROID_KEYSTORE_B64` (Settings, Secrets and variables, Actions, the tab Secrets, New repository
   secret, Add secret; GitHub Docs, "Using secrets in GitHub Actions", "Creating secrets for a repository"). The
   keystore's 2666 bytes make 3556 characters in base64, well under the 48 KB beyond which that page describes another
   way. Without the secret the Windows and Linux packages build, and the Android job says why it made no APK.
4. *A run.* Actions, the workflow in the left sidebar, Run workflow above the list of runs, the branch main, the
   inputs, then Run workflow. For a trial the tag stays empty; the first run also builds the libraries.
5. *The files.* The run's page lists them under Artifacts, each downloaded as a zip file that holds it; they are kept
   90 days (GitHub Docs, "Downloading workflow artifacts").
6. *A release.* The same with a new tag and draft ticked; then under Releases the draft is checked, opened with its
   pencil icon and published with Publish release (GitHub Docs, "Managing releases in a repository").
7. *A failed job.* Its log marks the failing step, and the run's page re-runs the failed jobs alone.

The GitHub CLI does the same from a console, where it is installed: `gh workflow run packages.yml -f tag= -f
draft=true -f linux_arm64=false`, then `gh run watch` and `gh run download`.

**A public repository.** As 184.2 says, the standard runners are free and unlimited there, with 4 processors and
16 GB of memory.

**A private repository on GitHub Free.** The runners remain available, but from a monthly allowance, and they are half
the size. Table 422 gives the allowance and the rates; the usage is charged to the repository's owner, whoever starts
the run (GitHub Docs, "GitHub Actions billing").

*Table 422. What GitHub Free gives a private repository for GitHub Actions, as GitHub's pages stated it on 1 January
2027 ("GitHub Actions billing", "Actions runner pricing", "GitHub-hosted runners reference").*

| Item | GitHub Free, private repository |
|---|---|
| Included compute | 12 USD a month, stated as money, not minutes; it resets at the start of each billing cycle |
| Artifact storage | 500 MB, shared with GitHub Packages |
| Cache storage | 10 GB per repository |
| When the compute is used up | Runs are blocked without a payment method on file; with one, further use is billed, within any budget set; GitHub writes at 90 % and 100 % of the allowance |
| Standard runners' size | 2 processors, 8 GB of memory and a 14 GB SSD (4, 16 GB and 14 GB on a public repository), the ARM labels included |
| Linux x64, 2 processors | 0.006 USD a minute, about 2000 minutes for 12 USD |
| Linux arm64, 2 processors | 0.005 USD a minute, about 2400 minutes |
| Windows x64 or arm64, 2 processors | 0.010 USD a minute, about 1200 minutes |
| macOS | 0.062 USD a minute, about 190 minutes |
| Rounding | Each job's time rounded up to a whole minute |
| Larger runners | Only for organizations on the Team or Enterprise Cloud plans |

The minutes in the table are the allowance divided by each rate; GitHub gives only the rates. Windows takes the
allowance about 1.7 times as fast as Linux.

**How many runs of the packages the allowance pays for.** The workflow's three jobs run side by side and are billed
apart, so a run costs each job's minutes times its rate, and the month's allowance $A$ pays for

$$
N = \frac{A}{r_\mathrm{W}\, t_\mathrm{W} + r_\mathrm{L}\, t_\mathrm{L} + r_\mathrm{L}\, t_\mathrm{A}}
\tag{586}
$$

runs, with $A = 12$ USD, $r_\mathrm{W} = 0.010$ USD a minute for the Windows job, $r_\mathrm{L} = 0.006$ USD a minute
for the Linux job and for the Android job, which also runs on Linux, and $t_\mathrm{W}$, $t_\mathrm{L}$ and
$t_\mathrm{A}$ the three jobs' minutes, each rounded up.

The job times are estimates. Measured on this project's computers, with the libraries built already, the Linux package
compiled in 1 min 59 s on the Linux test computer, which runs 4 threads (Section 38.11), the Windows package was built
in under 3 minutes on the laptop, which runs 8 (Section 38.13), and the Android programs, libraries and check programs
compiled in 3 min 11 s on the Linux test computer (Section 159.49). Assumed, not measured: a runner with 2 processors
compiles at about half the Linux test computer's speed and a quarter of the laptop's, and each job spends about
2 minutes more on the checkout, the packages from apt and the caches. That gives $t_\mathrm{W}$ = 10 to 15,
$t_\mathrm{L}$ = 5 to 7 and $t_\mathrm{A}$ = 6 to 9 minutes. In the middle case,
$N = 12 / (0.010 \times 12 + 0.006 \times 6 + 0.006 \times 7) = 12 / (0.120 + 0.036 + 0.042) = 12 / 0.198 = 60.6$,
about 60 runs a month; over the estimated times, from 48.8 (the slow case with $t_\mathrm{W} = 15$) to 72.3 (the fast
case with $t_\mathrm{W} = 10$), as Figure 547 shows.

![Figure 547](figures/framework_ci_private_runs.png)

*Figure 547. The runs of the packages' workflow that GitHub Free's 12 USD a month pays for on a private repository
(Eq. 586), against the Windows job's minutes, for three estimates of the Linux and Android jobs' minutes; the shaded
band is the Windows job's estimated 10 to 15 minutes, and the point the middle estimate. GitHub's rates as read on
1 January 2027; the times are scaled from the local builds, none measured on a runner. Drawing:
`scripts_archive/github_ci/fig_ci_private_runs.py`.*

- *The first run* also builds the libraries. On the laptop that takes some 15 minutes, most of it HDF5 (Section
  38.11); at a half to a quarter of the laptop's speed that is 30 to 60 minutes on a runner, 0.30 to 0.60 USD more for
  the Windows job. Built from nothing, the Linux package took 4 min 42 s on the Linux test computer (Section 38.11),
  some 11 minutes on a runner. The first run should cost about 0.5 to 0.9 USD in all; later runs take the libraries
  from the caches.
- *Without the APK,* when the secret is not set, a run costs $r_\mathrm{L} t_\mathrm{A}$ = 0.036 to 0.054 USD less.
- *The ARM Linux package* adds its job at 0.005 USD a minute, about 0.03 to 0.04 USD a run for 5 to 8 minutes.
- *The checks' workflow* builds the diagnostics and runs every check; no computer of this project has timed that, and
  its minutes come from the same allowance.
- *Storage,* cleaned regularly, does not limit the count: the Windows zip has 6 052 950 bytes (Section 38.13) and the
  APK of build 2045 5 419 330 bytes, against 500 MB, and a shorter `retention-days` in the workflow would keep
  artifacts for fewer than 90 days.

The first run's page gives each job's time; put into Eq. 586, they replace the estimate.
