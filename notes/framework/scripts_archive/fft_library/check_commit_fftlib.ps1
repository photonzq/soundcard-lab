<#
The fft-library branch's copy of preset_robustness/check_commit.ps1: its export, index and build folders end in
-fftlib, so that its build never meets another session's run of the original at the same time; nothing else differs.

Builds a commit of main from an export on C: (git archive) and runs every check on it: build.ps1 -RunChecks, the
engine's diagnostics, the gateway's check programs and the page checks, on exactly what is committed. The shared Drive
checkout cannot always be built: other sessions keep files there that are not committed yet (a gateway source that does
not compile is enough, since the gateway takes every file of src/), and the Drive fails reads now and then. The build
goes into folders of its own (LOCALAPPDATA pointed at %USERPROFILE%\scm-check-build for the child process), so that the
checkout's own build folders are not configured anew; git describe reads the commit through a private index, as
refresh_package_windows.ps1 does. Below-normal priority. The build folders are emptied first, since every export has a
path of its own and CMake refuses a cache made for another ("does not match the source ... used to generate cache");
the export is removed afterwards and the build folders are kept.

Usage: check_commit.ps1 -Repo <repository root> -Commit <hash> -Log <log file>
#>
param([Parameter(Mandatory)] [string]$Repo, [Parameter(Mandatory)] [string]$Commit, [Parameter(Mandatory)] [string]$Log)
$ErrorActionPreference = "Stop"
$short = (git -C $Repo rev-parse --short=8 $Commit).Trim()
$export = Join-Path $env:USERPROFILE "scm-check-export-fftlib-$short"
$index = Join-Path $env:TEMP "scm-check-index-fftlib-$short"
if (Test-Path $export) { Remove-Item -Recurse -Force $export }
New-Item -ItemType Directory -Force $export | Out-Null
git -C $Repo archive --format=zip -o "$export.zip" $Commit
Expand-Archive -Path "$export.zip" -DestinationPath $export
Remove-Item "$export.zip"
$env:GIT_INDEX_FILE = $index
git -C $Repo read-tree $Commit
$env:GIT_DIR = Join-Path $Repo ".git"
$env:GIT_WORK_TREE = $export
$env:LOCALAPPDATA = Join-Path $env:USERPROFILE "scm-check-build-fftlib"
New-Item -ItemType Directory -Force $env:LOCALAPPDATA | Out-Null
Get-ChildItem -Path $env:LOCALAPPDATA -Directory -Filter "soundcard-*-build" -ErrorAction SilentlyContinue |
    ForEach-Object { Remove-Item -Recurse -Force (Join-Path $_.FullName "msvc-release") -ErrorAction SilentlyContinue }
$line = "-NoProfile -ExecutionPolicy Bypass -File `"$export\build.ps1`" -RunChecks"
$p = Start-Process -FilePath "pwsh.exe" -ArgumentList $line -WorkingDirectory $export -PassThru -WindowStyle Hidden `
    -RedirectStandardOutput $Log -RedirectStandardError "$Log.err"
$p.PriorityClass = "BelowNormal"
$p.WaitForExit()
Remove-Item Env:GIT_DIR, Env:GIT_WORK_TREE, Env:GIT_INDEX_FILE
Remove-Item -Force $index -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force $export -ErrorAction SilentlyContinue
"exit: $($p.ExitCode)"
exit $p.ExitCode
