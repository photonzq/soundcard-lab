<#
.SYNOPSIS
Builds the engine, the gateway and the recorder on Windows, and optionally the checks that need no sound card, in the
preset build folders that start.ps1 starts from.

.DESCRIPTION
One command for a development build, by hand or on a build server (BUILDING.md, "A development build" and "Notes for a
build server"). By default it builds only the programs themselves, with the release preset; the checks, a development
aid, are built and run only on request (-Checks, -RunChecks). It finds Visual Studio's C++ tools itself (vswhere) when the shell has no compiler, configures and
builds the engine (engine/) and the gateway (gateway/) with their CMake presets, into
%LOCALAPPDATA%\soundcard-engine-build\<preset> and %LOCALAPPDATA%\soundcard-gateway-build\<preset>, checks that the
programs start, and writes build-info.txt into each build folder: the commit, the tools' versions, the options, the
libraries' versions and the programs' SHA-256, so that a build can be traced and repeated.

HDF5 exports (gateway/README.md, "HDF5 exports"):
  auto    static HDF5 and zlib from -DepsDir when they are there (packaging\build_deps_windows.cmd builds them), else
          whatever HDF5 CMake finds, else none
  static  static HDF5 and zlib from -DepsDir; the gateway then uses the static C runtime as they do, and needs no DLL
          beyond Windows' own
  shared  a shared HDF5 that CMake finds; its DLLs must be on the PATH when the gateway runs
  off     no HDF5 exports (raw, WAV, RF64 and CSV remain)
A build folder configured with another HDF5 linkage is configured afresh, as the README asks.

FFTW, for the double-precision transforms of the engine and the gateway (engine\src\fft.h), and zlib-ng, for the
persistence pictures (interfaces.md, Section 24.5): auto (the default) links the static library of -DepsDir when it is
there (packaging\build_deps_windows.cmd builds both), on requires it, off leaves it out (pocketfft; the zero-run coding
alone). A program that links one of them uses the static C runtime, as the libraries do.

oneMKL instead of FFTW (BUILDING.md, "oneMKL instead of FFTW"): -Mkl on links oneMKL's single dynamic library mkl_rt
from -MklDir (default mkl\ in -DepsDir, where conda's mkl-devel is installed) and copies the DLLs it loads beside the
programs, so that they and the checks start from the build folders; FFTW is then left out. off (the default) leaves
oneMKL out. A build folder keeps the choice until another build changes it.

ASIO (BUILDING.md, "ASIO"; framework_plan.md, Sections 110.6 and 110.19): -Asio on builds the engine with the ASIO
drivers among its devices (ENGINE_WITH_ASIO), from the Steinberg ASIO SDK's files in engine\third_party\asiosdk under
the SDK's GPLv3 option, so that a build with ASIO is distributed under the GNU General Public License, version 3. off
(the default) leaves ASIO out.

.PARAMETER Preset
The configure and build preset of both projects (default msvc-release; msvc-debug builds the same with debugging).

.PARAMETER Hdf5
auto (default), static, shared or off, as above.

.PARAMETER Fftw
auto (default), on or off, as above.

.PARAMETER ZlibNg
auto (default), on or off, as above.

.PARAMETER Mkl
off (default) or on, as above.

.PARAMETER MklDir
oneMKL's folder for -Mkl on (default: mkl\ in -DepsDir): a conda prefix holding mkl-devel, or an install of oneMKL.

.PARAMETER Asio
off (default) or on, as above.

.PARAMETER DepsDir
The install folder of the static libraries (default: the environment variable SOUNDCARD_DEPS, else
%USERPROFILE%\soundcard-deps\install), holding zlib\, hdf5\, fftw\ and zlib-ng\.

.PARAMETER Checks
Also builds the engine's diagnostics and the gateway's check programs.

.PARAMETER RunChecks
Builds and runs the checks that need no sound card (BUILDING.md): the engine's diagnostics, every gateway check
program, and, where Node.js is found, the page checks. Exits with 1 if any failed.

.PARAMETER Fresh
Configures both projects from scratch.

.EXAMPLE
.\build.ps1
.\build.ps1 -RunChecks
.\build.ps1 -Preset msvc-debug -Hdf5 off
.\build.ps1 -Mkl on -RunChecks
.\build.ps1 -Asio on
#>
param(
    [string]$Preset = "msvc-release",
    [ValidateSet("auto", "static", "shared", "off")][string]$Hdf5 = "auto",
    [ValidateSet("auto", "on", "off")][string]$Fftw = "auto",
    [ValidateSet("auto", "on", "off")][string]$ZlibNg = "auto",
    [ValidateSet("off", "on")][string]$Mkl = "off",
    [string]$MklDir = "",
    [ValidateSet("off", "on")][string]$Asio = "off",
    [string]$DepsDir = $(if ($env:SOUNDCARD_DEPS) { $env:SOUNDCARD_DEPS } else { Join-Path $env:USERPROFILE "soundcard-deps\install" }),
    [switch]$Checks,
    [switch]$RunChecks,
    [switch]$Fresh
)
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
if ($RunChecks) { $Checks = $true }

function Fail([string]$text) { Write-Host "build.ps1: $text" -ForegroundColor Red; exit 1 }
function Step([string]$text) { Write-Host "== $text" }

# ---- the compiler's environment ------------------------------------------------------------------------------------
# A Developer PowerShell, or a shell after vcvars64.bat, has cl on the PATH; otherwise Visual Studio's own locator
# (vswhere, installed with every Visual Studio since 2017) finds the newest installation with the C++ tools.
if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
    if (-not (Test-Path $vswhere)) {
        Fail "no C++ compiler on the PATH and no Visual Studio found (vswhere.exe is missing at $vswhere). Install Visual Studio 2022 or newer with the 'Desktop development with C++' workload, or run this from a Developer PowerShell."
    }
    $vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $vs) { Fail "Visual Studio is installed without the C++ tools: add the 'Desktop development with C++' workload in the Visual Studio Installer." }
    $devShell = Join-Path $vs "Common7\Tools\Microsoft.VisualStudio.DevShell.dll"
    if (-not (Test-Path $devShell)) { Fail "Visual Studio at $vs has no developer shell module ($devShell)." }
    Import-Module $devShell
    # Visual Studio's own set-up script calls vswhere by name; on the PATH it is found, and no error line is printed
    $env:PATH = "$(Split-Path $vswhere);$env:PATH"
    Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64" | Out-Null
    if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) { Fail "Visual Studio's developer shell at $vs did not put cl.exe on the PATH." }
}
foreach ($tool in "cmake", "ninja") {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { Fail "$tool was not found: it comes with Visual Studio's C++ workload ('C++ CMake tools for Windows')." }
}

