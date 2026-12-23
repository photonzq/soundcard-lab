<#
Builds named targets in the build folders build.ps1 configured (%LOCALAPPDATA%\soundcard-<project>-build\msvc-release),
without configuring them again, for the iterations on plan Section 147's fixes: build.ps1 configures with the commit's
hash in the program's version, so that after each commit every gateway file compiles again; here only what changed
compiles. Fewer jobs than the processors, because the sources on the Drive checkout fail to read now and then when many
compilers read at once ("Cannot read include file ... Invalid argument"); a failed run can simply be run again. The
version string inside these builds stays the one of the last build.ps1 run; the final build goes through build.ps1.

Usage: build_targets.ps1 -Project gateway|engine -Targets t1,t2 [-Jobs 4]
#>
param([Parameter(Mandatory)] [ValidateSet("gateway", "engine")] [string]$Project,
      [Parameter(Mandatory)] [string[]]$Targets,
      [int]$Jobs = 4)
$ErrorActionPreference = "Stop"
if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
    $vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    Import-Module (Join-Path $vs "Common7\Tools\Microsoft.VisualStudio.DevShell.dll")
    $env:PATH = "$(Split-Path $vswhere);$env:PATH"
    Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64" | Out-Null
}
$dir = Join-Path $env:LOCALAPPDATA "soundcard-$Project-build\msvc-release"
if (-not (Test-Path (Join-Path $dir "build.ninja"))) { throw "no configured build folder at ${dir}: run build.ps1 first" }
& cmake --build $dir -j $Jobs --target @Targets
exit $LASTEXITCODE
