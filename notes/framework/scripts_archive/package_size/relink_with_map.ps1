<#
Relinks the Windows package's engine.exe, fft_wisdom.exe and gateway.exe from the package build folder
(%USERPROFILE%\soundcard-package-build\windows, as packaging\build_package_windows.cmd leaves it) with the linker's map
(/MAP), into an output folder of its own, so that what each library brings into each program can be counted
(size_by_library.py). The link commands are the build's own (ninja -t commands), with /out, /implib and /pdb pointed
into the output folder and /MAP added; the build's programs are not touched. Needs Visual Studio's C++ tools, found
with vswhere.

Usage: relink_with_map.ps1 -Out <folder>
#>
param([Parameter(Mandatory)] [string]$Out)
$ErrorActionPreference = "Stop"
$B = Join-Path $env:USERPROFILE "soundcard-package-build\windows"
$vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
$vs = (& $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 `
         -property installationPath).Trim()
$ninja = Join-Path $vs "Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja\ninja.exe"
$vcvars = Join-Path $vs "VC\Auxiliary\Build\vcvars64.bat"
New-Item -ItemType Directory -Force $Out | Out-Null
foreach ($t in "engine/engine.exe", "engine/fft_wisdom.exe", "gateway/gateway.exe") {
    $name = [IO.Path]::GetFileNameWithoutExtension($t)
    $cmd = (& $ninja -C $B -t commands $t | Select-Object -Last 1)
    # the link.exe part of CMake's vs_link_exe wrapper, up to the closing " && cd ."
    $i = $cmd.IndexOf(" -- ") + 4
    $j = $cmd.LastIndexOf(" && cd .")
    $link = $cmd.Substring($i, $j - $i)
    $link = $link -replace '/out:\S+', "/out:`"$Out\$name.exe`"" -replace '/implib:\S+', "/implib:`"$Out\$name.lib`"" `
                  -replace '/pdb:\S+', "/pdb:`"$Out\$name.pdb`""
    $link += " /MAP:`"$Out\$name.map`""
    Push-Location $B
    cmd.exe /c "call `"$vcvars`" >nul && $link"
    $code = $LASTEXITCODE
    Pop-Location
    "$name exit $code, $((Get-Item "$Out\$name.exe").Length) bytes"
}