# ---- HDF5 -----------------------------------------------------------------------------------------------------------
$depsHdf5 = Join-Path $DepsDir "hdf5"
$depsZlib = Join-Path $DepsDir "zlib"
$haveDeps = (Test-Path (Join-Path $depsHdf5 "cmake")) -or (Test-Path (Join-Path $depsHdf5 "share\cmake")) -or (Test-Path (Join-Path $depsHdf5 "lib"))
$mode = $Hdf5
if ($mode -eq "auto") { $mode = if ($haveDeps -and (Test-Path $depsZlib)) { "static" } else { "default" } }
if ($mode -eq "static" -and -not ($haveDeps -and (Test-Path $depsZlib))) {
    Fail "-Hdf5 static needs static HDF5 and zlib in $DepsDir (hdf5\ and zlib\): run packaging\build_deps_windows.cmd once, or give -DepsDir."
}
# @(...): PowerShell gives a one-element result as a plain string, onto which += would join the next options as text
$gatewayOptions = @(switch ($mode) {
    "static"  { @("-DGATEWAY_HDF5=ON", "-DGATEWAY_HDF5_STATIC=ON", "-DGATEWAY_ZLIB_STATIC=ON", "-DHDF5_ROOT=$depsHdf5",
                  "-DZLIB_ROOT=$depsZlib", "-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded") }
    "shared"  { @("-DGATEWAY_HDF5=ON", "-DGATEWAY_HDF5_STATIC=OFF") }
    "default" { @("-DGATEWAY_HDF5=ON", "-DGATEWAY_HDF5_STATIC=OFF") }
    "off"     { @("-DGATEWAY_HDF5=OFF") }
})

