@echo off
rem Builds accumulate_bench.cpp with MSVC at /O2, as the engine's release build compiles, and runs it (framework_plan.md,
rem Section 182): the cross-spectrum's accumulation, the engine's loop and two vector forms, checked bit for bit and
rem timed. Writes only into the scratch folder given.
rem Usage: accumulate_bench_msvc.cmd <repository root> <scratch folder>
setlocal
set "ROOT=%~1"
set "OUT=%~2"
set "PATH=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer;%PATH%"
for /f "usebackq tokens=*" %%i in (`vswhere.exe -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
if not exist "%OUT%" mkdir "%OUT%"
cl /nologo /O2 /std:c++20 /EHsc "/Fo%OUT%\accumulate_bench.obj" "/Fe%OUT%\accumulate_bench.exe" "%ROOT%\notes\framework\scripts_archive\xspec_simd\accumulate_bench.cpp" >nul || exit /b 1
"%OUT%\accumulate_bench.exe"
endlocal
