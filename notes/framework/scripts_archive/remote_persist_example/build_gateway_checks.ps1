# Builds the gateway and some of its check programs in the gateway's msvc-release preset folder
# (%LOCALAPPDATA%\soundcard-gateway-build\msvc-release, configured already), entering Visual Studio's developer shell as
# build.ps1 does when the shell has no compiler, and runs the checks named. For the state's persist.ranges
# (framework_plan.md, Section 50.13): main_check compares the state after each page message with its reference data.
# Usage, from the repository's root: build_gateway_checks.ps1 [-Targets gateway,main_check,remote_check] [-Run main_check,remote_check]
param([string[]] $Targets = @("gateway", "main_check", "remote_check"), [string[]] $Run = @("main_check", "remote_check"))
$ErrorActionPreference = "Stop"
if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
    $vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    Import-Module (Join-Path $vs "Common7\Tools\Microsoft.VisualStudio.DevShell.dll")
    $env:PATH = "$(Split-Path $vswhere);$env:PATH"
    Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64" | Out-Null
}
$root = (Get-Location).Path
Push-Location (Join-Path $root "gateway")
try {
    cmake --build --preset msvc-release --target @Targets 2>&1 | Tee-Object -Variable out | Select-Object -Last 5
    if ($LASTEXITCODE -ne 0) { throw "the build failed" }
    $warnings = ($out | Select-String -Pattern "warning C\d+" | Measure-Object).Count
    "compiler warnings in this build: $warnings"
} finally { Pop-Location }
$bin = Join-Path $env:LOCALAPPDATA "soundcard-gateway-build\msvc-release"
foreach ($c in $Run) {
    "---- $c"
    & (Join-Path $bin "$c.exe") 2>&1 | Select-Object -Last 4
    "exit code $LASTEXITCODE"
}