# ---- FFTW and zlib-ng -----------------------------------------------------------------------------------------------
$depsFftw = Join-Path $DepsDir "fftw"
$depsZlibNg = Join-Path $DepsDir "zlib-ng"
$mklRoot = if ($MklDir) { $MklDir } else { Join-Path $DepsDir "mkl" }
if ($Mkl -eq "on") {
    if ($Fftw -eq "on") { Fail "-Mkl on and -Fftw on: the double-precision transform is one or the other; -Mkl on leaves FFTW out." }
    $Fftw = "off"
    $mklHeader = @("Library\include\mkl_dfti.h", "include\mkl_dfti.h") | ForEach-Object { Join-Path $mklRoot $_ } | Where-Object { Test-Path $_ }
    if (-not $mklHeader) { Fail "-Mkl on needs oneMKL's development files in $mklRoot`: install conda's mkl-devel there (BUILDING.md, 'oneMKL instead of FFTW'), or give -MklDir." }
}
if ($Fftw -eq "auto") { $Fftw = if (Test-Path $depsFftw) { "on" } else { "off" } }
if ($Fftw -eq "on" -and -not (Test-Path $depsFftw)) { Fail "-Fftw on needs the static FFTW in $depsFftw`: run packaging\build_deps_windows.cmd once, or give -DepsDir." }
if ($ZlibNg -eq "auto") { $ZlibNg = if (Test-Path $depsZlibNg) { "on" } else { "off" } }
if ($ZlibNg -eq "on" -and -not (Test-Path $depsZlibNg)) { Fail "-ZlibNg on needs the static zlib-ng in $depsZlibNg`: run packaging\build_deps_windows.cmd once, or give -DepsDir." }
# the libraries are built with the static C runtime (/MT): a program that links one uses it too
$staticRuntime = "-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded"
$engineOptions = @(if ($Fftw -eq "on") { @("-DENGINE_FFTW=ON", "-DFFTW3_ROOT=$depsFftw", $staticRuntime) } else { @("-DENGINE_FFTW=OFF") })
$gatewayOptions += if ($Fftw -eq "on") { @("-DGATEWAY_FFTW=ON", "-DFFTW3_ROOT=$depsFftw") } else { @("-DGATEWAY_FFTW=OFF") }
$gatewayOptions += if ($ZlibNg -eq "on") { @("-DGATEWAY_ZLIBNG=ON", "-Dzlib-ng_ROOT=$depsZlibNg") } else { @("-DGATEWAY_ZLIBNG=OFF") }
$engineOptions += if ($Mkl -eq "on") { @("-DENGINE_MKL=ON", "-DMKL_ROOT=$mklRoot") } else { @("-DENGINE_MKL=OFF") }
# ASIO: the SDK's files are in the repository (engine\third_party\asiosdk); nothing to find
$engineOptions += if ($Asio -eq "on") { @("-DENGINE_WITH_ASIO=ON") } else { @("-DENGINE_WITH_ASIO=OFF") }
$gatewayOptions += if ($Mkl -eq "on") { @("-DGATEWAY_MKL=ON", "-DMKL_ROOT=$mklRoot") } else { @("-DGATEWAY_MKL=OFF") }
if (($Fftw -eq "on" -or $ZlibNg -eq "on") -and $gatewayOptions -notcontains $staticRuntime) { $gatewayOptions += $staticRuntime }

