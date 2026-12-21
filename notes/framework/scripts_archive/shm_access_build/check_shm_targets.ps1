# The helper library shm_access built with the check programs only (interfaces.md, Section 7.2): configures the
# engine afresh with the preset msvc-release in a build folder of its own (LOCALAPPDATA pointed at the folder given,
# for this process only; FFTW off, so that no static libraries are needed), then reads Ninja's plan: the commands of the
# default target `all` must hold no shm_access step, those of `diagnostics` must; then builds the target `shm_access`
# alone and checks that shm_access.dll is there. The compiler comes from Visual Studio's developer shell, found by
# vswhere as build.ps1 finds it.
#
# Usage, from the repository root: pwsh -File <this script> <scratch folder>
param([Parameter(Mandatory = $true)][string]$Scratch)
$ErrorActionPreference = "Stop"
$root = (Get-Location).Path
if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
    $vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    Import-Module (Join-Path $vs "Common7\Tools\Microsoft.VisualStudio.DevShell.dll")
    $env:PATH = "$(Split-Path $vswhere);$env:PATH"
    Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64" | Out-Null
}
New-Item -ItemType Directory -Force $Scratch | Out-Null
$env:LOCALAPPDATA = (Resolve-Path $Scratch).Path
$dir = Join-Path $env:LOCALAPPDATA "soundcard-engine-build\msvc-release"
Push-Location (Join-Path $root "engine")
try {
    & cmake --preset msvc-release --fresh -DENGINE_FFTW=OFF -DENGINE_MKL=OFF -DENGINE_WITH_ASIO=OFF | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "configure failed (cmake exit $LASTEXITCODE)" }
    $all = @(& ninja -C $dir -t commands all | Select-String -SimpleMatch "shm_access").Count
    $diag = @(& ninja -C $dir -t commands diagnostics | Select-String -SimpleMatch "shm_access").Count
    $engine = @(& ninja -C $dir -t commands all | Select-String -SimpleMatch "engine.exe").Count
    Write-Host ("steps naming shm_access in the default target all: {0} (expected 0) {1}" -f $all, $(if ($all -eq 0) { "ok" } else { "FAILED" }))
    Write-Host ("steps naming shm_access in the target diagnostics: {0} (expected 2 or more: compile, link) {1}" -f $diag, $(if ($diag -ge 2) { "ok" } else { "FAILED" }))
    Write-Host ("steps naming engine.exe in the default target all: {0} (expected 1 or more) {1}" -f $engine, $(if ($engine -ge 1) { "ok" } else { "FAILED" }))
    & cmake --build --preset msvc-release --target shm_access | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "building shm_access failed (cmake exit $LASTEXITCODE)" }
    $dll = Test-Path (Join-Path $dir "shm_access.dll")
    Write-Host ("shm_access.dll built by its own target: {0} (expected True) {1}" -f $dll, $(if ($dll) { "ok" } else { "FAILED" }))
} finally { Pop-Location }
