@echo off
rem The engine's check programs of the cross-spectrum's accumulation (framework_plan.md, Section 182): simd_checks (the
rem kernel's kinds against the plain loop, bit for bit, and with --time their timings), dsp_checks (the cross-spectrum's
rem own checks, through xspectrum.cpp) and command_checks (the engine's commands and results, the FRA's external mode's
rem slot among them), built from the repository's engine\ with the preset msvc-release into the build folder given,
rem not the preset's own folder, and run. Run it at below-normal priority (build_checks_windows.ps1 does).
rem Usage: build_checks_windows.cmd <repository root> <build folder>
setlocal
set "ROOT=%~1"
set "BUILD=%~2"
rem vcvars64.bat runs vswhere.exe by name, so its folder goes on PATH first (as packaging\build_package_windows.cmd does)
set "PATH=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer;%PATH%"
for /f "usebackq tokens=*" %%i in (`vswhere.exe -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
cmake -S "%ROOT%\engine" --preset msvc-release -B "%BUILD%" || exit /b 1
cmake --build "%BUILD%" --target simd_checks dsp_checks command_checks || exit /b 1
echo ==== simd_checks
"%BUILD%\simd_checks.exe" || exit /b 1
echo ==== simd_checks --time
"%BUILD%\simd_checks.exe" --time || exit /b 1
echo ==== dsp_checks
"%BUILD%\dsp_checks.exe" || exit /b 1
echo ==== command_checks
"%BUILD%\command_checks.exe" || exit /b 1
echo ==== all passed
endlocal
