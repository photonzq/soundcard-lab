<#
Compiles the launcher and fft_wisdom in the Windows package's build tree (preset package-windows, CMakePresets.json at
the repository's root), to check that the launcher's fft_wisdom step and the package's fft_wisdom target build
(framework_plan.md, Section 98). Builds those two targets only; installs and runs nothing. Enters Visual Studio's
developer shell as build.ps1 does when the shell has no compiler.
Run:  .\build_launcher_check.ps1 <repository root>
#>
param([Parameter(Mandatory = $true)][string]$Root)
$ErrorActionPreference = "Stop"
if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
    $vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    Import-Module (Join-Path $vs "Common7\Tools\Microsoft.VisualStudio.DevShell.dll")
    $env:PATH = "$(Split-Path $vswhere);$env:PATH"
    Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64" | Out-Null
}
Push-Location $Root
try {
    & cmake --preset package-windows
    if ($LASTEXITCODE -ne 0) { throw "configuring the package tree failed" }
    & cmake --build --preset package-windows --target launcher fft_wisdom
    if ($LASTEXITCODE -ne 0) { throw "building the launcher or fft_wisdom failed" }
    Write-Host "launcher and fft_wisdom built"
} finally { Pop-Location }
