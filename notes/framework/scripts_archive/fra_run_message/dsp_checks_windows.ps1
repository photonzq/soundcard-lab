# Builds the engine's check program dsp_checks from the working tree with MSVC, in a build folder of its own (not the
# presets' shared build folder under the local application data folder), and runs it; the build's output goes to
# build.txt and the checks' to dsp_checks.txt in that folder (fra_impulse_review.md, Section 9). Visual Studio's C++
# tools are set up as packaging\build_package_windows.cmd sets them up (vswhere, then vcvars64.bat), and the engine is
# configured as the preset msvc-release configures it: Ninja, Release, the default transforms (pocketfft).
#
#     pwsh -NoProfile -ExecutionPolicy Bypass -File dsp_checks_windows.ps1 -Root <repository root> -Build <build folder>
param([Parameter(Mandatory)] [string]$Root, [Parameter(Mandatory)] [string]$Build)
$installer = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer"
$vs = & (Join-Path $installer "vswhere.exe") -latest -prerelease -products * `
    -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vs) { throw "Visual Studio with its C++ tools was not found: install its workload Desktop development with C++" }
$vcvars = Join-Path $vs "VC\Auxiliary\Build\vcvars64.bat"
# vcvars64.bat runs vswhere.exe by name, so its folder goes on PATH first
$steps = "set `"PATH=%PATH%;$installer`" && call `"$vcvars`" >nul && " +
    "cmake -S `"$Root\engine`" -B `"$Build`" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXPORT_COMPILE_COMMANDS=ON && " +
    "cmake --build `"$Build`" --target dsp_checks > `"$Build\build.txt`" 2>&1"
& cmd /c $steps
if ($LASTEXITCODE -ne 0) {
    Get-Content (Join-Path $Build "build.txt") -ErrorAction SilentlyContinue
    throw "the build of dsp_checks failed"
}
"warnings in the build: " + @(Select-String -Path (Join-Path $Build "build.txt") -Pattern "warning" -SimpleMatch).Count
& (Join-Path $Build "dsp_checks.exe") *> (Join-Path $Build "dsp_checks.txt")
"dsp_checks exit $LASTEXITCODE"
