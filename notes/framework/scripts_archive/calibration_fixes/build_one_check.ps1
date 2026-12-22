param([Parameter(Mandatory = $true)][string]$Build, [string]$Target = "calibration_check", [string]$Log = "")
# One gateway check program built in an existing gateway build folder (-Build, as build.ps1 made it) and run, at
# BelowNormal priority, its output to -Log when given (framework_plan.md, Section 130.4). Visual Studio's developer
# shell is entered when cl.exe is not on the PATH, as build.ps1 does.
$ErrorActionPreference = "Stop"
if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
    $vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    Import-Module (Join-Path $vs "Common7\Tools\Microsoft.VisualStudio.DevShell.dll")
    $env:PATH = "$(Split-Path $vswhere);$env:PATH"
    Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64" | Out-Null
}
[System.Diagnostics.Process]::GetCurrentProcess().PriorityClass = "BelowNormal"
& cmake --build $Build --target $Target 2>&1 | Select-Object -Last 30
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD FAILED"; exit 1 }
$exe = Join-Path $Build "$Target.exe"
if ($Log) { & $exe *> $Log } else { & $exe }
Write-Host "exit $LASTEXITCODE"