function BuildDir([string]$project) { Join-Path $env:LOCALAPPDATA "soundcard-$project-build\$Preset" }
function CacheValue([string]$dir, [string]$name) {
    $cache = Join-Path $dir "CMakeCache.txt"
    if (-not (Test-Path $cache)) { return $null }
    $line = Select-String -Path $cache -Pattern "^$name(:[A-Z]+)?=" | Select-Object -First 1
    if ($line) { return ($line.Line -split "=", 2)[1] } else { return $null }
}

# ---- configure and build --------------------------------------------------------------------------------------------
function Build([string]$project, [string[]]$options, [string[]]$targets) {
    $dir = BuildDir $project
    $fresh = $Fresh
    if ($project -eq "gateway" -and (Test-Path (Join-Path $dir "CMakeCache.txt"))) {
        # another HDF5 linkage than the folder's: CMake must search for HDF5 and zlib again (gateway/README.md)
        $wasStatic = (CacheValue $dir "GATEWAY_HDF5_STATIC") -eq "ON"
        $wasOn = (CacheValue $dir "GATEWAY_HDF5") -ne "OFF"
        $wantStatic = $mode -eq "static"
        $wantOn = $mode -ne "off"
        if ($wasStatic -ne $wantStatic -or $wasOn -ne $wantOn) { Write-Host "   HDF5 linkage changes: configuring afresh"; $fresh = $true }
    }
    Step "$project ($Preset): configure"
    Push-Location (Join-Path $root $project)
    try {
        $configure = @("--preset", $Preset) + $options
        if ($fresh) { $configure += "--fresh" }
        & cmake @configure
        if ($LASTEXITCODE -ne 0) { Fail "configuring $project failed (cmake exit $LASTEXITCODE); the lines above say why." }
        foreach ($t in $targets) {
            Step "$project ($Preset): build $t"
            $args_ = @("--build", "--preset", $Preset)
            if ($t -ne "all") { $args_ += @("--target", $t) }
            # the compiler's warnings counted as they pass (MSVC "file(12): warning C4100:", gcc "file:12:3: warning:")
            & cmake @args_ 2>&1 | ForEach-Object {
                $line = "$_"
                if ($line -match ': warning( C\d+)?:') { $script:warnings++ }
                Write-Host $line
            }
            if ($LASTEXITCODE -ne 0) { Fail "building $project ($t) failed (cmake exit $LASTEXITCODE); the lines above say why." }
        }
    } finally { Pop-Location }
}

$script:warnings = 0
$engineTargets = @("all") + $(if ($Checks) { @("diagnostics") } else { @() })
$gatewayTargets = @("all") + $(if ($Checks) { @("gateway_checks") } else { @() })
Build "engine" $engineOptions $engineTargets
Build "gateway" $gatewayOptions $gatewayTargets

# ---- the programs start ---------------------------------------------------------------------------------------------
$engineExe = Join-Path (BuildDir "engine") "engine.exe"
$gatewayExe = Join-Path (BuildDir "gateway") "gateway.exe"
$recorderExe = Join-Path (BuildDir "gateway") "recorder.exe"
Step "the programs start"
# fft_wisdom, built with FFTW only, measures FFTW's plans for the engine and the gateway (plan Section 98)
$wisdomExe = Join-Path (BuildDir "engine") "fft_wisdom.exe"
$started = @($engineExe, $gatewayExe) + $(if ($Fftw -eq "on") { @($wisdomExe) } else { @() })
foreach ($exe in $started) {
    if (-not (Test-Path $exe)) { Fail "$exe was not built." }
    & $exe --help *> $null
    $code = $LASTEXITCODE
    if ($code -eq -1073741515) {  # 0xC0000135, STATUS_DLL_NOT_FOUND
        Fail "$exe cannot start: Windows did not find a DLL it needs. With -Hdf5 shared, put the HDF5 DLLs' folder on the PATH; or build with -Hdf5 static or -Hdf5 off. With -Mkl on, the build copies oneMKL's DLLs from $mklRoot beside the programs: see that they are there."
    }
    if ($code -lt 0) { Fail "$exe ended abnormally at start (exit $code)." }
    Write-Host "   $(Split-Path $exe -Leaf): starts"
}

