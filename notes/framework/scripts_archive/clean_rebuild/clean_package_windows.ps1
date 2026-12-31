# Clean rebuild of the Windows package, as the user chose ("Clean rebuild") after two refreshes had collided in the
# shared build folder %USERPROFILE%\soundcard-package-build\windows: a commit built from nothing in a build folder of
# its own that no other build has used, so that no object file, cache or generated file of an earlier build can enter
# the package. The steps are those of packaging\build_package_windows.cmd and of
# multitone_presets\refresh_package_windows.ps1:
#   - a git archive export of the commit on C:, at the path the refresh uses (soundcard-export-<hash>), so that a source
#     path compiled into a program is the same as in a refresh of that commit;
#   - git, where asked, answers in the export (GIT_DIR, GIT_WORK_TREE, and a private GIT_INDEX_FILE filled by
#     read-tree), and the commit's build number and hash are given as SCM_BUILD_NUMBER and SCM_COMMIT, which
#     packaging/scm_version.cmake takes before it asks git;
#   - the preset package-windows configured into the new folder (-B, which overrides the preset's binaryDir), built and
#     packed by CPack by that folder's path, the whole at BelowNormal priority.
# The static libraries in %USERPROFILE%\soundcard-deps\install and esbuild in %USERPROFILE%\soundcard-deps\esbuild are
# used as they are: they are built from checked source releases and do not live in the shared build folder.
# The zip is copied into %USERPROFILE%\soundcard-build with "-clean" in its name and unpacked there as soundcardlab-new.
# The installed soundcardlab and its zip are left alone, so that the two can be compared (compare_package_zips.py) and
# swapped once no program runs from soundcardlab.
# Usage: clean_package_windows.ps1 -Repo <repository root> -Commit <hash>
param([Parameter(Mandatory)] [string] $Repo, [Parameter(Mandatory)] [string] $Commit)
$ErrorActionPreference = "Stop"
$short = (git -C $Repo rev-parse --short=8 $Commit).Trim()
$number = (git -C $Repo rev-list --count $Commit).Trim()  # the build number: the commits of its history
$dest = Join-Path $env:USERPROFILE "soundcard-build"
$export = Join-Path $env:USERPROFILE "soundcard-export-$short"
$build = Join-Path $env:USERPROFILE "soundcard-package-build\windows-clean-$short"
$sharedCache = Join-Path $env:USERPROFILE "soundcard-package-build\windows\CMakeCache.txt"
$index = Join-Path $env:TEMP "soundcard-index-clean-$short"
$steps = Join-Path $env:TEMP "soundcard-clean-build-$short.cmd"
$log = Join-Path $dest "package-build-log-$short-clean.txt"
$target = Join-Path $dest "soundcardlab-new"
if (Test-Path $export) { throw "$export exists: another build of this commit may be using it" }
if (Test-Path $target) { throw "$target exists: another build waits there to be swapped in" }
if (Test-Path $build) { Remove-Item -Recurse -Force $build }  # this script's own folder, from an earlier try
$sharedBefore = (Get-Item $sharedCache -ErrorAction SilentlyContinue).LastWriteTimeUtc
New-Item -ItemType Directory -Force $export | Out-Null
git -C $Repo archive --format=zip -o "$export.zip" $Commit
Expand-Archive -Path "$export.zip" -DestinationPath $export
Remove-Item "$export.zip"
# The steps of build_package_windows.cmd, with the build folder given by -B and built by its path, not by the preset
# (whose binaryDir is the shared folder); the placeholders are filled below.
$template = @'
@echo off
setlocal
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
if exist "%VSWHERE%" for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -prerelease -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR (echo Visual Studio with its C++ tools was not found & exit /b 1)
set "PATH=%PATH%;%ProgramFiles(x86)%\Microsoft Visual Studio\Installer"
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
cd /d "@EXPORT@" || exit /b 1
cmake --preset package-windows -B "@BUILDDIR@" -DSCM_DEBUG_FILES=OFF -DSCM_MINIFY_JS=ON "-DSCM_ESBUILD_CACHE=@ESBUILDCACHE@" || exit /b 1
cmake --build "@BUILDDIR@" || exit /b 1
cmake --build "@BUILDDIR@" --target package || exit /b 1
'@
$cache = (Join-Path $env:USERPROFILE "soundcard-deps\esbuild").Replace('\', '/')
$template.Replace("@EXPORT@", $export).Replace("@BUILDDIR@", $build).Replace("@ESBUILDCACHE@", $cache) |
    Set-Content -Encoding ascii $steps
$env:GIT_INDEX_FILE = $index
git -C $Repo read-tree $Commit
$env:GIT_DIR = Join-Path $Repo ".git"
$env:GIT_WORK_TREE = $export
$env:SCM_BUILD_NUMBER = $number
$env:SCM_COMMIT = $short
# cmd /s /c drops the outer pair of quotes and keeps the inner ones, so both paths may hold spaces
$line = "/s /c `"`"$steps`" > `"$log`" 2>&1`""
$p = Start-Process -FilePath "cmd.exe" -ArgumentList $line -WorkingDirectory $export -PassThru -WindowStyle Hidden
$null = $p.Handle  # kept, so that ExitCode is known after the process has ended
$p.PriorityClass = "BelowNormal"
$p.WaitForExit()
Remove-Item Env:GIT_DIR, Env:GIT_WORK_TREE, Env:GIT_INDEX_FILE, Env:SCM_BUILD_NUMBER, Env:SCM_COMMIT
Remove-Item -Force $index, $steps -ErrorAction SilentlyContinue
if ($p.ExitCode -ne 0) { throw "the clean build failed (exit $($p.ExitCode)); see $log" }
if (-not (Test-Path (Join-Path $build "CMakeCache.txt"))) { throw "no CMakeCache.txt in ${build}: -B was not taken" }
$sharedAfter = (Get-Item $sharedCache -ErrorAction SilentlyContinue).LastWriteTimeUtc
"shared build folder's CMakeCache.txt unchanged: " + ($sharedAfter -eq $sharedBefore)
$name = "soundcardlab-$number-$short-windows-x64.zip"  # the version as scm_version.cmake writes it, + as -
$zip = Join-Path $build $name
if (-not (Test-Path $zip)) { throw "the build wrote no $name; see $log" }
$clean = Join-Path $dest "soundcardlab-$number-$short-windows-x64-clean.zip"
Copy-Item $zip $clean
$unpack = Join-Path $dest "soundcardlab-unpack-$short-clean"
if (Test-Path $unpack) { Remove-Item -Recurse -Force $unpack }
Expand-Archive -Path $zip -DestinationPath $unpack  # the zip's top folder is soundcardlab-<version>-windows-x64
$inner = Get-ChildItem $unpack -Directory | Select-Object -First 1
Move-Item $inner.FullName $target
Remove-Item -Recurse -Force $unpack
Remove-Item -Recurse -Force $export
"warnings: " + (Select-String -Path $log -Pattern "warning C|warning:" | Measure-Object).Count
"version: " + (Get-Content (Join-Path $target "VERSION"))
"zip: $clean, " + (Get-Item $clean).Length + " bytes"
