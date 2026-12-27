<#
The merge of android-port into main (framework_plan.md, Section 159.48) built with ASIO and checked on Windows from an
export of the prepared commit: build.ps1 -Asio on -RunChecks (the engine's diagnostics, the gateway's check programs
and the page checks) on exactly what is committed, as preset_robustness\check_commit.ps1 does without ASIO. The build
goes into folders of its own (LOCALAPPDATA pointed at %USERPROFILE%\scm-merge-build for the child process), so that no
checkout's build folders are configured anew; git describe reads the commit through a private index. Below-normal
priority. The build folders are emptied first, since CMake refuses a cache made for another source folder; the export is
removed afterwards and the build folders are kept.

Usage: merge_windows_check.ps1 -Repo <repository root> -Commit <hash> -Log <log file>
#>
param([Parameter(Mandatory)] [string]$Repo, [Parameter(Mandatory)] [string]$Commit, [Parameter(Mandatory)] [string]$Log)
$ErrorActionPreference = "Stop"
$short = (git -C $Repo rev-parse --short=8 $Commit).Trim()
$export = Join-Path $env:USERPROFILE "scm-merge-export-$short"
$index = Join-Path $env:TEMP "scm-merge-index-$short"
if (Test-Path $export) { Remove-Item -Recurse -Force $export }
New-Item -ItemType Directory -Force $export | Out-Null
git -C $Repo archive --format=zip -o "$export.zip" $Commit
Expand-Archive -Path "$export.zip" -DestinationPath $export
Remove-Item "$export.zip"
$env:GIT_INDEX_FILE = $index
git -C $Repo read-tree $Commit
$common = (git -C $Repo rev-parse --path-format=absolute --git-common-dir).Trim()
$env:GIT_DIR = $common
$env:GIT_WORK_TREE = $export
$env:LOCALAPPDATA = Join-Path $env:USERPROFILE "scm-merge-build"
New-Item -ItemType Directory -Force $env:LOCALAPPDATA | Out-Null
Get-ChildItem -Path $env:LOCALAPPDATA -Directory -Filter "soundcard-*-build" -ErrorAction SilentlyContinue |
    ForEach-Object { Remove-Item -Recurse -Force (Join-Path $_.FullName "msvc-release") -ErrorAction SilentlyContinue }
$line = "-NoProfile -File `"$export\build.ps1`" -Asio on -RunChecks"
$p = Start-Process -FilePath "pwsh.exe" -ArgumentList $line -WorkingDirectory $export -PassThru -WindowStyle Hidden `
    -RedirectStandardOutput $Log -RedirectStandardError "$Log.err"
$p.PriorityClass = "BelowNormal"
$p.WaitForExit()
Remove-Item Env:GIT_DIR, Env:GIT_WORK_TREE, Env:GIT_INDEX_FILE
Remove-Item -Force $index -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force $export -ErrorAction SilentlyContinue
"exit: $($p.ExitCode)"
exit $p.ExitCode
