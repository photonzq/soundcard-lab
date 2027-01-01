@echo off
rem The machine code MSVC makes of engine\src\xspectrum.cpp as it is (framework_plan.md, Section 182): compiled alone
rem with /O2, and once more with /arch:AVX2, each with an assembly listing, whose double-precision multiplies are then
rem counted as scalar (mulsd, vmulsd) or packed (mulpd, vmulpd), and the accumulation loop's own lines are printed by
rem inspect_codegen_listing.py. Writes into the folder given (a scratch folder), nothing into the repository.
rem Usage: inspect_codegen_msvc.cmd <repository root> <scratch folder>
setlocal
set "ROOT=%~1"
set "OUT=%~2"
rem vcvars64.bat runs vswhere.exe by name, so its folder goes on PATH first (as packaging\build_package_windows.cmd does)
set "PATH=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer;%PATH%"
for /f "usebackq tokens=*" %%i in (`vswhere.exe -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
if not exist "%OUT%" mkdir "%OUT%"
cl /nologo /c /O2 /std:c++20 /EHsc /I "%ROOT%\engine\src" /FAs "/Fa%OUT%\xspectrum_O2.asm" "/Fo%OUT%\xspectrum_O2.obj" "%ROOT%\engine\src\xspectrum.cpp" || exit /b 1
cl /nologo /c /O2 /arch:AVX2 /std:c++20 /EHsc /I "%ROOT%\engine\src" /FAs "/Fa%OUT%\xspectrum_O2_AVX2.asm" "/Fo%OUT%\xspectrum_O2_AVX2.obj" "%ROOT%\engine\src\xspectrum.cpp" || exit /b 1
cl /nologo /c /O2 /std:c++20 /EHsc /I "%ROOT%\engine\src" /Qvec-report:2 "/Fo%OUT%\xspectrum_vec.obj" "%ROOT%\engine\src\xspectrum.cpp" > "%OUT%\xspectrum_vec_report.txt" 2>&1
cl 2>&1 | findstr /c:"Version"
endlocal
