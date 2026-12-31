# Refreshes the Windows package in %USERPROFILE%\soundcard-build\soundcardlab from a commit of main, as the keep-a-
# runnable-build rule asks after code lands: a git archive export of the commit on C:, build_package_windows.cmd run in
# it at BelowNormal priority with the commit's build number and hash given as SCM_BUILD_NUMBER and SCM_COMMIT, which
# packaging/scm_version.cmake takes before it asks git, so that the package names the commit built even when that
# commit is not main's head or main moves meanwhile (GIT_DIR the repository's .git, GIT_WORK_TREE the export and
# GIT_INDEX_FILE a private index filled by read-tree stay, so that git, where asked, answers in the export and the
# shared index is never touched), then the zip of that name, not merely the newest of the shared build folder, which
# may be another build's, unpacked in place of the old folder when no program runs from it, and the zip and the build
# log kept beside it. The old folder is renamed aside before the new one takes its name and deleted last, so that no
# failure leaves the runnable build missing (framework_plan.md, Section 38.13).
# Usage: refresh_package_windows.ps1 -Repo <repository root> -Commit <hash>
param([Parameter(Mandatory)] [string] $Repo, [Parameter(Mandatory)] [string] $Commit)
$ErrorActionPreference = "Stop"
$short = (git -C $Repo rev-parse --short=8 $Commit).Trim()
$number = (git -C $Repo rev-list --count $Commit).Trim()  # the build number: the commits of its history
$dest = Join-Path $env:USERPROFILE "soundcard-build"
$export = Join-Path $env:USERPROFILE "soundcard-export-$short"
$index = Join-Path $env:TEMP "soundcard-index-$short"
if (Test-Path $export) { Remove-Item -Recurse -Force $export }
New-Item -ItemType Directory -Force $export | Out-Null
git -C $Repo archive --format=zip -o "$export.zip" $Commit
Expand-Archive -Path "$export.zip" -DestinationPath $export
Remove-Item "$export.zip"
$env:GIT_INDEX_FILE = $index
git -C $Repo read-tree $Commit
$env:GIT_DIR = Join-Path $Repo ".git"
$env:GIT_WORK_TREE = $export
$env:SCM_BUILD_NUMBER = $number
$env:SCM_COMMIT = $short
$log = Join-Path $dest "package-build-log-$short.txt"
# cmd /s /c drops the outer pair of quotes and keeps the inner ones, so both paths may hold spaces
$line = "/s /c `"`"$export\packaging\build_package_windows.cmd`" > `"$log`" 2>&1`""
$p = Start-Process -FilePath "cmd.exe" -ArgumentList $line -WorkingDirectory $export -PassThru -WindowStyle Hidden
$p.PriorityClass = "BelowNormal"
$p.WaitForExit()
Remove-Item Env:GIT_DIR, Env:GIT_WORK_TREE, Env:GIT_INDEX_FILE, Env:SCM_BUILD_NUMBER, Env:SCM_COMMIT
Remove-Item -Force $index -ErrorAction SilentlyContinue
if ($p.ExitCode -ne 0) { throw "the package build failed (exit $($p.ExitCode)); see $log" }
$name = "soundcardlab-$number-$short-windows-x64.zip"  # the version as scm_version.cmake writes it, + as -
$zip = Get-Item (Join-Path $env:USERPROFILE "soundcard-package-build\windows\$name") -ErrorAction SilentlyContinue
if (-not $zip) { throw "the build wrote no $name (another build in the same folder at once?); see $log" }
Copy-Item $zip.FullName $dest       # the zip beside the builds, whether or not the swap below takes place
Remove-Item -Recurse -Force $export  # no longer needed, also when the swap below has to wait
$running = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -like (Join-Path $dest "soundcardlab\*") }
if ($running) { throw "a program runs from $dest\soundcardlab: the new zip stays at $(Join-Path $dest $zip.Name)" }
$target = Join-Path $dest "soundcardlab"
$unpack = Join-Path $dest "soundcardlab-unpack-$short"
if (Test-Path $unpack) { Remove-Item -Recurse -Force $unpack }
Expand-Archive -Path $zip.FullName -DestinationPath $unpack  # the zip's top folder is soundcardlab-<version>-windows-x64
$inner = Get-ChildItem $unpack -Directory | Select-Object -First 1
# The swap (framework_plan.md, Section 38.13). Remove-Item on a folder that another process holds open, such as an
# Explorer window or a shell whose current folder it is, deletes the files and then fails on the folder itself, which
# left the runnable build missing once. So the old folder is first renamed aside, which fails whole and leaves it as it
# was while anything holds it; the new one then takes its name; the old one is deleted last, where a failure only
# leaves it beside the new one. refresh_swap_check.ps1 runs these lines, from here to the end of the swap.
$aside = Join-Path $dest "soundcardlab-old-$short"
if (Test-Path $aside) { Remove-Item -Recurse -Force $aside }
if (Test-Path $target) {
    try { Rename-Item -LiteralPath $target -NewName (Split-Path $aside -Leaf) -ErrorAction Stop }
    catch { throw "$target is held open by another process and was left as it was; the new build is at $($inner.FullName)" }
}
Move-Item -LiteralPath $inner.FullName -Destination $target
Remove-Item -Recurse -Force $unpack
try { Remove-Item -Recurse -Force $aside -ErrorAction Stop } catch { "the old build stays at ${aside}: $($_.Exception.Message)" }
# the end of the swap
"warnings: " + (Select-String -Path $log -Pattern "warning C|warning:" | Measure-Object).Count
"version: " + (Get-Content (Join-Path $target "VERSION"))
