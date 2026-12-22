param([Parameter(Mandatory = $true)][string]$Repo, [Parameter(Mandatory = $true)][string]$Work,
      [Parameter(Mandatory = $true)][string]$Log, [string]$Commit = "HEAD")
# The new calibration checks run on the code before the fix (framework_plan.md, Section 130.4): -Commit's gateway and
# engine exported into -Work\src with git archive, the working calibration_check.cpp of -Repo laid over them, built in
# -Work\build with the options of a build.ps1 build whose libraries are in %USERPROFILE%\soundcard-deps\install (static
# HDF5 and zlib, FFTW, zlib-ng), and the check run, its output to -Log. The checkout itself is not touched. A failing
# check makes the run end with exit 1, which is what the new checks should do here.
$ErrorActionPreference = "Stop"
if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
    $vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    Import-Module (Join-Path $vs "Common7\Tools\Microsoft.VisualStudio.DevShell.dll")
    $env:PATH = "$(Split-Path $vswhere);$env:PATH"
    Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64" | Out-Null
}
[System.Diagnostics.Process]::GetCurrentProcess().PriorityClass = "BelowNormal"
$src = Join-Path $Work "src"
if (Test-Path $src) { Remove-Item -Recurse -Force $src }
New-Item -ItemType Directory -Force $src | Out-Null
$tar = Join-Path $Work "head.tar"
& git -C $Repo --no-optional-locks archive --format=tar -o $tar $Commit gateway engine
& tar -xf $tar -C $src
Copy-Item (Join-Path $Repo "gateway\checks\calibration_check.cpp") (Join-Path $src "gateway\checks\calibration_check.cpp") -Force
$deps = Join-Path $env:USERPROFILE "soundcard-deps\install"
$bld = Join-Path $Work "build"
& cmake -S (Join-Path $src "gateway") -B $bld -G Ninja -DCMAKE_BUILD_TYPE=Release `
    -DGATEWAY_HDF5=ON -DGATEWAY_HDF5_STATIC=ON -DGATEWAY_ZLIB_STATIC=ON "-DHDF5_ROOT=$deps\hdf5" "-DZLIB_ROOT=$deps\zlib" `
    -DGATEWAY_FFTW=ON "-DFFTW3_ROOT=$deps\fftw" -DGATEWAY_ZLIBNG=ON "-Dzlib-ng_ROOT=$deps\zlib-ng" -DGATEWAY_MKL=OFF `
    -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded 2>&1 | Select-Object -Last 5
& cmake --build $bld --target calibration_check 2>&1 | Select-Object -Last 5
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD FAILED"; exit 1 }
& (Join-Path $bld "calibration_check.exe") *> $Log
Write-Host "exit $LASTEXITCODE"
