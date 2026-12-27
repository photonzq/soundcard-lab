# Builds the gateway and the two checks that cover pz_expm (expm_check, pzfit_check) in the msvc-release preset, as
# build.ps1 configures and builds them, and runs both checks (framework_plan.md, Section 167.7).
# Usage: pwsh -File build_expm_checks.ps1 -Root <repository root>
param([Parameter(Mandatory = $true)][string]$Root)
$ErrorActionPreference = "Stop"
if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
    $vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    Import-Module (Join-Path $vs "Common7\Tools\Microsoft.VisualStudio.DevShell.dll")
    $env:PATH = "$(Split-Path $vswhere);$env:PATH"
    Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64" | Out-Null
}
Push-Location (Join-Path $Root "gateway")
try {
    & cmake --preset msvc-release
    if ($LASTEXITCODE -ne 0) { throw "configure failed ($LASTEXITCODE)" }
    foreach ($t in "gateway", "expm_check", "pzfit_check") {
        Write-Host "== build $t"
        & cmake --build --preset msvc-release --target $t 2>&1 | ForEach-Object { Write-Host "$_" }
        if ($LASTEXITCODE -ne 0) { throw "building $t failed ($LASTEXITCODE)" }
    }
} finally { Pop-Location }
$dir = Join-Path $env:LOCALAPPDATA "soundcard-gateway-build\msvc-release"
foreach ($c in "expm_check", "pzfit_check") {
    Write-Host "== run $c"
    & (Join-Path $dir "$c.exe")
    Write-Host "== $c exit $LASTEXITCODE"
}