# ---- build-info.txt: what was built, from what, with what -------------------------------------------------------------
function Version([string]$cmd, [string[]]$a) { try { ((& $cmd @a 2>&1) | Select-Object -First 1).ToString().Trim() } catch { "not found" } }
$commit = (& git -C $root rev-parse HEAD 2>$null)
$dirty = if ((& git -C $root status --porcelain --untracked-files=no 2>$null)) { " (with uncommitted changes)" } else { "" }
$cl = ((& cl.exe 2>&1) | Select-Object -First 1).ToString().Trim()
# the versions as the libraries record them: HDF5 in the package's hdf5-config-version.cmake, zlib in zlib.h
function FileVersion([string]$file, [string]$pattern) {
    if (-not $file -or -not (Test-Path $file)) { return $null }
    $m = Select-String -Path $file -Pattern $pattern | Select-Object -First 1
    if ($m) { return $m.Matches[0].Groups[1].Value } else { return $null }
}
$hdf5Dir = CacheValue (BuildDir "gateway") "HDF5_DIR"
$hdf5Version = if ($mode -ne "off" -and $hdf5Dir) { FileVersion (Join-Path $hdf5Dir "hdf5-config-version.cmake") 'set\(PACKAGE_VERSION "([^"]+)"\)' } else { $null }
$zlibInclude = CacheValue (BuildDir "gateway") "ZLIB_INCLUDE_DIR"
$zlibVersion = if ($zlibInclude) { FileVersion (Join-Path $zlibInclude "zlib.h") '#define ZLIB_VERSION "([^"]+)"' } else { $null }
$fftwDir = CacheValue (BuildDir "engine") "FFTW3_DIR"
$fftwVersion = if ($Fftw -eq "on" -and $fftwDir) { FileVersion (Join-Path $fftwDir "FFTW3ConfigVersion.cmake") 'set *\(PACKAGE_VERSION "([^"]+)"\)' } else { $null }
$zlibNgVersion = if ($ZlibNg -eq "on") { FileVersion (Join-Path $depsZlibNg "include\zlib-ng.h") '#define ZLIBNG_VERSION "([^"]+)"' } else { $null }
# oneMKL's version as its header records it (mkl_version.h: __INTEL_MKL__, _MINOR__, _UPDATE__)
$mklVersionH = @("Library\include\mkl_version.h", "include\mkl_version.h") | ForEach-Object { Join-Path $mklRoot $_ } | Where-Object { Test-Path $_ } | Select-Object -First 1
$mklVersion = if ($Mkl -eq "on" -and $mklVersionH) { (@("__INTEL_MKL__", "__INTEL_MKL_MINOR__", "__INTEL_MKL_UPDATE__") | ForEach-Object { FileVersion $mklVersionH "#define $_ +(\d+)" }) -join "." } else { $null }
$fftText = if ($Fftw -eq 'on') { "FFTW, static$(if ($fftwVersion) { ", version $fftwVersion" })" } elseif ($Mkl -eq 'on') { "oneMKL, dynamic (mkl_rt, its DLLs beside the programs)$(if ($mklVersion) { ", version $mklVersion" })" } else { 'pocketfft' }
foreach ($project in "engine", "gateway") {
    $dir = BuildDir $project
    $programs = if ($project -eq "engine") { @($engineExe) } else { @($gatewayExe, $recorderExe) }
    $lines = @(
        "built_utc: $((Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'))",
        "commit: $commit$dirty",
        "preset: $Preset",
        "cmake: $(Version cmake @('--version'))",
        "ninja: $(Version ninja @('--version'))",
        "compiler: $cl",
        "c++ flags (release): $(CacheValue $dir 'CMAKE_CXX_FLAGS_RELEASE')",
        "msvc runtime: $(if (CacheValue $dir 'CMAKE_MSVC_RUNTIME_LIBRARY') { CacheValue $dir 'CMAKE_MSVC_RUNTIME_LIBRARY' } else { 'default (MultiThreadedDLL)' })",
        "compiler warnings in this run: $script:warnings$(if (-not $Fresh) { ' (in what this run compiled; -Fresh compiles and counts everything)' })",
        "fft: $fftText"
    )
    if ($project -eq "engine") {
        $lines += "asio: $(if ($Asio -eq 'on') { 'on (the Steinberg ASIO SDK in engine\third_party\asiosdk, its GPLv3 option)' } else { 'off' })"
    }
    if ($project -eq "gateway") {
        $lines += "hdf5: $mode$(if ($hdf5Version) { ", version $hdf5Version" })"
        if ($mode -eq "static") { $lines += "zlib: static$(if ($zlibVersion) { ", version $zlibVersion" })" }
        $lines += "zlib-ng: $(if ($ZlibNg -eq 'on') { "static$(if ($zlibNgVersion) { ", version $zlibNgVersion" })" } else { 'off' })"
    }
    foreach ($p in $programs) { $lines += "sha256 $(Split-Path $p -Leaf): $((Get-FileHash $p -Algorithm SHA256).Hash.ToLower())" }
    Set-Content -Path (Join-Path $dir "build-info.txt") -Value $lines -Encoding utf8
}
Write-Host "   build-info.txt written into both build folders"

