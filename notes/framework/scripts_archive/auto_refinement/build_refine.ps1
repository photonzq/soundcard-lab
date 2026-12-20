# Builds targets of a separate clone of the repository with build folders of its own, so that the builds of the
# shared checkout stay untouched, and runs a program (framework_plan.md, Section 108.10: the automatic refinement's
# branch). The presets put their build trees under %LOCALAPPDATA%; this script points LOCALAPPDATA at a folder of the
# clone's for the build alone.
# Usage: pwsh -File build_refine.ps1 -Clone <clone> -Local <private folder> -Part engine|gateway -Targets "dsp_checks"
#            [-Run "dsp_checks.exe"] [-Preset msvc-debug]
param(
    [Parameter(Mandatory = $true)][string]$Clone,
    [Parameter(Mandatory = $true)][string]$Local,
    [string]$Part = "engine",
    [string]$Targets = "",
    [string]$Run = "",
    [string]$Preset = "msvc-debug",
    [string]$RunArgs = ""
)
$ErrorActionPreference = "Stop"
$vs = "C:\Program Files\Microsoft Visual Studio\18\Community"
Import-Module (Join-Path $vs "Common7\Tools\Microsoft.VisualStudio.DevShell.dll")
Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments "-arch=amd64 -host_arch=amd64" | Out-Null
$env:LOCALAPPDATA = $Local
New-Item -ItemType Directory -Force $env:LOCALAPPDATA | Out-Null
$src = Join-Path $Clone $Part
Set-Location $src
$bin = Join-Path $env:LOCALAPPDATA "soundcard-$Part-build\$Preset"
if (-not (Test-Path (Join-Path $bin "CMakeCache.txt"))) {
    cmake --preset $Preset
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
if ($Targets -ne "") {
    foreach ($t in $Targets.Split(" ")) {
        cmake --build --preset $Preset --target $t
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
} else {
    cmake --build --preset $Preset
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
if ($Run -ne "") {
    $exe = Join-Path $bin $Run
    if ($RunArgs -ne "") { & $exe $RunArgs.Split(" ") } else { & $exe }
    exit $LASTEXITCODE
}
