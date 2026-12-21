# Refreshes the Windows package in %USERPROFILE%\soundcard-build\soundcardlab from a commit of main, as the keep-a-
# runnable-build rule asks after code lands: a git archive export of the commit on C:, build_package_windows.cmd run in
# it at BelowNormal priority with GIT_DIR the repository's .git, GIT_WORK_TREE the export and GIT_INDEX_FILE a private
# index filled by read-tree (so that describe reads the clean hash and the shared index is never touched), then the zip
# unpacked in place of the old folder when no program runs from it, and the zip and the build log kept beside it.
# Usage: refresh_package_windows.ps1 -Repo <repository root> -Commit <hash>
param([Parameter(Mandatory)] [string] $Repo, [Parameter(Mandatory)] [string] $Commit)
$ErrorActionPreference = "Stop"
$short = (git -C $Repo rev-parse --short=8 $Commit).Trim()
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
$log = Join-Path $dest "package-build-log-$short.txt"
# cmd /s /c drops the outer pair of quotes and keeps the inner ones, so both paths may hold spaces
$line = "/s /c `"`"$export\packaging\build_package_windows.cmd`" > `"$log`" 2>&1`""
$p = Start-Process -FilePath "cmd.exe" -ArgumentList $line -WorkingDirectory $export -PassThru -WindowStyle Hidden
$p.PriorityClass = "BelowNormal"
$p.WaitForExit()
Remove-Item Env:GIT_DIR, Env:GIT_WORK_TREE, Env:GIT_INDEX_FILE
Remove-Item -Force $index -ErrorAction SilentlyContinue
if ($p.ExitCode -ne 0) { throw "the package build failed (exit $($p.ExitCode)); see $log" }
$zip = Get-ChildItem (Join-Path $env:USERPROFILE "soundcard-package-build\windows") -Filter "soundcardlab-*-windows-x64.zip" |
    Sort-Object LastWriteTime | Select-Object -Last 1
$running = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -like (Join-Path $dest "soundcardlab\*") }
if ($running) { throw "a program runs from $dest\soundcardlab: the new zip stays at $($zip.FullName)" }
$target = Join-Path $dest "soundcardlab"
$unpack = Join-Path $dest "soundcardlab-unpack-$short"
if (Test-Path $unpack) { Remove-Item -Recurse -Force $unpack }
Expand-Archive -Path $zip.FullName -DestinationPath $unpack  # the zip's top folder is soundcardlab-<version>-windows-x64
$inner = Get-ChildItem $unpack -Directory | Select-Object -First 1
if (Test-Path $target) { Remove-Item -Recurse -Force $target }
Move-Item $inner.FullName $target
Remove-Item -Recurse -Force $unpack
Copy-Item $zip.FullName $dest
Remove-Item -Recurse -Force $export
"warnings: " + (Select-String -Path $log -Pattern "warning C|warning:" | Measure-Object).Count
"version: " + (Get-Content (Join-Path $target "VERSION"))
