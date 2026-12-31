### 38.13 A clean rebuild in a build folder of its own matches the installed package except for the programs' link times

On 30 December two refreshes of the installed Windows package ran at once in the shared build folder
`%USERPROFILE%\soundcard-package-build\windows`, one at 5e104128 and one at 611becdf. The first one's log holds 276
compile lines, where one build has 137, and ends with the second one's package, 2010+611becdf; the second one's log
shows that ninja found nothing to compile and that only CPack ran. That package was judged coherent from what 611becdf
changes (build and packaging files alone, no C or C++ source) and from the version resources of its programs, but only
a build from nothing could prove it, and the user chose one. By then the installed package was 2030+b408bed2, built
later in the same folder by a refresh whose log shows one whole build of its own, so that is the build that was rebuilt
and compared. Main's two later commits, cc828903 and ffedf91a, change notes alone.

**How it was rebuilt.** `scripts_archive/clean_rebuild/clean_package_windows.ps1` takes the steps of
`packaging\build_package_windows.cmd` in a build folder that no other build has used,
`%USERPROFILE%\soundcard-package-build\windows-clean-b408bed2`. There the preset `package-windows` is configured with
`-B`, which overrides the preset's folder, and the folder is built and packed by CPack by its path. Like the refresh,
the script builds a `git archive` export of the commit at the refresh's own path, so that any source path compiled into
a program is the same, and it gives the build number and the commit as `SCM_BUILD_NUMBER` and `SCM_COMMIT`. The static
libraries in `%USERPROFILE%\soundcard-deps\install` and the cached esbuild were used as they are, since they are built
from checked source releases (38.11) and do not live in the build folder. The shared folder's `CMakeCache.txt` kept its
time. The build ran all 161 steps, 137 compiles and 14 links, at BelowNormal priority in under 3 minutes from the
configure to the zip, with no compiler warning. Its zip has 6 052 950 bytes, the size of the installed package's zip.
The build folder (146 MB) was removed after the comparison.

**What the comparison found.** `scripts_archive/clean_rebuild/compare_package_zips.py` compares two packages entry by
entry, by size and CRC-32. For a program or library that differs, it finds where the bytes differ and whether they lie
only in the fields that a Windows linker fills anew at every link: the COFF header's and the debug directory's
TimeDateStamp, the optional header's CheckSum, and a CodeView record's GUID and age, at the offsets of the PE format
specification (https://learn.microsoft.com/en-us/windows/win32/debug/pe-format). Of the package's 136 files, 131 are
identical byte for byte: the 102 files of the pages, the 19 licences, the 8 examples, `README.txt` and `VERSION`. The
other five are the programs and the FFT library, `soundcardlab.exe`, `bin\engine.exe`, `bin\gateway.exe`,
`bin\recorder.exe` and `bin\scmfft.dll`. Each differs from its clean counterpart in 4 bytes, all in its COFF and debug
time stamps, which hold the link times: 22:36 to 22:38 UTC on 30 December for the installed build, and 01:04 to 01:06
UTC on 31 December for the clean one. The installed folder equals its zip, and the clean folder equals its own, so the
program the user runs is the same build as one made from nothing.

**Why they agree.** A refresh exports each commit to a folder named by its hash, so a refresh at a new commit finds the
build folder set up from another copy of the sources and configures it afresh (38.11), with every compile command
naming the new source folder. The logs of the refreshes at 742dca1a and b408bed2 each begin with "configuring it
afresh" and run all 161 steps. Objects left in the shared folder therefore do not enter a package built at a new
commit; a second build in the same folder at the same time can still mix two builds, as on 30 December. The same logs
show on Windows the path that 38.11 had left unrun there, the package script run from another copy of the sources.

**What remains.** Two refreshes at once can still mix their builds in the shared folder, so each session looks for a
running package build before it refreshes and announces its own. The package checks (`package_check_windows.py`) were
not run on the clean build, which differs from the installed one only in its link times.