# ---- the checks that need no sound card -----------------------------------------------------------------------------
if ($RunChecks) {
    $failed = @()
    function RunCheck([string]$exe, [string]$name) {
        $out = & $exe 2>&1 | Out-String
        $ok = $LASTEXITCODE -eq 0
        $summary = ($out -split "`n" | Where-Object { $_ -match 'checks|passed|failed' } | Select-Object -Last 1)
        Write-Host ("   {0,-28} {1}" -f $name, $(if ($ok) { "ok  $summary".Trim() } else { "FAIL $summary".Trim() }))
        if (-not $ok) { $script:failed += $name }
    }
    Step "engine diagnostics"
    foreach ($n in "core_checks", "command_checks", "dsp_checks", "fft_checks", "meters_checks", "pass_checks", "zoom_checks", "mod_checks", "asio_core_checks", "platform_checks", "input_controls_checks") {
        $exe = Join-Path (BuildDir "engine") "$n.exe"
        if (Test-Path $exe) { RunCheck $exe $n } else { Write-Host "   $n was not built"; $failed += $n }
    }
    Step "gateway check programs"
    $env:GATEWAY_SOURCE_DIR = Join-Path $root "gateway"
    Get-ChildItem (BuildDir "gateway") -Filter "*_check.exe" | Sort-Object Name | ForEach-Object { RunCheck $_.FullName $_.BaseName }
    if (Get-Command node -ErrorAction SilentlyContinue) {
        Step "page checks"
        Get-ChildItem (Join-Path $root "frontend\checks") -Filter "*_check.js" | Sort-Object Name | ForEach-Object {
            $out = & node $_.FullName 2>&1 | Out-String
            $bad = $LASTEXITCODE -ne 0 -or $out -match '(?m)^\s*FAIL'
            Write-Host ("   {0,-28} {1}" -f $_.BaseName, $(if ($bad) { "FAIL" } else { "ok" }))
            if ($bad) { $failed += $_.BaseName }
        }
    } else {
        Write-Host "   page checks skipped: Node.js (node) was not found on the PATH"
    }
    if ($failed.Count) { Fail "$($failed.Count) check program(s) failed: $($failed -join ', ')" }
    Write-Host "all checks passed"
}
Write-Host ("compiler warnings in this run: {0}{1}" -f $script:warnings, $(if (-not $Fresh) { " (in what this run compiled; -Fresh compiles and counts everything)" } else { "" }))
Write-Host "done: $engineExe, $gatewayExe"
